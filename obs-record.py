"""Start, stop or query OBS Studio recording through obs-websocket v5. Standard library only.

Reads the port and password from OBS's own obs-websocket config unless --port/--password are given.
"stop" prints the recorded file's path.

Usage:
  python obs-record.py start|stop|status [--host 127.0.0.1] [--port N] [--password TEXT] [--config FILE]

Turn the server on first in OBS: Tools > WebSocket Server Settings > Enable WebSocket server.
"""
import argparse
import base64
import hashlib
import json
import os
import socket
import struct
import sys
from pathlib import Path


def default_config():
    if os.name == 'nt':
        root = Path(os.environ.get('APPDATA', '')) / 'obs-studio'
    elif sys.platform == 'darwin':
        root = Path.home() / 'Library/Application Support/obs-studio'
    else:
        root = Path.home() / '.config/obs-studio'
    return root / 'plugin_config/obs-websocket/config.json'


class WebSocket:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f'GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n').encode())
        head = b''
        while b'\r\n\r\n' not in head:
            byte = self.s.recv(1)
            if not byte:
                sys.exit('error: OBS closed the connection during the handshake')
            head += byte
        if b' 101 ' not in head.split(b'\r\n')[0]:
            sys.exit('error: OBS refused the WebSocket upgrade: ' + head.decode(errors='replace'))

    def exact(self, n):
        data = b''
        while len(data) < n:
            chunk = self.s.recv(n - len(data))
            if not chunk:
                sys.exit('error: OBS closed the connection')
            data += chunk
        return data

    def send(self, obj):
        payload, mask = json.dumps(obj).encode(), os.urandom(4)
        n = len(payload)
        size = bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack('>H', n) if n < 65536 else \
            bytes([0x80 | 127]) + struct.pack('>Q', n)
        self.s.sendall(b'\x81' + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def recv(self):
        b0, b1 = self.exact(2)
        n = b1 & 0x7f
        if n == 126:
            n = struct.unpack('>H', self.exact(2))[0]
        elif n == 127:
            n = struct.unpack('>Q', self.exact(8))[0]
        data = self.exact(n)
        if b0 & 0x0f == 8:
            sys.exit('error: OBS closed the connection: ' + data[2:].decode(errors='replace'))
        return json.loads(data)


def connect(host, port, password):
    ws = WebSocket(host, port)
    hello = ws.recv()['d']
    identify = {'rpcVersion': 1}
    if 'authentication' in hello:
        if password is None:
            sys.exit('error: OBS asks for a password; give --password or check the config')
        auth = hello['authentication']
        secret = base64.b64encode(hashlib.sha256((password + auth['salt']).encode()).digest())
        identify['authentication'] = base64.b64encode(hashlib.sha256(secret + auth['challenge'].encode()).digest()).decode()
    ws.send({'op': 1, 'd': identify})
    if ws.recv()['op'] != 2:
        sys.exit('error: OBS did not accept the identification (wrong password?)')
    return ws


def request(ws, kind):
    ws.send({'op': 6, 'd': {'requestType': kind, 'requestId': kind}})
    while True:
        message = ws.recv()
        if message['op'] == 7 and message['d']['requestId'] == kind:
            status = message['d']['requestStatus']
            if not status['result']:
                sys.exit(f'error: {kind} failed: {status.get("comment", status["code"])}')
            return message['d'].get('responseData', {})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('action', choices=('start', 'stop', 'status'))
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int)
    parser.add_argument('--password')
    parser.add_argument('--config', type=Path, default=default_config())
    args = parser.parse_args()
    port, password = args.port, args.password
    if port is None or password is None:
        try:
            config = json.loads(args.config.read_text())
        except (OSError, ValueError) as error:
            sys.exit(f'error: no usable OBS config at {args.config} ({error}); give --port and --password')
        if not config.get('server_enabled'):
            sys.exit('error: the OBS WebSocket server is off (Tools > WebSocket Server Settings)')
        port = port or config.get('server_port', 4455)
        password = password if password is not None else (config.get('server_password') if config.get('auth_required', True) else None)
    try:
        ws = connect(args.host, port, password)
    except OSError as error:
        sys.exit(f'error: cannot reach OBS at {args.host}:{port} ({error})')
    if args.action == 'start':
        request(ws, 'StartRecord')
        print('recording')
    elif args.action == 'stop':
        print(request(ws, 'StopRecord')['outputPath'])
    else:
        print(json.dumps(request(ws, 'GetRecordStatus')))


if __name__ == '__main__':
    main()
