# Created by Sanshiro Enomoto on 9 July 2026 #

import time, numbers, secrets, asyncio, logging

import slowlette
from sd_component import Component
from slowpy.mesh import Mesh


class DataCache:
    def __init__(self):
        self._channel_table = {}
        self._last_data = {}

        
    def find_data_type(self, value):
        datatype = None
        if type(value) is list:
            for i in range(len(value)):
                if value[-(i+1)] is None:
                    continue
                value = value[-(i+1)]
                break
            else:
                value = None
                
        if value is None:
            pass
        elif isinstance(value, (int, float)):
            datatype = 'numeric'
        elif isinstance(value, str):
            datatype = 'string'
        elif isinstance(value, dict):
            if 'y' in value:
                datatype = 'graph'
            elif 'bins' in value:
                datatype = 'histogram'
            elif 'xbins' in value:
                datatype = 'histogram2d'
            elif 'table' in value:
                datatype = 'table'
            elif 'tree' in value:
                datatype = 'tree'
        else:
            try:
                float(value)
                datatype = 'numeric'
            except:
                pass

        return datatype

                
    def process_data(self, body):
        for channel, data in body.items():
            self._last_data[channel] = data
            if channel in self._channel_table:
                continue
            
            value = data.get('x', None)
            datatype = self.find_data_type(value)
            if datatype is None:
                logging.warning(f'Unknown data type: channel={channel}, value={value}')
                datatype = 'unknown'
            
            self._channel_table[channel] = { 'name': channel, 'type': datatype, 'streaming': True }

        
    def get(self, channel:str, default):
        return self._last_data.get(channel, default)
    
    
    @property
    def channel_table(self):
        return self._channel_table

        

class ChannelMergerResponse(slowlette.Response):
    def __init__(self, data_cache:DataCache):
        super().__init__(content=[])
        self._data_cache = data_cache

            
    def merge_response(self, response) -> None:
        if response.content is None:
            response.content = []
        elif type(response.content) is not list:
            logging.error(f'WebMesh:ChannelMergerResponse: bad response data type to merge: {type(response.content)}')
            return super().merge_response(response)
            
        existing_channels = set([ ch.get('name', '__') for ch in response.content ])
        self.content = [
            ch for name, ch in self._data_cache.channel_table.items()
            if name not in existing_channels
        ]
        super().merge_response(response)


        
class DataMergerResponse(slowlette.Response):
    def __init__(self, channels, length, to, data_cache):
        super().__init__(content=None)
        self._channels = channels
        self._to = to if to > 0 else to + time.time() + 3
        self._frm = self._to - length
        self._data_cache = data_cache

        
    def merge_response(self, response) -> None:
        """append the cached data to the response (typiaclly data from storage)
        - only if the channel does not exist, no matter which is newer. 
        - also time-series data will not be returned.
        """
            
        if response.content is None:
            response.content = {}
        elif type(response.content) is not dict:
            logging.error(f'WebMesh:DataMergerResponse: bad response data type to merge: {type(response.content)}')
            return super().merge_response(response)

        for ch in self._channels:
            if ch in response.content:
                continue     # data already provided from (an)other data source(s)
            
            data = self._data_cache.get(ch, None)
            if data is None:
                continue     # data not in the cache
            
            t = data.get('t')
            if not isinstance(t, numbers.Real):
                continue     # data is a time-series (or invalid)
            
            t = float(t) + float(data.get('start', 0))
            if t < self._frm or t > self._to:
                continue     # data not in range

            response.content[ch] = data
            
        return super().merge_response(response)


            
class WebMeshQueue(asyncio.Queue):
    """One SSE client. Allow three bursts of one message per subscribed topic."""
    def __init__(self):
        super().__init__()
        self.topics = set()
        self._capacity = 10

        
    @property
    def maxsize(self):
        limit = max(10, 3 * len(self.topics))
        # If a smaller limit would immediately overflow, let the backlog drain.
        if self.qsize() < limit:
            self._capacity = limit
        return self._capacity

    
    def full(self):
        return self.qsize() >= self.maxsize

    
    def discard_pending(self, topic):
        # Filter in FIFO order before shrinking the limit. Keep the same queue
        # because attach() may already be waiting on its get().
        for _ in range(self.qsize()):
            item = self.get_nowait()
            self.task_done()
            if topic is not None and item[0] != topic:
                self.put_nowait(item)


                
