
from slowpy.mesh import Tasklet
tasklet = Tasklet()
    

@tasklet.initialize()
def _initialize(params):
    print(f"params are {params}")

    
@tasklet.initialize()
async def get_conf():
    print(await tasklet.dash.aio_get_config())

    
@tasklet.finalize()
def fin():
    print("I'm done.")

    
@tasklet.finalize()
def fin2():
    print("bye!")

    
@tasklet.schedule('0:00,8:00,16:00', use_utc=True)
def alarm():
    print("It's time!")


@tasklet.once(delay=5)
def late():
    print("I'm joining now")


@tasklet.loop(interval=5)
async def get_data():
    print(await tasklet.dash.aio_get_data('ch0',length=30))

    
@tasklet.loop(interval=3, ticks={'do_A':3, 'do_B': 5})
def do_the_work(tick):
    print("I'm still working")
    if tick.do_A:
        print("I am doing A")
    if tick.do_B:
        print("I am doing B")
    
    
    
@tasklet.mesh.on('sd.data.>')
def handle(headers, data):
    sender = headers.get('sender', 'unknown')
    print(f'{sender} is now at {data}.')

    

import random
x = 0

@tasklet.loop(interval=1.0)
def publish():
    global x
    x += random.gauss(0, 1)
    tasklet.mesh.publish('sd.data.randomwalk', x, headers={'sender':tasklet.mesh.mesh_id})


    
if __name__ == '__main__':
    tasklet.run(mesh_url='slowmq://localhost:18881')
