# test-kafka-randomwalk.py

import time, json, asyncio, random
from dataclasses import dataclass
from confluent_kafka.aio import AIOProducer, AIOConsumer


servers = 'localhost:9092'

@dataclass
class Status:
    is_running: bool = False
    target: float = 0
    current: float = 0
status = Status()


async def main():
    producer = AIOProducer({
        'bootstrap.servers': servers,
        'enable.idempotence': True,
    })
    consumer = AIOConsumer({
        'bootstrap.servers': servers,
        'group.id': 'test-kafka-randomwalk',
        'auto.offset.reset': 'latest',
        'enable.auto.commit': True,
        'auto.commit.interval.ms': 10,
    })

    await asyncio.gather(handle_command(consumer), walk(producer))

    await producer.close()
    await consumer.close()
    

async def handle_command(consumer):
    await consumer.subscribe(['control'])
    
    while True:
        try:
            msg = await consumer.poll(timeout=0.1)
            if msg is None:
                continue
            err = msg.error()
            if err:
                print(f'Error on poll: {err}')
                continue
        
            topic = msg.topic()
            key = (msg.key() or b'').decode()
            data = json.loads(msg.value()) if msg.value() is not None else {}
        except Exception as e:
            print(f'Error: {e}')
            break

        print(f'RECEIVED: "{topic},{key}": {data}')
        
        if key == 'start':
            status.is_running = True
        elif key == 'stop':
            status.is_running = False
        try:
            status.target = float(data['target'])
        except Exception as e:
            print(f'Error: unable to get a float for target: {e}')


async def walk(producer):
    while True:
        if status.is_running:
            status.current += random.gauss(0.3*(status.target - status.current), 1.0)

            topic = 'data'
            key = 'randomwalk'
            data = { 'timestamp': time.time(), 'value': status.current }
            
            try:
                future = await producer.produce(topic, key=key.encode(), value=json.dumps(data).encode())
                await producer.flush()
                await future   # wait for the message delivery
                print(f'PRODUCE: "{topic},{key}": {data}')
            except Exception as e:
                print(f'Error: {e}')
                break
            
        await asyncio.sleep(0.2)
    
            

if __name__ == '__main__':
    asyncio.run(main())
