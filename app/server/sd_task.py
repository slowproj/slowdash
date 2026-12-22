# Created by Sanshiro Enomoto on 3 June 2026 #

import sys, os, glob, time, subprocess, shlex, copy, re, json, asyncio, logging
from typing import Any
from pathlib import Path

import slowlette
from sd_component import Component
from slowpy.mesh import Mesh, MeshLogHandler


class MeshRequest:
    def __init__(self, doc:dict):
        self.topic_name:str|None = None
        self.module_name:str = ''
        self.function_name:str = ''
        self.params:dict = {}
        self.error:str|None = None

        self._parse(doc)


    def __str__(self):
        if self.error is not None:
            return f'Error({self.error})'

        if self.topic_name is not None:
            name = f'publish {self.topic_name}'
        elif self.module_name:
            name = self.module_name + '.' + (self.function_name or '[NO_FUNCTION_NAME]')
        else:
            name = '[INVALID_NAME]'
        
        return name + f'({",".join([k+"="+repr(v) for k,v in self.params.items()])})'

    
    def _parse(self, doc:dict):
        topic_name, module_name, function_name, params = None, '', '', {}

        name, args = '', ''
        for key, value in doc.items():
            if len(key) > 2 and ('(' in key) and key.endswith(')'):
                [name, args] = key.split('(', 1)
                if name.lower().startswith('publish '):
                    topic_name = name[len('publish '):]
                else:
                    # for backwards compatibility
                    for modifier in [ 'await ', 'reentrant ', 'async ', 'parallel ' ]:
                        if name.lower().startswith(modifier):
                            logging.warning(f'RPC modifier "{modifier}" is obsolete')
                            name = name[len(modifier):]
                            break
                    split_names = name.split('.', 1)
                    if len(split_names) == 2:
                        [module_name, function_name] = split_names
            else:
                params[key] = value
                
        if topic_name is not None:
            if not topic_name[0].isalpha() or not topic_name.replace('_','a').replace('.','a').replace('/','a').isalnum():
                self.error = f'bad topic name: {name}'
                return
        elif len(module_name) == 0:
            return   # not for this component
        elif not module_name[0].isalpha() or not module_name.replace('_', 'a').isalnum():
            self.error = f'bad module name: {name}'
            return
        elif len(function_name) == 0 or not function_name[0].isalpha() or not function_name.replace('_', 'a').isalnum():
            self.error = f'bad function name: {name}'
            return

        arg_params = {}
        key, value = '', ''
        in_key, quote = True, None
        for ch in args:
            if in_key:
                if ch == ' ':
                    pass
                elif ch == '=':
                    in_key = False
                elif ch == ')':
                    if (len(key) > 0):
                        self.error = f'{name}: bad argument list: {args}'
                        return
                    break
                else:
                    if (len(key) == 0 and not ch.isalpha()) or (not ch.isalnum()):
                        self.error = f'{name}: bad argument name: {args}'
                        return
                    key += ch
            else:
                if ch in [ '"', "'" ]:
                    if ch == quote:
                        quote = None
                    else:
                        quote = ch
                if ch not in  [',', ')'] or quote is not None:
                    value += ch
                else:
                    arg_params[key] = value
                    key, value = '', ''
                    in_key = True
        if len(key) > 0 or len(value) > 0:
            self.error = f'{name}: bad argument list: {args}'
            return
        
        params.update(arg_params)
        for key, value in params.items():
            if not key.replace('_', 'a').isalnum():
                self.error = f'{name}: bad parameter name: {key}'
                self.params = {}
                return
            try:
                self.params[key] = json.loads(value)
            except Exception:
                self.params[key] = value

        if topic_name is not None:
            self.topic_name = topic_name
        else:
            self.module_name = module_name
            self.function_name = function_name
                

            
