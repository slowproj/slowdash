import slowpy
from slowpy.control import control_system as ctrl

tasklet = slowpy.mesh.Tasklet()
trends = {}



@tasklet.mesh.on('kafka.data.>')
async def process_kafka_data(headers, body):
    topic = headers['topic']
    channel = '.'.join(topic.split('.')[2:])
    timestamp = body.get('timestamp')
    value = body.get('value')
    
    await tasklet.mesh.aio_publish(
        slowpy.mesh.DataPacket(value, tag=channel, timestamp=timestamp).to('sd.data.stream')
    )

    if channel not in trends:
        trends[channel] = slowpy.Trend(length=3600, tick=1)
    trends[channel].fill(timestamp, value)


    
@tasklet.loop(interval=1.0)
async def stream_analyzed():
    for ch, trend in trends.items():
        await ctrl.aio_stream(f'trend_{ch}', trend)
    
    

@tasklet.content('html-kafka_test.html')
def html():
    return '''
    <form name="kafka_test">
      Target: <input name="target" value="10">
      <p>
      <button name="publish sd.control.start()">Start</button>
      <button name="publish sd.control.stop()">Stop</button>
    </form>
    '''
