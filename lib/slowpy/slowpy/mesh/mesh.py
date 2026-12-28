# Created by Sanshiro Enomoto on 23 March 2026 #

import os, time, re, uuid, socket, threading, asyncio, inspect, logging, traceback
from collections.abc import Callable
from urllib.parse import urlsplit
from typing import Any, overload

from slowpy.control import ControlNode, control_system as ctrl


class MeshPacket:
    def __init__(self):
        self.topic_prefix = None
        

    def to(self, topic_prefix:str):
        self.topic_prefix = topic_prefix
        return self
    
        
    def pack(self):
        """
        - return value: tuple of (topic, headers, body)
        """
        return (None, None, None)


    @classmethod
    def unpack(cls, headers, body):
        return MeshPacket()


    
class CallbackFunction:
    def __init__(self, func, name:str, opts:dict|None=None):
        self.func = func
        self.name = name
        self.opts = dict(opts or {})

        self.running_tasks = set()

        concurrency = self.opts.get('concurrency', 'sync')
        if concurrency not in [ 'sync', 'single', 'parallel' ]:
            raise ValueError(f'bad concurrency option: {name}(): {concurrency}')
        
    
class Mesh:
    _mesh_sequence_id = 0
    
    def __init__(self,
        url: str|None = None,
        *,
        name: str|None = None,
        rpc_timeout: float = 5,
        loop_timeout: float = 0.1,
        stop_on_error = False,
        sep: str|None = '.',
        single_wc: str|None = '*',
        tail_wc: str|None = '>'
    ):
        self._loop_timeout = loop_timeout
        self._rpc_timeout = rpc_timeout
        
        self._stop_on_error = stop_on_error
        self._had_error = False

        self._sep_mesh = sep
        self._single_wc_mesh = single_wc
        self._tail_wc_mesh = tail_wc
        
        self._sep = sep
        self._single_wc = single_wc
        self._tail_wc = tail_wc
        self._pubargs = {}
        self._subargs = { 'timeout': self._loop_timeout }
        
        self._name = name
        self._mesh_id = None
        self._is_running = False
        self._event_loop = None   # main event loop; used to schedule coroutines from worker threads
        
        self._rpc_count = 0
        self._reply_queues = {}  # CorrelationID(str) -> asyncio.Queue
        self._reply_lock = asyncio.Lock()
        self._max_rpc_parallel_tasks = 100
        
        self._callback_tasks = set()
        self._background_tasks = set()
        self._subscription_callbacks = [] # tuple(topic:str, func:Callable)
        self._function_table = {  # FunctionName:str -> func:CallbackFunction
            '_sd_node_call': CallbackFunction(self._handle_node_call, '_sd_node_call')
        }
        self._exported_nodes = {}

        self._registry = Registry(self)
        
        if url is not None:
            self.connect(url, name)
        else:
            self._pubsub = ctrl.import_control_module('AsyncLocalPubsub').async_localpubsub()

        
    def connect(self, url:str, name:str|None=None):
        if url is None:
            return

        if name is not None:
            self._name = name
        elif self._name is None:
            self._name = os.path.splitext(os.path.basename(inspect.stack()[-1].filename))[0]
            self._name = re.sub(r'[^a-zA-Z0-9]', '_', self._name)

        if self._mesh_id is None:
            Mesh._mesh_sequence_id += 1
            self._mesh_id = f'{self._name}_{socket.gethostname()}_{os.getpid()}_{Mesh._mesh_sequence_id}'
            self._mesh_id = re.sub(r'[^a-zA-Z0-9]', '_', self._mesh_id)
        
        try:
            o = urlsplit(url)
            if o.scheme in ['slowmq', 'slowdash']:
                self._pubsub = ctrl.import_control_module('AsyncSlowMQ').async_slowmq(
                    f'slowmq://{o.netloc}', name=self._mesh_id
                )
                self._sep, self._single_wc, self._tail_wc = tail_wc = '.', '*', '>'
            elif o.scheme in ['slowmqs', 'slowdashs']:
                self._pubsub = ctrl.import_control_module('AsyncSlowMQ').async_slowmq(
                    f'slowmqs://{o.netloc}', name=self._mesh_id
                )
                self._sep, self._single_wc, self._tail_wc = tail_wc = '.', '*', '>'
            elif o.scheme == 'nats':
                self._pubsub = ctrl.import_control_module('AsyncNATS').async_nats(url)
                self._sep, self._single_wc, self._tail_wc = tail_wc = '.', '*', '>'
            elif o.scheme == 'mqtt':
                self._pubsub = ctrl.import_control_module('AsyncMQTT').async_mqtt(o.hostname, o.port or 1883)
                self._sep, self._single_wc, self._tail_wc = tail_wc = '/', '+', '#'
            elif o.scheme == 'redis':
                self._pubsub = ctrl.import_control_module('AsyncRedis').async_redis(url)
                self._sep, self._single_wc, self._tail_wc = tail_wc = ':', '*', '*'
            elif o.scheme in ['amqp', 'rabbitmq', 'rmq']:
                amqp = ctrl.import_control_module('AsyncRabbitMQ').async_rabbitmq(f'amqp://{o.netloc}')
                if len(o.path) > 1:
                    self._pubsub = amqp.topic_exchange(o.path[1:])
                else:
                    logging.error('Mesh: AMQP (RabbitMQ) requries an exchange name')
                self._sep, self._single_wc, self._tail_wc = tail_wc = '.', '*', '#'
            else:
                self._pubsub = ctrl.import_control_module('AsyncLocalPubsub').async_localpubsub()
                logging.error(f'Mesh: unknown pubsub type: {o.scheme}')
        except Exception as e:
            self._pubsub = ctrl.import_control_module('AsyncLocalPubsub').async_localpubsub()
            logging.error(e)


    @property
    def name(self):
        return self._name
    
            
    @property
    def mesh_id(self):
        return self._mesh_id
    
            
    @property
    def registry(self):
        return self._registry
    
            
    def export_functions(self):
        return { name:func for name,func in self._function_table.items() if not name.startswith('_sd_') }

    
    def export_variables(self):
        return self._exported_nodes


    def _convert_topic(self, topic:str):
        converted = topic
        
        if self._sep_mesh is not None and self._sep_mesh != self._sep:
            if topic.count(self._sep):
                logging.warning(f'Mesh: Separator char "{self._sep}" is used in topic "{topic}"')
            converted = converted.replace(self._sep_mesh, self._sep)
            
        if self._single_wc_mesh is not None and self._single_wc_mesh != self._single_wc:
            converted = converted.replace(self._single_wc_mesh, self._single_wc)
            if topic.count(self._single_wc):
                logging.warning(f'Mesh: Wildcard char "{self._single_wc}" is used in topic "{topic}"')
            
        if self._tail_wc_mesh is not None and self._tail_wc_mesh != self._tail_wc:
            converted = converted.replace(self._tail_wc_mesh, self._tail_wc)
            if topic.count(self._tail_wc):
                logging.warning(f'Mesh: Wildcard char "{self._tail_wc}" is used in topic "{topic}"')

        return converted

            
    async def aio_close(self):
        await self.aio_stop()
        try:
            await self._pubsub.aio_close()
        except:
            pass
            
            
    async def aio_start(self):
        """ start async tasks to handle subscription and RPC messages
        - This function (await aio_start()) returns immediately without blocking.
        - The created tasks can be stopped by aio_stop().
        """
        
        self._event_loop = asyncio.get_running_loop()
        
        if self._mesh_id is None:
            logging.info('Mesh: Local loopback mesh is used')
            return
                
        await self.aio_stop()
        self._is_running = True

        await self._start_coro(self._start_rpc_call_handler())
        await self._start_coro(self._start_rpc_reply_handler())
        for topic, func in self._subscription_callbacks:
            await self._start_coro(self._start_subscription_handler(topic, func))
                        
        
    async def _start_coro(self, coro):
        task = asyncio.create_task(coro)
        task.add_done_callback(self._callback_tasks.discard)
        self._callback_tasks.add(task)
        
        
    async def aio_stop(self):
        self._is_running = False
        tasks = list(self._callback_tasks)
        self._callback_tasks.clear()
        for task in tasks:
            task.cancel()

        if tasks:
            try:
                await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=5.0)
            except asyncio.TimeoutError:
                logging.error(f'Mesh: some tasks did not stop within timeout')
            except Exception as e:
                logging.error(f'Mesh: error during clean up: {e}')


    def publisher(self, topic:str):
        '''async-set type publisher (control node)
        '''
        return self._pubsub.publisher(self._convert_topic(topic), **self._pubargs).json()


    def subscriber(self, topic:str):
        '''async-get type subscription (control node)
        '''
        return self._pubsub.subscriber(self._convert_topic(topic), **self._subargs).json()

    @overload
    async def aio_publish(self, topic:str, /, value=None, *, headers:dict|None=None) -> None: ...
    @overload 
    async def aio_publish(self, packet:MeshPacket, /) -> None: ...
    async def aio_publish(self, target, value=None, *, headers:dict|None=None):
        '''direct publish
        '''
        if isinstance(target, MeshPacket):
            t, h, b = target.pack()
            return await self.publisher(t).headers(h).aio_set(b)
    
        return await self.publisher(target).headers(headers or {}).aio_set(value)

    
    @overload
    def publish(self, topic:str, /, value=None, *, headers:dict|None=None) -> None: ...
    @overload 
    def publish(self, packet:MeshPacket, /) -> None: ...
    def publish(self, target, value=None, *, headers:dict|None=None):
        '''no-async direct publish; this needs an eventloop somewhere
        - can be called from the event loop thread or from a worker thread (e.g., sync RPC callbacks)
        '''
        self.schedule_coroutine(self.aio_publish(target, value, headers=headers))


    def schedule_coroutine(self, coro):
        '''schedules a coroutine without waiting (fire and forget)
        - On the event-loop thread: scheduled as a task on the running loop.
        - On a worker thread (e.g., sync RPC callbacks run by asyncio.to_thread()):
          scheduled on the Mesh main loop by run_coroutine_threadsafe().
        '''
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
            
        if loop is not None:
            task = loop.create_task(coro)
            self._background_tasks.add(task)   # keep a reference until done
            task.add_done_callback(self._on_background_task_done)
            return
        
        main_loop = self._event_loop
        if main_loop is None or main_loop.is_closed() or not main_loop.is_running():
            coro.close()
            raise RuntimeError('Mesh: no running event loop to schedule the coroutine (Mesh not started?)')
        
        future = asyncio.run_coroutine_threadsafe(coro, main_loop)
        future.add_done_callback(self._on_background_task_done)

        
    def _on_background_task_done(self, task):
        self._background_tasks.discard(task)
        try:
            if task.cancelled():
                return
            e = task.exception()
        except BaseException:
            return
        if e is not None:
            logging.error(f'Mesh: error in background task: {e}')

    
    async def aio_subscribe(self, topic:str, func):
        '''callback type subscription
        '''
        if self._is_running:
            await self._start_coro(self._start_subscription_handler(topic, func))
        else:
            self._subscription_callbacks.append((topic, func))


    async def aio_call(self, name:str, *args, **kwargs):
        try:
            reply = await self.aio_call_many(name, list(args), dict(kwargs), expected_replies=1, raise_on_timeout=True)
        except Exception as e:
            raise e
        
        if len(reply) != 1:
            raise Exception(f'Mesh: RPC error: {name}: no reply')
        # "accepted": started in background (concurrency = single or parallel); return_value is None
        if reply[0].get('status').lower() not in ['ok', 'accepted']:
            raise Exception(f'Mesh: RPC remote error: {name}: {reply[0].get("message")}')
        
        return reply[0].get('return_value')
    
        
    async def aio_call_many(self, name:str, args:list, kwargs:dict, *, expected_replies:int|None=None, timeout:float|None=None, raise_on_timeout:bool=False):
        """ invokes a RPC call which might be received by multiple PRC handlers
        Arguments:
          - name (str): name of the remote function, "{module_name}.{function_name}"
          - args (list[Any]): ordered argments
          - kwargs (dict[str,Any]): keyword argments
          - expected_replies (int|None): the number of expected replies, None for unknown/unlimited (controlled by timeout)
          - timeout (float|None): maximum time to wait for replies, None for the default Mesh-global RPC timeout        
          - raise_on_timeout (bool): if True, an exception will be raised; otherwise, will return a shorter repliy list
        Return Value (list[dict[str,Any]]): list of replies
        """
        
        if self._mesh_id is None:
            if raise_on_timeout:
                raise Exception(f'Mesh: RPC error: Mesh not connected')
            else:
                return []
        
        if len(name) == 0:
            if raise_on_timeout:
                raise Exception(f'Mesh: RPC timeout: empty RPC name: {name}()')
            else:
                return []
        
        name = re.sub(r'[^a-zA-Z0-9\.]', '_', name)
        self._rpc_count += 1
        
        dots = name.count('.')
        if dots == 0:
            module_name = '__broadcast'  # not implemented yet (no receiver subscription)
            function_name = name
            reply_to = None
        else:
            module_name, function_name = name.rsplit('.', 1)
            reply_to = self._sep_mesh.join(['sd.rpc_reply', self._mesh_id])
        topic = self._sep_mesh.join(['sd.rpc', module_name])
        correlation_id = str(self._rpc_count)  # NATS can handle only str in headers...
        headers = {
            'sender': self._name,
            'sender_id': self._mesh_id,
            'reply_to': reply_to,
            'correlation_id': correlation_id,
            'message_id': str(uuid.uuid4()),
            'module': module_name,
            'function': function_name,
        }
        body = {
            'args': args,
            'kwargs': kwargs
        }

        reply_queue = asyncio.Queue()
        self._reply_queues[correlation_id] = reply_queue
        timeout_error = None
        
        try:
            await self.aio_publish(topic, body, headers=headers)

            replies = []
            start = time.monotonic()
            end = start + (timeout or self._rpc_timeout)
            while not ctrl.is_stop_requested():
                try:
                    replies.append(await asyncio.wait_for(reply_queue.get(), timeout=self._loop_timeout))
                    if expected_replies is not None and len(replies) >= expected_replies:
                        break
                except (asyncio.TimeoutError, asyncio.QueueEmpty):
                    pass
                now = time.monotonic()
                if now > end:
                    if expected_replies is not None and len(replies) < expected_replies:
                        timeout_error = f'Mesh: RPC timeout: {name}(): n-replies: {len(replies)}'
                    break

        except Exception as e:
            logging.warning(f'Mesh: RPC error: {name}(): {e}')
            if self._stop_on_error:
                self._had_error = True
                ctrl.stop()
                
        finally:
            async with self._reply_lock:
                del self._reply_queues[correlation_id]

        if timeout_error is not None:
            logging.warning(timeout_error)
            if raise_on_timeout:
                raise Exception(timeout_error)
                
        return replies


    def remote_node(self, name:str):
        return RemoteControlNode(self, name)
        
        
    def on(self, topic:str):
        """decorator to make a subscription message handler
        Args:
        - topic: path pattern to match
        """
        def wrapper(func):
            self._subscription_callbacks.append((topic, func))
            func._slowpy_task = True
            return func
        return wrapper


    def export(self, *args, **kwargs):
        """
        USAGE 1: decorator to mark the function mesh-callable
        USAGE 2: usual method to export a function or node
        """
        # def export(self, name:str, node:ControlNode)
        if len(args) == 2 and isinstance(args[0], str) and isinstance(args[1], ControlNode):
            name = args[0]
            node = args[1]
            self._exported_nodes[name] = node

        # def export(self, name:str, func:callable, /, **kwargs)
        elif len(args) == 2 and isinstance(args[0], str) and callable(args[1]):
            name = args[0]
            func = args[1]
            self._function_table[name] = CallbackFunction(func, name, kwargs)
            try:
                func._slowpy_task = True
            except: # func might not have a dict
                pass

        # decorator without (): e.g., @mesh.export
        elif len(args) == 1 and callable(args[0]):
            func = args[0]
            name = func.__name__
            self._function_table[name] = CallbackFunction(func, name)
            try:
                func._slowpy_task = True   
            except: # func might not have a dict
                pass
            return func
            
        # decorator with (): e.g., @mesh.export(**kwargs)
        else:
            def wrapper(func):
                name = kwargs.get('name', func.__name__)
                opts = { k:v for k,v in kwargs.items() if k != 'name' }
                self._function_table[name] =  CallbackFunction(func, name, opts)
                try:
                    func._slowpy_task = True
                except: # func might not have a dict
                    pass
                return func
            return wrapper
        
        
    async def _start_subscription_handler(self, topic, func):
        params = inspect.signature(func).parameters
        nargs = len(params)
        if nargs > 2:
            logging.error(f'Invalid mesh message handler: wrong number of arguments')
            return None

        subscriber = self.subscriber(topic)
        while not ctrl.is_stop_requested():
            try:
                headers, data = await subscriber.aio_get()
                if data is None:
                    continue
                
                if nargs == 0:
                    result = func()
                elif nargs == 1:
                    p0 = [ v for v in params.values() ][0]
                    annotation = p0.annotation
                    if issubclass(annotation, MeshPacket):
                        result = func(annotation.unpack(headers, data))
                    else:
                        result = func(data)
                elif nargs == 2:
                    result = func(headers, data)
                    
                if asyncio.iscoroutine(result):
                    await result
                    
            except Exception as e:
                logging.error(f'Mesh: error in subscription callback: {func.__name__}(): {e}')
                tb = traceback.format_exc()
                if tb is not None and len(tb.strip()) > 0:
                    logging.info(tb)
                if self._stop_on_error:
                    self._had_error = True
                    ctrl.stop()

                        
    async def _start_rpc_call_handler(self):
        topic = self._sep_mesh.join(['sd.rpc', self._name])
        subscriber = self.subscriber(topic)
        try:
            while not ctrl.is_stop_requested():
                headers, data = await subscriber.aio_get()
                if data is None:
                    continue
                if headers.get('sender_id') == self._mesh_id:
                    continue
                result = await self._start_rpc_function(
                    headers.get('function'), *data.get('args',[]), **data.get('kwargs',{})
                )
                reply_to = headers.get('reply_to')
                if reply_to is not None:
                    reply_headers = { k:v for k,v in headers.items() if k not in ['topic', 'reply_to', 'message_id'] }
                    reply_headers.update({
                        'sender': self._name,
                        'sender_id': self._mesh_id,
                        'message_id': str(uuid.uuid4()),
                    })
                    await self.aio_publish(reply_to, result, headers=reply_headers)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.error(f'Mesh: rpc_call_handler: {e}')
    

    async def _start_rpc_reply_handler(self):
        topic = self._sep_mesh.join(['sd.rpc_reply', self._mesh_id])
        subscriber = self.subscriber(topic)
        try:
            while not ctrl.is_stop_requested():
                headers, data = await subscriber.aio_get()
                if data is None:
                    continue
                logging.debug(f'Mesh: RPC Reply: {data}')
                correlation_id = headers.get('correlation_id', "NONE")
                async with self._reply_lock:
                    queue = self._reply_queues.get(correlation_id, None)
                    if queue is not None:
                        await queue.put(data)
                    else:
                        rpc_name = f"{headers.get('module')}.{headers.get('function')}()"
                        logging.warning(f'RPC reply not processed: received multiple replies or the reply is too late: {rpc_name}')
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.error(f'Mesh: rpc_reply_handler: {e}')

        
    async def _start_rpc_function(self, function_name:str, *args, **kwargs):
        logging.debug(f'Mesh: RPC Call: {function_name}({args}, {kwargs})')
        
        func = self._function_table.get(function_name)
        if func is None:
            return { 'status': 'error', 'message': f'no such function: {function_name}', 'return_value': None }
        concurrency = func.opts.get('concurrency', 'sync')
            
        if concurrency == 'sync':
            return await self._execute_rpc_function(func, args, kwargs)
        
        elif concurrency in ['single', 'parallel']:
            if concurrency == 'single' and len(func.running_tasks) > 0:
                lapse = int(time.monotonic() - next(iter(func.running_tasks))._sd_start_time)
                return { 'status': 'notice', 'message': f'already running ({lapse} s)', 'return_value': None }
                
            if len(func.running_tasks) >= self._max_rpc_parallel_tasks:
                return { 'status': 'error', 'message': f'too many parallel tasks: {function_name}', 'return_value': None }
                
            def on_done(task):
                func.running_tasks.discard(task)
                if task.cancelled():
                    logging.info(f'background function cancelled: {function_name}')
                else:                        
                    result = task.result()
                    if result.get('status') == 'ok':
                        logging.info(f'background function completed: {function_name}')
                    else:
                        logging.warning(f'background function error: {function_name}: {result.get("message","")}')
                        
            task = asyncio.create_task(self._execute_rpc_function(func, args, kwargs))
            task._sd_start_time = time.monotonic()
            func.running_tasks.add(task)
            task.add_done_callback(on_done)
            return { 'status': 'accepted', 'message': f'task scheduled: {function_name}', 'return_value': None }
            
        else:
            return { 'status': 'error', 'message': f'bad concurrency option: {concurrency}', 'return_value': None }

        
    async def _execute_rpc_function(self, func, args, kwargs):
        try:
            if self._event_loop is None:
                self._event_loop = asyncio.get_running_loop()
            if inspect.iscoroutinefunction(func.func):
                result = func.func(*args, **kwargs)
            else:
                result = asyncio.to_thread(func.func, *args, **kwargs)
                if asyncio.iscoroutine(result):
                    result = await result
            if asyncio.iscoroutine(result):  # extra "await", in case func is an object with async def __call__
                result = await result
            return { 'status': 'ok', 'message': 'ok', 'return_value': result }
        
        except asyncio.CancelledError:
            raise
        except (KeyboardInterrupt, SystemExit):
            raise
        
        except BaseException as e:
            logging.error(f'Mesh: error in RPC callback: {func.name}(): {e}')
            tb = traceback.format_exc()
            if tb is not None and len(tb.strip()) > 0:
                logging.info(tb)
            if self._stop_on_error:
                self._had_error = True
                ctrl.stop()
            return { 'status': 'error', 'message': str(e), 'return_value': None }
        
        
    async def _handle_node_call(self, *args, **kwargs):
        node_name = kwargs.get('node_name')
        method = kwargs.get('method')
        node = self._exported_nodes.get(node_name)
        if node is None:
            raise Exception(f'unknown node: "{node_name}"')

        if method == 'set':
            return await node.aio_set(kwargs.get('value'))
        if method == 'get':
            return await node.aio_get()
        
        raise Exception(f'bad node method: {node_name}.{method}()')

    

