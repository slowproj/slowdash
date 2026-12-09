# Created by Sanshiro Enomoto on 8 December 2026 #

import sys, os, subprocess, signal, ctypes, logging

from slowpy.mesh import Tasklet
tasklet = Tasklet()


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


    
@tasklet.once()    
async def main():
    if not sys.platform.startswith('linux'):
        logging.warning('on non-Linux platforms, the command process will not be killed on SlowDash crash; additional cleanup might be necessary')

    params = tasklet.parameters
    command = params.get('command')
    if command is None:
        logging.error('command required')
        return

    shell = params.get('shell', False)
    cwd = params.get('cwd', os.getcwd())

    if shell:
        command = f'exec {command}'
    
    parent_pid = os.getpid()
    def preexec():
        # Kill this process if the parent dies.
        ret = _libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)   # this is Linux-only
        if ret != 0:
            err = ctypes.get_errno()
            raise OSError(err, os.strerror(err))

        # Close the race: fork() -> [parent dies here] -> prctl(PR_SET_PDEATHSIG, ...)
        # In that case PDEATHSIG would otherwise never be delivered.
        if os.getppid() != parent_pid:
            os.kill(os.getpid(), signal.SIGKILL)

    try:
        if sys.platform.startswith('linux'):
            proc = subprocess.Popen(
                command,
                shell=shell, cwd=cwd,
                stdin=subprocess.DEVNULL, process_group=0,    # not to propagate the ctrl-c signal
                preexec_fn=preexec,
            )
            
        else:  # e.g., macOS: rely on ssh stop on ctrl-c (no graceful shutdown)
            proc = subprocess.Popen(
                command,
                shell=shell, cwd=cwd,
                stdin=subprocess.DEVNULL,
            )
    except Exception as e:
        logging.error(f'Error on running command: "{commnd}": {e}')
        return