class TaskFunctionProxy:
    class Argument:
        def __init__(self, arg_name:str, arg_spec:dict):
            self.name = arg_name
            
            value_type = arg_spec.get('type')
            if value_type == 'int':
                self.Type = int
            elif value_type == 'float':
                self.Type = float
            elif value_type == 'str':
                self.Type = str
            elif value_type == 'bool':
                self.Type = bool
            else:
                self.Type = None

            self.has_default = ('default' in arg_spec)
            self.default_value = arg_spec.get('defalut')

            
        def apply(self, params:dict[str,Any]):
            if self.name not in params:
                if self.has_default:
                    return self.default_value
                else:
                    raise Exception(f'keyword argument required: {self.name}')

            value = params.get(self.name)
            if self.Type is None:
                return value
            
            try:
                return self.Type(value)
            except:
                raise Exception(f'"{self.name}": expected a {self.Type.__name__}, received: {value}')
                

    def __init__(self, name:str, func_spec:dict):
        self.name = name
        self.has_arbitrary_keywords = func_spec.get('arbitrary_keywords', False)
        self.kwargs = {
            arg_name: self.Argument(arg_name, arg_spec)
            for arg_name, arg_spec in func_spec.get('kwargs', {}).items()
        }


    def match_kwargs(self, params:dict[str,Any]):
        kwargs = {}
        for arg_name, arg in self.kwargs.items():
            kwargs[arg_name] = arg.apply(params)
            
        if self.has_arbitrary_keywords:
            for param_name, param_value in params.items():
                if param_name not in kwargs:
                    kwargs[param_name] = param_value

        return kwargs
            


class TaskVariableProxy:
    def __init__(self, name:str, var_spec:dict):
        self.name = name
        self.spec = copy.deepcopy(var_spec)
        
        self._remote_node = None


    async def aio_get(self, mesh:Mesh):
        if not self._remote_node:
            self._remote_node = mesh.remote_node(self.name)

        return await self._remote_node.aio_get()
            
            
    
