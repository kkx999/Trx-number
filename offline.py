import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
_handles = []

def deny_network(event, args):
    if event in {'socket.connect', 'socket.bind', 'socket.sendto', 'socket.sendmsg',
                 'socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr',
                 'socket.getnameinfo', 'socket.gethostname', 'socket.getservbyname'}:
        raise PermissionError('Trx-number 已禁用网络访问')

sys.addaudithook(deny_network)
if sys.platform == 'win32':
    for base in (Path(sys.prefix)/'Lib'/'site-packages', ROOT/'packages'):
        for part in ('cuda_runtime', 'cuda_nvrtc'):
            directory = base/'nvidia'/part/'bin'
            if directory.is_dir():
                _handles.append(os.add_dll_directory(str(directory)))
                os.environ['PATH'] = str(directory) + os.pathsep + os.environ['PATH']
                if part == 'cuda_runtime':
                    os.environ['CUDA_PATH'] = str(directory.parent)
