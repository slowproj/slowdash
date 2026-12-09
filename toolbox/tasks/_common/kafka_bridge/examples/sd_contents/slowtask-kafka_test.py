import slowpy
tasklet = slowpy.mesh.Tasklet()


@tasklet.mesh.on('kafka.data.>')
async def process_kafka_data(headers, body):
    topic = headers['topic']
    channel = '.'.join(topic.split('.')[2:])
    timestamp = body.get('timestamp')
    value = body.get('value')
    
    await tasklet.mesh.aio_publish(
        slowpy.mesh.DataPacket(value, tag=channel, timestamp=timestamp).to('sd.data.stream')
    )


@tasklet.content('html-kafka_test.html')
def html():
    return '''
    <form name="kafka_test">
      Target: <input name="target" value="10">
      <p>
      <button name="publish control.start()">Start</button>
      <button name="publish control.stop()">Stop</button>
    </form>
    '''