class RemoteControlNode:
    def __init__(self, mesh, name, *, timeout=None):
        self._mesh = mesh
        self._name = name
        self._timeout = timeout

        names = name.split('.', 1)
        if len(names) == 2:
            self._module_name = names[0]
            self._node_name = names[1]
        else:
            raise Exception(f'Mesh: bad remote node name: {self._name}')

            
    async def aio_set(self, value):
        reply = await self._mesh.aio_call_many(
            f'{self._module_name}._sd_node_call',
            [], { 'node_name': self._node_name, 'method': 'set', 'value': value },
            expected_replies=1, timeout=self._timeout
        )

        if len(reply) != 1:
            raise Exception(f'Mesh: remote node RPC error: {self._name}.aio_set(): no reply')
        if reply[0].get('status').lower() != 'ok':
            raise Exception(f'Mesh: remote node RPC error: {self._name}.aio_set(): {reply[0].get("message")}')

        return reply[0].get('return_value')

    
    async def aio_get(self):
        reply = await self._mesh.aio_call_many(
            f'{self._module_name}._sd_node_call',
            [], { 'node_name': self._node_name, 'method': 'get' },
            expected_replies=1, timeout=self._timeout
        )

        if len(reply) != 1:
            raise Exception(f'Mesh: remote node RPC error: {self._name}.aio_get(): no reply')
        if reply[0].get('status').lower() != 'ok':
            raise Exception(f'Mesh: remote node RPC error: {self._name}.aio_get(): {reply[0].get("message")}')

        return reply[0].get('return_value')



