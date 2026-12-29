# kl_pg_store: stores "sd.data.store.>" DataPackets into PostgreSQL. 
#
# Parameters:
#   dsn: PostgreSQL URL of the writer role (required)
#   schema: schema given to install.sql (default: kl_store)
#   spool: JSON Lines file for messages that could not be written (default: kl_pg_store-spool.jsonl)

import asyncio
import fcntl
import json
import logging
import math
import os
import time

import asyncpg
from slowpy.mesh import Tasklet

import kl_channel_page


# an error in a function called from the page is shown in the browser, without stopping the task
tasklet = Tasklet(stop_on_error=False)
pool = None
schema = None
insert_sql = None
spool_path = None

# Messages are received without waiting for the DB: a handler that waits lets
# the SlowMQ connection drop (keepalive ping timeout), and the messages sent
# until it subscribes again are lost. Messages wait for the DB in this queue;
# while the DB is failing, or when the queue is full, they go to the spool.
QUEUE_SIZE = 1000
DB_RETRY = 30   # seconds without trying the DB after a failed write
queue = asyncio.Queue(QUEUE_SIZE)
db_down_until = 0

# the Slowdash HTML panel "kl_channels" (see kl_channel_page.py)
kl_channel_page.setup(tasklet, lambda: (pool, schema), lambda: spool_path)


def to_json_value(x):
    # numpy scalars to Python numbers and bools, numpy arrays to lists
    if hasattr(x, 'tolist') and not isinstance(x, (str, bytes, list, tuple, dict)):
        x = x.tolist()
    # JSON cannot carry NaN or Infinity; the DB rejects these strings as non-finite values
    if isinstance(x, float) and not math.isfinite(x):
        return 'NaN' if math.isnan(x) else ('Infinity' if x > 0 else '-Infinity')
    if isinstance(x, dict):
        return { k: to_json_value(v) for k, v in x.items() }
    if isinstance(x, (list, tuple)):
        return [ to_json_value(v) for v in x ]
    return x


def to_records(body):
    records = []
    for name, data in body.items():
        t = to_json_value(data.get('t')) if isinstance(data, dict) else None   # numpy numbers as UNIX time
        if not isinstance(data, dict) or (not isinstance(t, list) and ('x' not in data or set(data) - { 't', 'x' })):
            # not a DataPacket (e.g. a bare value, or a dict with neither "x" nor an array "t");
            # without "value", the DB keeps it in rejections as invalid_record
            records.append({ 'name': name, 'packet': to_json_value(data) })
            continue
        if isinstance(t, list):
            # time-series: { 't': [...], 'start': t0, field: [...], ... }
            start = to_json_value(data.get('start', 0))
            for field, values in data.items():
                if field in ('t', 'start', 'length'):
                    continue
                channel = name if field == 'x' else f'{name}.{field}'
                values = to_json_value(values)
                if not isinstance(values, list) or len(values) != len(t):
                    # not a series along t; kept in rejections as above
                    records.append({ 'name': channel, 'packet': values })
                    continue
                for ti, x in zip(t, values):
                    if x is not None:
                        records.append({ 'name': channel, 'ts': start + ti, 'value': x })
        else:
            records.append({ 'name': name, 'ts': t, 'value': to_json_value(data.get('x')) })
    return records


def write_spool(payload):
    # utils/replay_spool.py renames the spool file while holding the same lock,
    # so a line is never written to a file that is already being replayed
    with open(spool_path + '.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        created = not os.path.exists(spool_path)
        with open(spool_path, 'ab', buffering=0) as f:
            end = f.seek(0, os.SEEK_END)
            try:
                data = (payload + '\n').encode()
                while len(data) > 0:
                    data = data[f.write(data):]
                os.fsync(f.fileno())
            except OSError:
                # no partial line (e.g. on a full disk): it would also break the next line appended
                f.truncate(end)
                raise
        if created:
            # without this, a new file can disappear on a power loss
            fd = os.open(os.path.dirname(os.path.abspath(spool_path)), os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


@tasklet.initialize()
async def initialize(params):
    global pool, schema, insert_sql, spool_path
    schema = '"%s"' % params.get('schema', 'kl_store').replace('"', '""')
    insert_sql = f'SELECT input_index, status, cid, detail FROM {schema}.insert_records($1::jsonb)'
    spool_path = params.get('spool', 'kl_pg_store-spool.jsonl')

    # min_size=0: starts even if the DB is down; connects on the first write
    # timeout: for connecting; a DB host that does not answer would hold the writer for 60 s by default
    pool = await asyncpg.create_pool(dsn=params['dsn'], min_size=0, max_size=1, command_timeout=15, timeout=5)


def spool(messages):
    # in one write (one fsync): writing many messages one by one would hold the event loop
    if len(messages) == 0:
        return
    lines = '\n'.join(json.dumps(records, default=str) for records in messages)
    try:
        write_spool(lines)
    except Exception as e:
        # the last copy of the messages: each line below is a line of the spool
        logging.critical(f'kl_pg_store: cannot write to the spool {spool_path}: {e}; '
                         f'{len(messages)} messages are only in this log, one spool line each:\n{lines}')


def take_queue():
    return [ queue.get_nowait() for _ in range(queue.qsize()) ]


@tasklet.mesh.on('sd.data.store.>')
async def store(headers, body):
    received_at = time.time()
    try:
        records = to_records(body)
    except Exception as e:
        # not a DataPacket; kept in rejections as invalid_record
        logging.error(f'kl_pg_store: invalid message: {e}')
        records = [ { 'packet': to_json_value(body) } ]
    if len(records) == 0:
        return
    # a missing ts is the receive time; the DB would use the time of writing, later after the queue or at a replay
    for record in records:
        if record.get('ts') is None and 'value' in record:
            record['ts'] = received_at
    if time.time() < db_down_until or queue.full() or tasklet.is_stop_requested():
        spool([ records ])
    else:
        queue.put_nowait(records)


async def write(records):
    global db_down_until
    try:
        rejected = await pool.fetch(insert_sql, json.dumps(records, default=str))
    except asyncio.CancelledError:
        # stopping: to the disk, even if the DB has it already (a replay rejects it as duplicate)
        spool([ records ])
        raise
    except Exception as e:
        if getattr(e, 'sqlstate', None) in ('22P05', '22P02'):
            # only this message: the payload is valid JSON (json.dumps), so jsonb could not hold a string in it
            logging.error(f'kl_pg_store: a string in the message cannot be stored (\\u0000 or an unpaired surrogate: {e.detail}); '
                          f'the message is spooled to {spool_path}; replay_spool.py shows where the string is')
            spool([ records ])
            return
        logging.error(f'kl_pg_store: DB write failed, messages are spooled to {spool_path} for {DB_RETRY} s: {e}')
        db_down_until = time.time() + DB_RETRY
        spool([ records ] + take_queue())
        return
    if db_down_until > 0:
        logging.info('kl_pg_store: DB writes resumed')
        db_down_until = 0

    for row in rejected:
        record = records[row['input_index']]
        logging.warning(f'kl_pg_store: rejected ({row["status"]}): {record.get("name")}: {row["detail"]}')


@tasklet.once()
async def writer():
    while True:
        records = await queue.get()
        try:
            await write(records)
        except Exception as e:
            # an unexpected error; the writer keeps running
            logging.error(f'kl_pg_store: {e}')


@tasklet.finalize()
async def finalize():
    # the messages still waiting for the DB
    spool(take_queue())
    if pool is not None:
        await pool.close()


if __name__ == '__main__':
    tasklet.run(mesh_url='slowmq://localhost:18881')