class TaskProxy:
    def __init__(self, taskspec:dict):
        self._spec = copy.deepcopy(taskspec)
        
        self._mesh_id = self._spec['mesh_id']
        self._name = self._spec.get('name', self._mesh_id)
        self._heartbeat_expire = self._spec.get('timestamp', time.time()) + self._spec.get('heartbeat_interval', 0)
        self._is_dead = False
        
        self._functions = {
            func_name: TaskFunctionProxy(func_name, func_spec)
            for func_name, func_spec in self._spec.get('functions', {}).items()
        }
        self._variables = {
            var_name: TaskVariableProxy(f'{self._name}.{var_name}', var_spec)
            for var_name, var_spec in self._spec.get('variables', {}).items()
        }
        self._contents = {
            cont_name: { 'content_type': cont_spec.get('content_type') }
            for cont_name, cont_spec in self._spec.get('contents', {}).items()
        }

        
    @property
    def mesh_id(self):
        return self._mesh_id

    
    @property
    def name(self):
        return self._name

    
    @property
    def spec(self):
        return self._spec


    @property
    def contents(self):
        return self._contents


    async def process_command(self, request:MeshRequest, mesh:Mesh):
        if request.module_name != self._name:
            return None
        
        function = self._functions.get(request.function_name, None)
        if function is None:
            logging.warning(f'Task Command: no such function: {request}')
            return {'status': 'error', 'message': f'no such function: {request}' }
        try:
            kwargs = function.match_kwargs(request.params)
        except Exception as e:
            logging.warning(f'Task Command: function parameter mismatch: {request}: {e}')
            return {'status': 'error', 'message': f'function parameter mismatch: {e}' }
            
        logging.debug(f'Dispatch Task RPC: {request} --> {self._mesh_id}')
        try:
            reply = await mesh.aio_call_many(
                f'{request.module_name}.{request.function_name}',
                args=[], kwargs=kwargs,
                expected_replies=1, timeout=5, raise_on_timeout=True
            )
        except Exception as e:
            logging.warning(f'Task Command: RPC error: {request}: {e}')
            return {'status': 'error', 'message': f'RPC error: {e}' }

        if len(reply) < 1:
            logging.warning(f'Task Command: RPC error: {request}: no reply')
            return {'status': 'error', 'message': f'RPC error: no reply' }

        return reply[0]

    
    async def stop(self, mesh:Mesh):
        logging.info(f'stopping task: {self._name}')
        try:
            reply = await mesh.aio_call_many(
                f'{self._name}._sd_stop',
                args=[], kwargs={},
                expected_replies=1, timeout=5, raise_on_timeout=True
            )
        except Exception as e:
            logging.warning(f'Task Stop: RPC error: {self._name}._sd_stop(): {e}')
            return {'status': 'error', 'message': f'RPC error: {e}' }

        if len(reply) < 1:
            logging.warning(f'Task Stop: RPC error: {self._name}._sd_stop(): no reply')
            return {'status': 'error', 'message': f'RPC error: {e}' }

        if reply[0].get('status').lower() != 'ok':
            logging.warning(f'Task Stop: {self._name}._sd_stop(): {reply[0].get("message")}')
            return {'status': 'error', 'message': reply[0].get("message")}

        return reply[0]

    
    async def get_channels(self):
        channels = []
        for var in self._variables.values():
            data_type = var.spec.get('data_type')
            if data_type is not None:
                channels.append({ 'name': var.name, 'type': data_type })
            else:
                channels.append({ 'name': var.name })
                                
        return channels

    
    async def get_data(self, name:str, mesh:Mesh):
        if not name.startswith(self._name + '.'):
            return None

        var_name = name[len(self._name)+1:]
        variable = self._variables.get(var_name, None)
        if variable is None:
            return None

        logging.debug(f'Dispatch Variable Get: {name} --> {self._mesh_id}')
        try:
            value = await variable.aio_get(mesh)
        except Exception as e:
            return { 'status': 'error', 'message': f'Remote Variable Read Error: {name}: {e}'}

        return { 'status': 'ok', 'return_value': value }

    
    async def get_content(self, name:str, mesh:Mesh):
        if name not in self._contents:
            return None

        try:
            reply = await mesh.aio_call_many(
                f'{self._name}._sd_get_content',
                args=[name], kwargs={},
                expected_replies=1, timeout=5, raise_on_timeout=True
            )
        except Exception as e:
            logging.warning(f'Task Content: RPC error: {self._name}._sd_get_content("{name}"): {e}')
            return None

        if len(reply) < 1:
            logging.warning(f'Task Content: RPC error: {self._name}._sd_get_content("{name}"): no reply')
            return None

        if reply[0].get('status').lower() != 'ok':
            logging.warning(f'Task Content: {self._name}._sd_get_content("{name}"): {reply[0].get("message")}')

        content_type = self._contents[name].get('content_type')
        content = reply[0].get('return_value')

        return content_type, content
                
    

