# Created by Sanshiro Enomoto on 8 December 2026 #


# Limitations of the current implementation:
#
# - Message forwarding is best-effort. Failed forwarding attempts
#   are logged, but no application-level retries are performed.
#
# - Kafka reconnection and protocol-level retries are handled
#   by the underlying Kafka client library (librdkafka).
#
# - No additional message buffering or persistent spooling
#   is implemented at the bridge level.
#
# - Duplicate messages may occur, particularly after a restart.
#   No application-level deduplication is performed.
#
# - Forwarding loops must be avoided by properly configuring
#   the import and export topic mappings.
#   No automatic loop detection is implemented.
#
# - Only one import mapping per Kafka topic is supported.
#   If multiple mappings are specified, the last one takes effect.
#
# - Message bodies are encoded and decoded as JSON.
#   Arbitrary binary payloads are not supported.
#
# - Kafka tombstone messages and JSON null values are both
#   translated to Python None and are not distinguished.
#
# - Kafka message keys are assumed to be UTF-8 encoded strings.
#
# - Export callbacks wait for Kafka delivery confirmation,
#   but multiple callbacks can run concurrently, allowing
#   Kafka to batch messages efficiently.
#
# - No bridge-level limit is imposed on the number of pending
#   export callbacks. Pending tasks may accumulate if Kafka
#   is unavailable or cannot keep up with the incoming rate.
#
# - Consumer offsets are stored after successful forwarding
#   and periodically committed to Kafka. A failed message may
#   be skipped when a subsequent offset in the same partition is committed.
#
# - Subscribed topics do not need to exist at startup.
#   Newly created topics are automatically discovered
#   through periodic metadata refreshes.
#
# - With auto.offset.reset=latest, messages produced before
#   the initial partition assignment and offset reset may be skipped.


import time, json, copy, asyncio, logging

from slowpy.mesh import Tasklet
tasklet = Tasklet()

from confluent_kafka import KafkaException, KafkaError
from confluent_kafka.admin import AdminClient
from confluent_kafka.aio import AIOProducer, AIOConsumer
producer = None
consumer = None
admin_client = None
kafka_subscriptions = {}


kafka_info = {}
producer_info = {}
consumer_info = {}


async def _wait_for_kafka(servers:str):
    global admin_client
    if admin_client is None:
        admin_client = AdminClient({
            'bootstrap.servers': servers,
        })

    while True:
        try:
            await asyncio.to_thread(admin_client.list_topics, timeout=2.0)
            break
        except KafkaException:
            if tasklet.is_stop_requested():
                return
            logging.info(f'Waiting for Kafka: {servers}')
            await asyncio.sleep(1)

    logging.info(f'Kafka is available: {servers}')


@tasklet.initialize()
async def initialize(parameters):
    servers = parameters.get('bootstrap.servers', 'localhost:9092')
    await _wait_for_kafka(servers)
    if tasklet.is_stop_requested():
        return
    
    global producer, consumer
    producer = AIOProducer(
        {
            'bootstrap.servers': servers,
            'enable.idempotence': parameters.get('enable.idempotence', True),
            'linger.ms': parameters.get('linger.ms', 5),
            'batch.size': parameters.get('batch.size', 128*1024),
            'compression.type': parameters.get('compression.type', 'lz4'),
            'statistics.interval.ms': 10000,
            'stats_cb': on_kafka_producer_statistics,
        },
#        batch_size=parameters.get('batch_size', 1000),
#        buffer_timeout=parameters.get('buffer_timeout', 0.01),
    )
    logging.info(f'Kafka producer initialized')
    
    consumer = AIOConsumer({
        'bootstrap.servers': servers,
        'group.id': parameters.get('group.id', f'slowtask-{tasklet.mesh.mesh_id}'),
        'auto.offset.reset': parameters.get('auto.offset.reset', 'latest'),
        'enable.auto.commit': True,
        'enable.auto.offset.store': False,
        'auto.commit.interval.ms': 1000,
        'topic.metadata.refresh.interval.ms': 5000,  # check new topics
        'statistics.interval.ms': 10000,
        'stats_cb': on_kafka_consumer_statistics,
    })
    logging.info(f'Kafka consumer initialized')

    exports = parameters.get('exports', parameters.get('export', []))
    if not isinstance(exports, list):
        exports = [ exports ]                
    for params in exports:
        mesh_topic = params.get('mesh_topic')
        if mesh_topic is None:
            logging.error(f'KafkaBridge: mesh_topic is required: {params}')
            continue
        kafka_topic = params.get('kafka_topic')
        kafka_key_offset = int(params.get('kafka_key_offset', 0))
        if kafka_topic is None:
            logging.error(f'KafkaBridge: kafka_topic is required: {params}')
            continue

        mesh_message_handler = _create_mesh_message_handler(kafka_topic, kafka_key_offset)
        await tasklet.mesh.aio_subscribe(mesh_topic, mesh_message_handler)

    imports = parameters.get('imports', parameters.get('import', []))
    if not isinstance(imports, list):
        imports = [ imports ]
    for params in imports:
        kafka_topic = params.get('kafka_topic')
        if kafka_topic is None:
            logging.error(f'KafkaBridge: kafka_topic is required: {params}')
            continue
        mesh_topic = params.get('mesh_topic', kafka_topic)
        
        kafka_subscriptions[kafka_topic] = { 'mesh_topic': mesh_topic }

    try:
        topics = list(kafka_subscriptions)
        if len(topics) > 0:
            await consumer.subscribe(topics)
    except Exception as e:
        logging.error(f'Error on Kafka subscription: {e}')
        kafka_subscriptions.clear()
        
        