class Registry:
    def __init__(self, mesh, *, module_name='sd_mesh_registry'):
        self._mesh = mesh
        self._module_name = module_name

            
    async def aio_set(self, key, value, *, cas_revision:int|None=None) -> int|None:
        """
        Arguments:
          - key (str): key
          - value (Any): value to write
          - cas_revision (int|None): write only if the CAS revision matches; None not to use CAS
        Return Value (int|None): new CAS revision on success, None otherwise (typically CAS mismatch)
        """
        try:
            return await self._mesh.aio_call(f'{self._module_name}.set', key, value, cas_revision=cas_revision)
        except Exception as e:
            raise Exception(f'Registry.aio_set({key}): {e}')

    
    async def aio_get(self, key:str, default:Any=None, *, with_meta:bool=False) -> Any:
        """
        Arguments:
          - key (str): key for the element to read; if it ends with a separater character,
            the key is treated as a subtree prefix and the tree under it is returned as a dict.
          - default (Any): value to return if the key does not exist
          - with_meta (bool): if True, return the full registry record including the value and the meta info
        Return Value (Any): value or meta including the value on success, the provided default otherwise
        """
        try:
            return await self._mesh.aio_call(f'{self._module_name}.get', key, default, with_meta=with_meta)
        except Exception as e:
            raise Exception(f'Registry.aio_get({key}): {e}')
        

    async def aio_keys(self, prefix:str='', limit:int|None=1000)->list[str]:
        """
        Arguments:
          - prefix (str): key prefix for filtering
          - limit (int|None): maximum length of the list, None for no limit
        Return Value (list[str]): list of matching keys (full path including the prefix)
        """
        try:
            return await self._mesh.aio_call(f'{self._module_name}.keys', prefix, limit=limit)
        except Exception as e:
            raise Exception(f'Registry.aio_keys({prefix}): {e}')

    
    async def aio_delete(self, key:str, *, cas_revision:int|None=None) -> bool:
        """
        Arguments:
          - key (str): key for the element to delete
          - cas_revision (int|None): delete only if the CAS revision matches; None not to use CAS
        Return Value (bool): True on success, False otherwise (key error or CAS mismatch)
        """
        try:
            return await self._mesh.aio_call(f'{self._module_name}.delete', key, cas_revision=cas_revision)
        except Exception as e:
            raise Exception(f'Registry.aio_delete({key}): {e}')