class TaskComponent(Component):
    def __init__(self, app, project):
        super().__init__(app, project)

        self._mesh = None
        self._task_table: dict[str, TaskProxy] = {}   # { mesh_id => task }
        self._content_table: dict[str,str] = {}       # { content_name => file_name }

        self._task_catalog: dict[str, dict] = {}      # { task_name => config }

        self._proc_set_table: dict[str, set[subprocess.Popen]] = {}     # { task_name => [ process ] }
        self._life_event_table: dict[str, str] = {}   # { task_name => last_life_event }

        self._mesh_log_handler = MeshLogHandler(name='slowdash')
        logging.getLogger().addHandler(self._mesh_log_handler)


    def public_config(self):
        return { 'task': {
            'catalog': self._task_catalog,
            'process': {
                name: {
                    'life_event:': self._life_event_table.get(name, {}),
                    'pid': [ proc.pid for proc in proc_set ],
                }
                for name, proc_set in self._proc_set_table.items()
            },
            'statistics': {
                'active_tasks': len(self._task_table),
            },
        }}


    @slowlette.on_event('post_startup')
    async def startup(self):
        # this needs to be done in "post_startup", as SlowMQ (if used) must be running.
        if self._mesh is None and self.project.mesh_url is not None:
            self._mesh = Mesh(self.project.mesh_url, name='sd_task', stop_on_error=False)
            await self._subscribe_task_topics()
            await self._mesh.aio_start()
            await self._request_taskspec()

            if self._mesh_log_handler is not None:
                await self._mesh_log_handler.aio_start(self._mesh)
            
        self._load_task_catalog()
        for task in self._task_catalog.values():
            if task.get('auto_start', False):
                await self._start_task(task['name'])

        
    @slowlette.on_event('pre_shutdown')
    async def pre_shutdown(self):
        for i in range(2):
            tasks = [
                task for task in list(self._task_table.values())
                if not task._is_dead and task.name in self._proc_set_table
            ]
            if len(tasks) == 0:
                break
            await asyncio.sleep(0.1)  # the task might have received a signal to stop; wait for it being processed
        else:
            await asyncio.gather(*[task.stop(self._mesh) for task in tasks ])
            for i in range(50):
                tasks = [ task for task in list(self._task_table.values()) if not task._is_dead ]
                if len(tasks) == 0:
                    break
                await asyncio.sleep(0.1)
        
        # Stop publishing/reconnecting while the embedded broker is draining.
        if self._mesh_log_handler is not None:
            logging.getLogger().removeHandler(self._mesh_log_handler)
            await self._mesh_log_handler.aio_stop()
        if self._mesh is not None:
            await self._mesh.aio_stop()


    @slowlette.on_event('shutdown')
    async def shutdown(self):        
        if self._mesh is not None:
            if self._mesh_log_handler is not None:
                logging.getLogger().removeHandler(self._mesh_log_handler)
                await self._mesh_log_handler.aio_stop()
                
            await self._mesh.aio_close()
            self._mesh = None


    def _find_task_file(self, task_node:dict):
        task_name = task_node.get('name')
        if task_name is None or len(task_name) == 0:
            logging.error(f'task name required: {task_node}')
            return None, None

        script_name = task_node.get('script', task_name)
        if script_name is None or len(script_name) == 0 or '.' in script_name:
            logging.error(f'bad task script name (empty or contains "."): {task_node}')
            return None, None

        if task_name.startswith('@toolbox/'):
            task_name = Path(task_name[len('@toolbox/'):]).name
        task_name = re.sub(r'[^a-zA-Z0-9]', '_', task_name)
        if len(task_name) == 0:
            logging.error(f'bad task configuration: valid name is required: {task_node}')
            return None, None

        file_path = task_node.get('file_path')
        if file_path is None:
            if script_name.startswith('@toolbox/'):
                path = Path(script_name[len('@toolbox/'):])
                name = path.name
                parent = str(path.parent) if (path.parent != '.') else ''
                if name.startswith('/') or parent.startswith('/'):
                    logging.error(f'bad task file path: {task_node}')
                    return None, None
                file_path = '@toolbox/' + os.path.join(parent, name, f'slowtask-{path.name}.py')
            else:
                path = Path(script_name)
                file_path = os.path.join(self.project.contents_dir, f'slowtask-{path.name}.py')
            
        if file_path.startswith('@toolbox/'):
            if self.project.toolbox_dir is None:
                logging.error(f'unable to find Toolbox')
                return None, None

            tool_path = file_path[len('@toolbox/'):]
            for subdir in [ '_common', '' ]:
                file_path = os.path.join(self.project.toolbox_dir, 'tasks', subdir, tool_path)
                if os.path.isfile(file_path):
                    break

        if not os.path.isfile(file_path):
            logging.error(f'unable to find task script: {file_path}')
            return None, None
        
        return task_name, file_path

    
    def _load_task_catalog(self):
        self._task_catalog = {}

        task_nodes = self.project.config.get('task', None)
        if task_nodes is None:
            task_nodes = self.project.config.get('tasks', [])  # suger added...
        if not isinstance(task_nodes, list):
            task_nodes = [ task_nodes ]

        # task entries from config
        for node in task_nodes:
            if not isinstance(node, dict):
                logging.error(f'bad task configuration: not a dict: {node}')
                continue
            if self.app.is_cgi and not node.get('enabled_for_cgi', False):
                continue
            if self.app.is_command and not node.get('enabled_for_commandline', True):
                continue

            task_name, file_path = self._find_task_file(node)
            if task_name is None:
                continue
            command = node.get('command', f'slowdash-task {file_path} --name={task_name}')
            
            if self.project.mesh_url is not None:
                command += f' --mesh={self.project.mesh_url}'
            if 'parameters' in node:
                params = shlex.quote(json.dumps(node['parameters']))
                command += f' --parameters={params}'
            host = node.get('host', None)
                        
            self._task_catalog[task_name] = {
                'name': task_name,
                'file_path': shlex.quote(file_path),   # shlex for spaces in file_path
                'command': command,
                'host': host,
                'auto_start': node.get('auto_start', node.get('auto_load', False)),
            }
            
        # task entries from files
        if self.app.is_cgi:
            return
        for file_path in glob.glob(os.path.join(self.project.contents_dir, 'slowtask-*.py')):
            rootname, ext = os.path.splitext(os.path.basename(file_path))
            kind, file_name = rootname.split('-', 1)
            task_name = re.sub(r'[^a-zA-Z0-9]', '_', file_name)
            if task_name not in self._task_catalog:
                command = f'slowdash-task {self.project.contents_dir}/slowtask-{file_name}.py'
                if self.project.mesh_url is not None:
                    command += f' --mesh={self.project.mesh_url}'
                self._task_catalog[task_name] = {
                    'name': task_name,
                    'file_path': shlex.quote(f'{self.project.contents_dir}/slowtask-{file_name}.py'),
                    'command': command,
                    'host': None,
                    'auto_start': False,
                }

        
    async def _start_task(self, task_name:str):
        task_description = self._task_catalog.get(task_name)
        if task_description is None:
            return { 'status': 'error', 'message': f'not such task: {task_name}' }
        command = task_description.get('command')
        if command is None or len(command) == 0:
            return { 'status': 'error', 'message': f'no command found to start task: {task_name}' }
        host = task_description.get('host')

        await self._check_task_heartbeats()
        
        for task in list(self._task_table.values()):
            if task._name == task_name:
                return { 'status': 'error', 'message': f'task already running: {task_name}' }
        
        try:
            logging.info(f'starting task: {command}')
            proc = run_command(command, host=host)
        except Exception as e:
            logging.error(f'error on starting task: {e}: {command}')
            return { 'status': 'error', 'message': f'Popen: {e}' }
        
        if task_name not in self._proc_set_table:
            self._proc_set_table[task_name] = set()
        self._proc_set_table[task_name].add(proc)
            
        return { 'status': 'ok' }

    
    async def _stop_task(self, task_name:str):
        await self._check_task_heartbeats()
        for task in list(self._task_table.values()):
            if task._name != task_name or task._is_dead:
                continue
            result = await task.stop(self._mesh)
            break
        else:
            return { 'status': 'error', 'message': f'not such task: {task_name}' }

        return result

    
    async def _kill_task(self, task_name:str):
        proc_set = self._proc_set_table.get(task_name, set())
        if len(proc_set) == 0:
            return { 'status': 'error', 'message': f'not such task: {task_name}' }

        for proc in proc_set:
            try:
                proc.kill()
                logging.info(f"I've killed a Task process: {task_name} (pid={proc.pid})")
            except Exception as e:
                logging.error(f'unable to kill a Task process: {task_name}: {e}')
            finally:
                try:
                    await asyncio.get_event_loop().run_in_executor(None, proc.wait, 5)
                except subprocess.TimeoutExpired:
                    logging.error(f'timeout on wait() after kill(): {task_name}: {e}')
                except Exception as e:
                    logging.error(f'error on killing a Task process: {task_name}: {e}')

        await self._check_task_proc()
        await self._purge_task(task_name)
        
        return { 'status': 'ok' }

    
    async def _purge_task(self, task_name:str):
        for task in list(self._task_table.values()):
            if task._name != task_name:
                continue
            doc = {
                'mesh_id': task._mesh_id,
                'name': task._name,
                'timestamp': time.time(),
                'had_error': False,
            }
            await self._mesh.aio_publish(f'sd.task.exit.{task._name}.{task._mesh_id}', doc)

        return { 'status': 'ok' }
    
    
    async def _subscribe_task_topics(self):
        async def process_task_spec(headers, data):
            mesh_id = data.get('mesh_id')
            if mesh_id is not None and len(mesh_id) > 0:
                logging.debug(f'Task spec received: {data}')
                task = TaskProxy(data)
                await self._notify_life_event(task, 'registered')
                self._task_table[mesh_id] = task
                
        await self._mesh.aio_subscribe('sd.task.spec.>', process_task_spec)
        
        async def process_task_exit(headers, data):
            mesh_id = data.get('mesh_id')
            if mesh_id is not None and len(mesh_id) > 0:
                if mesh_id in self._task_table:
                    task = self._task_table.pop(mesh_id, None)
                    logging.info(f'Task removed: {task.mesh_id}')
                    if data.get('had_error', False):
                        await self._notify_life_event(task, 'died in error')
                    else:
                        await self._notify_life_event(task, 'completed')
                
        await self._mesh.aio_subscribe('sd.task.exit.>', process_task_exit)
        
        async def process_task_heartbeat(headers, data):
            mesh_id = headers.get('mesh_id')
            if mesh_id is not None and len(mesh_id) > 0:
                if mesh_id not in self._task_table:
                    logging.warning(f'Heartbeat from an unknown task: {mesh_id}')
                    await self._mesh.aio_publish('sd.task.control.introduce', {})
                else:
                    self._task_table[mesh_id]._heartbeat_expire = data.get('expire', 0)
            
        await self._mesh.aio_subscribe('sd.task.heartbeat.>', process_task_heartbeat)
        
        async def process_life_event(headers, data):
            task_name = data.get('name')
            if task_name is not None:
                self._life_event_table[task_name] = data
                
        await self._mesh.aio_subscribe('sd.task.life_event.>', process_life_event)

        
    async def _request_taskspec(self):
        await self._mesh.aio_publish('sd.task.control.introduce', {})

        
    async def _notify_life_event(self, task:TaskProxy, event_name:str):
        body = {
            'mesh_id': task.mesh_id,
            'name': task.name,
            'timestamp': int(time.time()),
            'event': event_name,
        }
        try:
            self._life_event_table[task.name] = body
            await self._mesh.aio_publish(f'sd.task.life_event.{task.name}.{task.mesh_id}', body)
        except Exception:
            pass
            

    async def _check_task_heartbeats(self):
        now = time.time() - 5
        for mesh_id, task in self._task_table.items():
            if task._heartbeat_expire < now:
                if not task._is_dead:
                    task._is_dead = True
                    logging.warning(f'No Heartbeat from Task: {task.name}')
                    await self._check_task_proc()
                    await self._notify_life_event(task, 'heatbeat stopped')
            else:
                if task._is_dead:
                    task._is_dead = False
                    logging.info(f'Heartbeat recovered from Task: {task.name}')
                    await self._notify_life_event(task, 'heatbeat recovered')

            
    async def _check_task_proc(self):
        for task_name, proc_set in self._proc_set_table.items():
            for proc in list(proc_set):
                return_code = proc.poll()
                if return_code is not None:
                    logging.info(f'Task Process found terminated: {task_name} ({proc.pid}): return_code={return_code}')
                    proc_set.discard(proc)

                    
    @slowlette.get('/api/task/catalog')
    async def get_task_catalog(self):
        self._load_task_catalog()  # force reloading
        return self._task_catalog

    
    @slowlette.get('/api/task/status')
    async def get_task_status(self):
        doc = {}
        for task_name in self._task_catalog.keys():
            doc[task_name] = {
                'name': task_name,
                'proc_id': [],
                'heartbeat_expire': 0,
                'last_life_event': self._life_event_table.get(task_name, {}),
                'spec': {}
            }
        
        await self._check_task_proc()
        for task in list(self._task_table.values()):
            doc[task._name] = {
                'name': task._name,
                'proc_id': [ proc.pid for proc in self._proc_set_table.get(task._name, []) ],
                'heartbeat_expire': task._heartbeat_expire,
                'last_life_event': self._life_event_table.get(task._name, {}),
                'spec': copy.deepcopy(task.spec),
            }
                
        return list(doc.values())

    
    @slowlette.post('/api/task/control/{taskname}')
    async def control_task(self, taskname:str, doc:slowlette.DictJSON):
        action = doc.get('action', None)
        logging.info(f'Task Control: {taskname}.{action}()')

        if action == 'start':
            result = await self._start_task(taskname)
        elif action == 'stop':
            result = await self._stop_task(taskname)
        elif action == 'kill':
            result = await self._kill_task(taskname)
        elif action == 'purge':
            result = await self._purge_task(taskname)
        else:
            result = { 'status': 'error', 'message': f'Unknown task control: {action}' }
        
        return result


    @slowlette.post('/api/control')
    async def execute_command(self, doc:slowlette.DictJSON):
        logging.info(f'Task Command: {doc}')
        # unlike GET, only one module can process a POST request

        request = MeshRequest(dict(doc))
        if request.error is not None:
            return {'status': 'error', 'message': request.error }

        if request.topic_name is not None:
            try:
                await self._mesh.aio_publish(request.topic_name, request.params)
                return {'status': 'ok'}
            except Exception as e:
                return {'status': 'error', 'message': str(e) }
            
        await self._check_task_heartbeats()
            
        for task in list(self._task_table.values()):
            if task._is_dead:
                continue
            result = await task.process_command(request, self._mesh)
            if result is not None:
                break
        else:
            return None

        return result


    @slowlette.get('/api/channels')
    async def api_channels(self):
        channels = []

        await self._check_task_heartbeats()
            
        for task in list(self._task_table.values()):
            if not task._is_dead:
                channels.extend(await task.get_channels())

        return channels

    
    @slowlette.get('/api/data/{*}')
    async def api_get_data(self, request:slowlette.Request, length:float=3600, to:float=0):
        # Unlike the "(cached) push" data from the pubsub cache in sd_webmesh,
        # the "pull" data here will not be merged to other data sources.
        
        channels = request.path_str[len('/api/data/'):]   # channel name might contain "/"
        
        now = time.time()
        if (to < 0) or (to > 0 and (now > to+1 or now < to - length)):
            return {}
        
        await self._check_task_heartbeats()
        
        record = {}
        start = (to if to > 0 else int(now) + to) - length
        for ch in channels.split(',') if channels else []:
            for task in list(self._task_table.values()):
                if task._is_dead:
                    continue
                reply = await task.get_data(ch, self._mesh)
                if reply is None:
                    continue
                if reply.get('status') != 'ok':
                    logging.warning(f'Task: {reply.get('message')}')
                    continue
                
                record[ch] = {
                    'start': start, 'length': length,
                    't': now - start,
                    'x': reply.get('return_value')
                }

        return record
    

    @slowlette.get('/api/content/itemlist')
    async def api_get_content_list(self):
        self._content_table = {}

        await self._check_task_heartbeats()
        
        doc = []
        for task in list(self._task_table.values()):
            if task._is_dead:
                continue
            for content_file_name in task.contents:
                if content_file_name.startswith('config/'):   #... for backwards compatibility
                    config_file = content_file_name[len('config/'):]
                else:
                    config_file = content_file_name
                root_name = Path(config_file).stem
                if '-' not in root_name:
                    continue
                kind, name = root_name.split('-', 1)
                if kind not in [ 'slowdash', 'slowplot', 'slowcruise', 'html' ]:
                    continue
                
                doc.append({
                    'type': kind,
                    'name': name,
                    'mtime': int(time.time()),
                    'title': '',
                    'description': '',
                    'content_file': config_file,
                    'content_error': '',
                    'content_error_line': '',
                })
                self._content_table[f'{kind}-{name}'] = content_file_name
                        
        return doc

    
    @slowlette.get('/api/content/item/{filename}')
    async def api_get_content(self, filename:str):
        root_name = Path(filename).stem
        if '-' not in root_name:
            return None
        kind, name = root_name.split('-', 1)
        if kind not in [ 'slowdash', 'slowplot', 'slowcruise', 'html' ]:
            return None
        content_name = f'{kind}-{name}'

        content_filename = self._content_table.get(content_name)
        if content_filename is None:
            await self.api_get_content_list()
            content_filename = self._content_table.get(content_name)
            if content_filename is None:
                return None
        
        await self._check_task_heartbeats()
        
        for task in list(self._task_table.values()):
            if task._is_dead:
                continue
            result = await task.get_content(content_filename, self._mesh)
            if result is not None:
                break
        else:
            return None

        content_type, content = result
        
        return slowlette.Response(200, content_type=content_type, content=content)


    @slowlette.get('/api/content/file/{filename}')
    async def api_get_content_file(self, filename:str):
        return await self.api_get_content(filename)