@tasklet.finalize()
async def finalize():
    if producer is not None:
        try:
            await producer.close()
            logging.info(f'Kafka producer closed')
        except Exception as e:
            logging.warning(f'Error on Kafka producer closing: {e}')
            
    if consumer is not None:
        try:
            await consumer.close()
            logging.info(f'Kafka consumer closed')
        except Exception as e:
            logging.warning(f'Error on Kafka consumer closing: {e}')
            

def _create_mesh_message_handler(kafka_topic:str, kafka_key_offset):
    async def handle_mesh_message(headers, body):
        try:
            key = '.'.join(headers.get('topic').split('.')[kafka_key_offset:]).encode()
            value = json.dumps(body).encode()
            future = await producer.produce(kafka_topic, key=key, value=value)
            await future   # wait for the message delivery
            print(f'KAFKA_PRODUCE: "{kafka_topic},{key.decode()}": {value.decode()}')
        except Exception as e:
            logging.error(f'Error on Kafka-produce: {e}')

    return handle_mesh_message


@tasklet.loop(interval=0.1)
async def _flush_producer():
    if producer is not None:
        await producer.flush()



@tasklet.loop(interval=0)
async def _handle_kafka_message():
    if consumer is None:
        await asyncio.sleep(0.1)
        return
    
    try:
        msg = await consumer.poll(timeout=1.0)
        if msg is None:
            return
        err = msg.error()
        if err:
            if err.code() in (KafkaError.UNKNOWN_TOPIC_OR_PART, KafkaError._UNKNOWN_TOPIC):
                pass
            else:
                logging.error(f'Error on Kafka message: {err}')
            return
    except Exception as e:
        logging.error(f'Error on Kafka-consumer: {e}')
        await asyncio.sleep(1)
        return

    try:
        kafka_topic = msg.topic()
        mesh_topic = kafka_subscriptions.get(kafka_topic, {}).get('mesh_topic')
        if mesh_topic is None:
            return
        kafka_key = (msg.key() or b'').decode()
        data = json.loads(msg.value()) if msg.value() is not None else None
        topic = f'{mesh_topic}.{kafka_key}' if len(kafka_key) > 0 else mesh_topic
        await tasklet.mesh.aio_publish(topic, data)
        await consumer.store_offsets(message=msg)
        print(f'MESH_PUBLISH: "{topic}": {data}')
    except Exception as e:
        logging.error(f'Error on Kafka import: {e}')


async def on_kafka_producer_statistics(stats_json):
    global producer_info
    producer_info = {}
    copy.deepcopy(json.loads(stats_json), producer_info)
    #print(f"PRO: {producer_info}")

    
async def on_kafka_consumer_statistics(stats_json):
    global consumer_info
    consumer_info = {}
    copy.deepcopy(json.loads(stats_json), consumer_info)
    #print(f"CON: {consumer_info}")

    
@tasklet.once(delay=10)
async def get_kafka_info():
    global kafka_info
    kafka_info = {}
    
    if admin_client is None:
        return

    try:
        metadata = await asyncio.to_thread(admin_client.list_topics, timeout=2.0)
        kafka_info = {
            'timestamp': time.time(),
            'available': True,
            'cluster_id': metadata.cluster_id,
            'controller_id': metadata.controller_id,
            'brokers': {
                bid: {
                    'host': b.host,
                    'port': b.port,
                }
                for bid, b in metadata.brokers.items()
            },
            'topics': {
                name: {
                    'partitions': {
                        pid: {
                            'leader': p.leader,
                            'replicas': p.replicas,
                            'isrs': p.isrs,
                            'error': str(p.error) if p.error else None,
                        }
                        for pid, p in t.partitions.items()
                    }
                }
                for name, t in metadata.topics.items()
            },
        }

    except Exception as e:
        kafka_info = {
            **kafka_info,
            'available': False,
            'error': str(e),
            'last_attempt': time.time(),
        }

    #print(kafka_info)