class WebMeshComponent(Component):
    def __init__(self, app, project):
        super().__init__(app, project)

        self._send_timeout = 10
        
        self.enabled = app.is_async
        self._mesh = None

        self._queue_lock = asyncio.Lock()
        self._topic_client_table: dict[str,set[str]] = {}     # topic -> set of client_id
        self._client_queue_table: dict[str, WebMeshQueue] = {}   # client_id -> input message queue
        self._client_stop_table: dict[str, asyncio.Event] = {}   # client_id -> stop event (on quque full)

        self._is_stopping = False
        self._data_cache = DataCache()

        self._topic_list = [
            'sd.task.life_event.>', 'sd.task.heartbeat.>', 'sd.task.stdout.>',
            'sd.log.>'
        ]

        
    def public_config(self):
        return { 'webmesh': {
            'enabled': self.enabled,
            'n_connections': len(self._client_queue_table),
            'subscribers': {
                topic: [ client_id[0:4] for client_id in clients ]
                for topic, clients in self._topic_client_table.items()
            },
        }}


    @slowlette.on_event('post_startup')
    async def startup(self):
        self._is_stopping = False
        if not self.enabled:
            return
        
        # this needs to be done in "post_startup", as SlowMQ (if used) must be running.
        if self._mesh is None:
            if self.project.mesh_url is None:
                logging.error(f'WebMesh: Mesh URL is not set')
            else:
                self._mesh = Mesh(self.project.mesh_url, name='sd_webmesh')
                await self._mesh.aio_start()
                await self._subscribe_mesh()
            
        
    @slowlette.on_event('pre_shutdown')
    async def pre_shutdown(self):
        # End SSE responses before Uvicorn waits for active HTTP requests.
        for stop_event in self._client_stop_table.values():
            stop_event.set()
        self._is_stopping = True
        if self._mesh is not None:
            await self._mesh.aio_stop()


    @slowlette.on_event('shutdown')
    async def shutdown(self):        
        if self._mesh is not None:
            await self._mesh.aio_close()
            self._mesh = None


    async def _subscribe_mesh(self):
        async def handle_message(headers, body):
            topic = headers.get('topic')

            # temporary topic matching
            subscribed_topic = topic
            if topic.startswith('sd.data.'):
                channel = '.'.join(topic.split('.')[3:])
                self._data_cache.process_data(body)
                subscribed_topic = f'sd.data.*.{channel}'
            elif topic.startswith('sd.form.'):
                subscribed_topic = '.'.join(topic.split('.')[:3] + ['>'])
            else:
                for prefix in self._topic_list:
                    if topic.startswith(prefix[:-1]):
                        subscribed_topic = prefix
                        break

            async with self._queue_lock:
                for client_id in tuple(self._topic_client_table.get(subscribed_topic, set())):
                    queue = self._client_queue_table.get(client_id)
                    stop_event = self._client_stop_table.get(client_id)
                    if queue is None or stop_event is None:
                        continue
                    try:
                        queue.put_nowait((subscribed_topic, headers, body))
                    except asyncio.QueueFull:
                        logging.warning(f'WebMesh client queue full; detaching {client_id}')
                        stop_event.set()
                        # Queue full can be caused by browser "suspend" (PC suspend on which the browser was running);
                        # No "http.disconnect" will be sent out in this case (no TCP FIN packet).
                        # Such cases can be detected only by Queue-Full
                        self._remove_subscriptions(client_id, queue)
                        
        await self._mesh.aio_subscribe('sd.data.>', handle_message)
        await self._mesh.aio_subscribe('sd.form.>', handle_message)
        for topic in self._topic_list:
            await self._mesh.aio_subscribe(topic, handle_message)
        
        
    @slowlette.eventstream('/event/webmesh/attach')
    async def attach(self, eventstream:slowlette.EventStream):
        if self._is_stopping:
            await eventstream.close()
            return
        client_id = secrets.token_urlsafe(32)
        try:
            await eventstream.accept()
        except Exception as e:
            logging.warning(f'EventStream Accept Failed: {e}')
            return
        logging.debug(f'Browser EventStream Connected: {client_id}')

        queue = WebMeshQueue()
        stop_event = asyncio.Event()

        async with self._queue_lock:
            self._client_queue_table[client_id] = queue
            self._client_stop_table[client_id] = stop_event
            if self._is_stopping:
                stop_event.set()
            
        queue_task = None
        send_task = None
        stop_task = asyncio.create_task(stop_event.wait())
        disconnect_task = asyncio.create_task(eventstream.wait_disconnected())
        disconnect_task.add_done_callback(lambda task: None if task.cancelled() else task.exception())
        
        try:
            await eventstream.send({'client_id': client_id}, event='register')
            
            while True:
                queue_task = asyncio.create_task(queue.get())
                done, _ = await asyncio.wait(
                    [ queue_task, disconnect_task, stop_task ],
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if disconnect_task in done or stop_task in done:
                    break

                subscribed_topic, headers, body = queue_task.result()
                queue.task_done()
                if subscribed_topic not in queue.topics:
                    continue
                message = {
                    'subscribed_topic': subscribed_topic,
                    'headers':headers,
                    'body':body
                }

                # send can block indefinitely if the peer stops reading (e.g, PC suspend)
                send_task = asyncio.create_task(eventstream.send(message, event='message'))
                done, _ = await asyncio.wait(
                    [ send_task, disconnect_task, stop_task ],
                    timeout = self._send_timeout,
                    return_when = asyncio.FIRST_COMPLETED,
                )
                if send_task not in done:
                    send_task.cancel()
                    if not done:
                        logging.debug(f'WebMesh EventStream timeout: detaching client: {client_id}')
                    break
                send_task.result()    # propagate EventStreamConnectionClosed, if any
                send_task = None

        except slowlette.EventStreamConnectionClosed:
            logging.debug(f'Browser EventStream Closed by Error: {client_id}')
            
        finally:
            tasks = [ task for task in (queue_task, send_task, stop_task) if task is not None ]
            for task in tasks:
                if not task.done():
                    task.cancel()
            if tasks:
                try:
                    await asyncio.wait(tasks, timeout=2.0)
                except asyncio.CancelledError:
                    pass
            if disconnect_task is not None and not disconnect_task.done():
                disconnect_task.cancel()
                # cancel might not be delivered due to the shutdown process of the ASGI receive function,
                # so we do not "(a)wait" it here

            try:
                async with self._queue_lock:
                    self._remove_subscriptions(client_id, queue)
                    self._client_queue_table.pop(client_id, None)
                    self._client_stop_table.pop(client_id, None)
            except BaseException:  
                pass  # including interruption of lock acquisition by an CancelledError

            try:
                await asyncio.wait_for(
                    self._mesh.aio_publish(f'sd.web.data.subscription.{client_id}', {
                        'action': 'unsubscribe',
                        'client': client_id,
                    }),
                    timeout=2.0
                )
            except BaseException:
                pass

            await eventstream.close()
            logging.debug(f'Browser EventStream Closed: {client_id}')
            
            
    @slowlette.post('/api/webmesh/subscribe')
    async def subscribe(self, doc:slowlette.DictJSON):
        client_id = doc.get('client_id')
        topic = doc.get('topic')
        
        if not client_id:
            return { 'status': 'error', 'message': f'missing client id' }
        if not (topic.startswith('sd.data.*.') or topic.startswith('sd.form.') or topic in self._topic_list):
            return { 'status': 'error', 'message': f'invalid topic: {topic}' }

        async with self._queue_lock:
            queue = self._client_queue_table.get(client_id)
            if queue is None or self._client_stop_table[client_id].is_set():
                return { 'status': 'error', 'message': f'unknown client id: {client_id}' }

            queue.topics.add(topic)
            self._topic_client_table.setdefault(topic, set()).add(client_id)

        if self._mesh is not None and topic.startswith('sd.data.*.'):
            await self._mesh.aio_publish(f'sd.web.data.subscription.{client_id}', {
                'action': 'subscribe',
                'client': client_id,
            })
                                             
        return { 'status': 'ok' }
            

    def _remove_subscriptions(self, client_id, queue, topic=None):
        # Called under _queue_lock. Keep both directions of the index in sync.
        topics = queue.topics if topic is None else {topic}
        for name in topics:
            clients = self._topic_client_table.get(name)
            if clients is not None:
                clients.discard(client_id)
                if not clients:
                    del self._topic_client_table[name]
        if topic is None:
            queue.topics.clear()
        else:
            queue.topics.discard(topic)


    @slowlette.post('/api/webmesh/unsubscribe')
    async def unsubscribe(self, doc:slowlette.DictJSON):
        """Omit topic to unsubscribe all. Otherwise remove one exact subscription."""
        client_id = doc.get('client_id')
        topic = doc.get('topic', None)
        
        if not client_id:
            return { 'status': 'error', 'message': f'missing client id' }
        
        async with self._queue_lock:
            queue = self._client_queue_table.get(client_id)
            if queue is None or (topic is not None and topic not in queue.topics):
                return { 'status': 'ok' }  # already unsubscribed

            queue.discard_pending(topic)
            self._remove_subscriptions(client_id, queue, topic)

        if self._mesh is not None and (topic is None or topic.startswith('sd.data.*.')):
            await self._mesh.aio_publish(f'sd.web.data.subscription.{client_id}', {
                'action': 'unsubscribe',
                'client': client_id,
            })

        return { 'status': 'ok' }


    @slowlette.post('/api/webmesh/publish/{topic}')
    async def publish(self, topic:str, doc:slowlette.DictJSON):
        if topic is None or len(topic) == 0:
            return { 'status': 'error', 'message': f'bad topic name: {topic}' }
        
        if not self._mesh:
            return { 'status': 'error', 'message': f'SlowMesh not running' }

        await self._mesh.aio_publish(topic, doc)
            
        return { 'status': 'ok' }


    @slowlette.get('/api/channels')
    async def get_stream_channels(self):
        return ChannelMergerResponse(self._data_cache)

    
    @slowlette.get('/api/data/{*}')
    async def api_get_data(self, request:slowlette.Request, length:float=3600, to:float=0):
        path_channels = request.path_str[len('/api/data/'):]   # channel name might contain "/"
        channels = path_channels.split(',') if path_channels else []
        return DataMergerResponse(channels, length, to, self._data_cache)
