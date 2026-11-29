#!/usr/bin/env python3
# Writes the messages spooled by slowtask-kl_pg_store.py into the DB.
#
#   python3 replay_spool.py postgresql://kl_writer:PASSWORD@localhost:15432/kldb kl_pg_store-spool.jsonl
#
# The spool file is first renamed, so the slowtask can keep spooling while
# this runs. The rename and the slowtask's appends are serialized by a lock
# on <spool>.lock (flock; local filesystems only, not NFS). Lines that still
# fail are appended back to the spool file; for a string that the DB cannot
# store (\u0000 or an unpaired surrogate), where it is in the line is shown.
# Files left by an interrupted run (<spool>.replaying-*) are replayed first.
# Replaying a line twice is harmless: the second time, the records are
# rejected as duplicate.

import argparse
import asyncio
import fcntl
import glob
import json
import os
import sys
import time

import asyncpg


def bad_strings(x, path):
    # strings that jsonb cannot hold: with \u0000 or an unpaired surrogate
    # (json.loads() joins a pair into one character, so only unpaired ones are left);
    # yields the path and the part around it, escaped as in the spool
    if isinstance(x, str):
        i = next((i for i, c in enumerate(x) if c == '\x00' or '\ud800' <= c <= '\udfff'), None)
        if i is not None:
            yield path, json.dumps(x[max(i - 20, 0):i + 20])
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from bad_strings(k, f'{path} (a key)')
            yield from bad_strings(v, f'{path}.{k}' if path else k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from bad_strings(v, f'{path}[{i}]')


def warn_bad_strings(line):
    # the DB rejects the whole line without telling which record has the string
    try:
        records = json.loads(line)
    except ValueError:
        return 0
    n = 0
    for i, record in enumerate(records if isinstance(records, list) else []):
        name = record.get('name') if isinstance(record, dict) else None
        for path, around in bad_strings(record, ''):
            print(f'  record {i} ({name!r}), {path}: {around}', file=sys.stderr)
            n += 1
    return n


def append_spool(spool, lines):
    with open(spool + '.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        created = not os.path.exists(spool)
        with open(spool, 'ab', buffering=0) as out:
            end = out.seek(0, os.SEEK_END)
            try:
                data = ''.join(line + '\n' for line in lines).encode()
                while len(data) > 0:
                    data = data[out.write(data):]
                os.fsync(out.fileno())
            except OSError:
                # no partial line (e.g. on a full disk): it would also break the next line appended
                out.truncate(end)
                raise
        if created:
            fd = os.open(os.path.dirname(os.path.abspath(spool)), os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


async def replay(dsn, spool, schema):
    files = sorted(glob.glob(glob.escape(spool) + '.replaying-*'))
    with open(spool + '.lock', 'a') as lock:
        # waits for an append of the slowtask in progress
        fcntl.flock(lock, fcntl.LOCK_EX)
        if os.path.exists(spool):
            replaying = f'{spool}.replaying-{time.time_ns()}'
            os.rename(spool, replaying)
            files.append(replaying)
    if len(files) == 0:
        print(f'{spool}: no spool file')
        return 0

    schema = '"%s"' % schema.replace('"', '""')
    insert_sql = f'SELECT input_index, status, cid, detail FROM {schema}.insert_records($1::jsonb)'
    n_lines, n_failed, n_rejected, n_bad = 0, 0, 0, 0

    conn = await asyncpg.connect(dsn)
    try:
        for replaying in files:
            failed = []
            with open(replaying) as f:
                for line in f:
                    line = line.strip()
                    if len(line) == 0:
                        continue
                    n_lines += 1
                    try:
                        rejected = await conn.fetch(insert_sql, line)
                        n_rejected += len(rejected)
                    except Exception as e:
                        print(f'{replaying}: {e}', file=sys.stderr)
                        if getattr(e, 'sqlstate', None) in ('22P05', '22P02') and warn_bad_strings(line) > 0:
                            n_bad += 1
                        failed.append(line)
            # the failed lines must be on the disk before the file is removed
            if len(failed) > 0:
                append_spool(spool, failed)
                n_failed += len(failed)
            os.remove(replaying)
    finally:
        await conn.close()
    if n_bad > 0:
        print(f'warning: {n_bad} messages have a string that the DB cannot store (\\u0000 or an unpaired surrogate; shown above). '
              f'Remove or fix it in {spool}, and replay again', file=sys.stderr)
    print(f'{n_lines} messages replayed; {n_failed} failed (back to {spool}); {n_rejected} records rejected (see the rejections table)')
    return 1 if n_failed > 0 else 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Replay the kl_pg_store spool file')
    parser.add_argument('dsn', help='PostgreSQL URL of the writer role')
    parser.add_argument('spool', help='spool file (JSON Lines)')
    parser.add_argument('--schema', default='kl_store')
    args = parser.parse_args()
    sys.exit(asyncio.run(replay(args.dsn, args.spool, args.schema)))