######

import sys, os, signal, subprocess, ctypes

# Linux: prctl(PR_SET_PDEATHSIG, ...)
PR_SET_PDEATHSIG = 1

if sys.platform.startswith('linux'):
    _libc = ctypes.CDLL(None, use_errno=True)
    _libc.prctl.argtypes = [
        ctypes.c_int,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_ulong,
    ]
    _libc.prctl.restype = ctypes.c_int


def run_command(command:str, host:str=None, cwd=None, **kwargs):
    '''
    launches the command on either local (if host is None) or remote.
    The commnd must be shell-safe (shlex.quote()ed).
    For remote execution, "ssh" is used. 
    On Linux/WSL:
        The ssh process is SIGKILLed by the kernel if this Python process dies.
    On macOS:
        There is no PR_SET_PDEATHSIG equivalent here, but SIGHUP behavior is restored
        so terminal/session hangup can still terminate the ssh process.
    Returns:
        subprocess.Popen object
    '''

    if cwd is None:
        cwd = os.getcwd()
                
    if host is None:
        return subprocess.Popen(
            f'exec {command}', shell=True, cwd=cwd,
            stdin=subprocess.DEVNULL, process_group=0,    # not to propagate the ctrl-c signal
            **kwargs
        )
    
    if sys.platform == 'win32':
        raise Exception('Remote task is not supported for native Windows platform. Use WSL instead')
    if not sys.platform.startswith('linux'):  # e.g., macOS
        logging.warning('on non-Linux platforms, remote shell (ssh) is not killed on SlowDash crash; closing the terminal might terminate it by SIGHUP.')

    parent_pid = os.getpid()
    def preexec():
        if sys.platform != 'win32':  # e.g., Linux, macOS, WSL
            # In case SIGHUP was inherited as SIG_IGN (e.g. via nohup),
            # restore the normal behavior before exec().
            signal.signal(signal.SIGHUP, signal.SIG_DFL)

        if sys.platform.startswith('linux'):
            # Kill this process if the parent dies.
            ret = _libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)   # this is Linux-only
            if ret != 0:
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err))

            # Close the race: fork() -> [parent dies here] -> prctl(PR_SET_PDEATHSIG, ...)
            # In that case PDEATHSIG would otherwise never be delivered.
            if os.getppid() != parent_pid:
                os.kill(os.getpid(), signal.SIGKILL)

    remote_command = [
        'ssh', host,
        '-o', 'BatchMode=yes',   # do not block on password prompt
        f'cd {shlex.quote(cwd)} && exec env PYTHONUNBUFFERED=1 {command}'
    ]

    if sys.platform.startswith('linux'):
        return subprocess.Popen(
            remote_command,
            stdin=subprocess.DEVNULL, process_group=0,    # not to propagate the ctrl-c signal
            preexec_fn=preexec,
            **kwargs
        )
    else:  # e.g., macOS: rely on ssh stop on ctrl-c (no graceful shutdown)
        return subprocess.Popen(
            remote_command,
            stdin=subprocess.DEVNULL, 
            preexec_fn=preexec,
            **kwargs
        )
