#!/usr/bin/env python3
"""Serve Puzir and relay small multiplayer state packets for Radmin VPN games."""

import argparse
import base64
import hashlib
import json
import math
import socket
import struct
import threading
import uuid
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Timer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
WEBSOCKET_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
MAX_PLAYERS = 8
MAX_FRAME_SIZE = 65536
CLIENTS = {}
CLIENTS_LOCK = threading.Lock()
BLOCKED_TOP_LEVEL = {'.git', '.arena', 'pp', 'node_modules', 'tools', 'примеры анимации', 'uploads', 'character', 'drowned-city'}
BLOCKED_FILES = {
    'README.md', 'README.txt', 'package.json', 'package-lock.json',
    'Puzir-Game.zip', 'start.py', 'Start-Windows.bat',
}



class WebSocketProtocolError(Exception):
    pass


class PlayerConnection:
    def __init__(self, handler):
        self.id = uuid.uuid4().hex[:10]
        self.handler = handler
        self.send_lock = threading.Lock()
        self.state = None


def read_exact(stream, count):
    data = bytearray()
    while len(data) < count:
        part = stream.read(count - len(data))
        if not part:
            return None
        data.extend(part)
    return bytes(data)


def read_client_frame(handler):
    header = read_exact(handler.rfile, 2)
    if header is None:
        return None
    first, second = header
    final = first & 0x80
    if first & 0x70 or not final:
        raise WebSocketProtocolError('Fragmented or reserved frames are not supported')
    opcode = first & 0x0F
    masked = second & 0x80
    length = second & 0x7F
    if not masked:
        raise WebSocketProtocolError('Client frames must be masked')
    if length == 126:
        extended = read_exact(handler.rfile, 2)
        if extended is None:
            return None
        length = struct.unpack('!H', extended)[0]
    elif length == 127:
        extended = read_exact(handler.rfile, 8)
        if extended is None:
            return None
        length = struct.unpack('!Q', extended)[0]
    if length > MAX_FRAME_SIZE:
        raise OverflowError('WebSocket message is too large')
    mask = read_exact(handler.rfile, 4)
    payload = read_exact(handler.rfile, length)
    if mask is None or payload is None:
        return None
    return opcode, bytes(value ^ mask[index % 4] for index, value in enumerate(payload))


def send_frame(handler, opcode, payload=b'', lock=None):
    payload = bytes(payload)
    length = len(payload)
    first = bytes((0x80 | opcode,))
    if length < 126:
        header = first + bytes((length,))
    elif length <= 65535:
        header = first + bytes((126,)) + struct.pack('!H', length)
    else:
        header = first + bytes((127,)) + struct.pack('!Q', length)
    if lock:
        with lock:
            handler.connection.sendall(header + payload)
    else:
        handler.connection.sendall(header + payload)


def send_json(client, message):
    payload = json.dumps(message, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    send_frame(client.handler, 0x1, payload, client.send_lock)


def broadcast(message, exclude=None):
    with CLIENTS_LOCK:
        clients = [client for key, client in CLIENTS.items() if key != exclude]
    for client in clients:
        try:
            send_json(client, message)
        except OSError:
            pass


def finite_number(value, limit):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    if abs(value) > limit:
        return None
    return float(value)


def finite_vector(value, size, limit):
    if not isinstance(value, list) or len(value) != size:
        return None
    result = [finite_number(component, limit) for component in value]
    return result if all(component is not None for component in result) else None


def clean_state(raw):
    if not isinstance(raw, dict):
        return None
    pos = finite_vector(raw.get('pos'), 3, 10000)
    frame = finite_vector(raw.get('frame'), 4, 2)
    wish = finite_vector(raw.get('wish'), 3, 2)
    velocity = finite_vector(raw.get('velocity'), 3, 100)
    yaw = finite_number(raw.get('yaw'), 100000)
    kick = finite_number(raw.get('kick', 0), 100)
    if pos is None or frame is None or wish is None or velocity is None or yaw is None or kick is None:
        return None
    norm = math.sqrt(sum(component * component for component in frame))
    if norm < 1e-6:
        return None
    frame = [component / norm for component in frame]
    return {
        'active': raw.get('active') is True,
        'pos': pos,
        'frame': frame,
        'wish': wish,
        'yaw': yaw,
        'velocity': velocity,
        'ground': raw.get('ground') is True,
        'onWall': raw.get('onWall') is True,
        'kick': min(1.0, max(0.0, kick)),
        'sprinting': raw.get('sprinting') is True,
    }


class GameHandler(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def translate_path(self, path):
        translated = Path(super().translate_path(path)).resolve()
        try:
            relative = translated.relative_to(ROOT)
        except ValueError:
            return str(ROOT / '__not_found__')
        if relative.parts and (relative.parts[0] in BLOCKED_TOP_LEVEL or relative.name in BLOCKED_FILES):
            return str(ROOT / '__not_found__')
        if any(part.startswith('.') for part in relative.parts):
            return str(ROOT / '__not_found__')
        return str(translated)

    def do_GET(self):
        if urlsplit(self.path).path == '/multiplayer':
            self.handle_websocket()
            return
        super().do_GET()

    def handle_websocket(self):
        if self.headers.get('Upgrade', '').lower() != 'websocket' \
                or 'upgrade' not in self.headers.get('Connection', '').lower() \
                or self.headers.get('Sec-WebSocket-Version') != '13':
            self.send_error(400, 'WebSocket upgrade required')
            return
        key = self.headers.get('Sec-WebSocket-Key')
        if not key:
            self.send_error(400, 'Missing WebSocket key')
            return
        with CLIENTS_LOCK:
            full = len(CLIENTS) >= MAX_PLAYERS
        if full:
            self.send_error(503, 'Room is full')
            return

        accept = base64.b64encode(hashlib.sha1((key + WEBSOCKET_GUID).encode('ascii')).digest()).decode('ascii')
        self.send_response(101, 'Switching Protocols')
        self.send_header('Upgrade', 'websocket')
        self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', accept)
        self.end_headers()
        self.wfile.flush()
        self.close_connection = True

        client = PlayerConnection(self)
        registered = False
        try:
            with CLIENTS_LOCK:
                if len(CLIENTS) >= MAX_PLAYERS:
                    existing = []
                else:
                    existing = [peer for peer in CLIENTS.values()]
                    CLIENTS[client.id] = client
                    registered = True
            if not registered:
                send_frame(self, 0x1, json.dumps({'type': 'error', 'message': 'Комната заполнена'}).encode('utf-8'))
                send_frame(self, 0x8, struct.pack('!H', 1000))
                return

            players = [{'id': peer.id, 'state': peer.state} for peer in existing if peer.state is not None]
            send_json(client, {'type': 'welcome', 'id': client.id, 'players': players, 'maxPlayers': MAX_PLAYERS})
            broadcast({'type': 'join', 'id': client.id}, exclude=client.id)
            self.connection.settimeout(90)

            while True:
                frame = read_client_frame(self)
                if frame is None:
                    break
                opcode, payload = frame
                if opcode == 0x8:
                    try:
                        send_frame(self, 0x8, payload[:125], client.send_lock)
                    except OSError:
                        pass
                    break
                if opcode == 0x9:
                    send_frame(self, 0xA, payload[:125], client.send_lock)
                    continue
                if opcode == 0xA:
                    continue
                if opcode != 0x1:
                    send_frame(self, 0x8, struct.pack('!H', 1003), client.send_lock)
                    break
                try:
                    message = json.loads(payload.decode('utf-8'))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if not isinstance(message, dict) or message.get('type') != 'state':
                    continue
                state = clean_state(message.get('state'))
                if state is None:
                    continue
                with CLIENTS_LOCK:
                    if CLIENTS.get(client.id) is client:
                        client.state = state
                broadcast({'type': 'state', 'id': client.id, 'state': state}, exclude=client.id)
        except OverflowError:
            try:
                send_frame(self, 0x8, struct.pack('!H', 1009), client.send_lock)
            except OSError:
                pass
        except (OSError, socket.timeout, WebSocketProtocolError):
            pass
        finally:
            if registered:
                with CLIENTS_LOCK:
                    if CLIENTS.get(client.id) is client:
                        CLIENTS.pop(client.id, None)
                broadcast({'type': 'leave', 'id': client.id}, exclude=client.id)
            self.close_connection = True


def main():
    parser = argparse.ArgumentParser(description='Puzir HTTP + Radmin VPN multiplayer relay')
    parser.add_argument('--host', default='0.0.0.0', help='bind address (default: 0.0.0.0)')
    parser.add_argument('--port', type=int, default=8000, help='HTTP/WebSocket port (default: 8000)')
    parser.add_argument('--open-url', help='optional URL to open in the browser; defaults to the local host URL')
    parser.add_argument('--no-browser', action='store_true', help='do not open a browser automatically')
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), GameHandler)
    server.daemon_threads = True
    url = args.open_url or f'http://127.0.0.1:{server.server_port}/'
    print(f'Puzir browser URL: {url}', flush=True)
    print(f'Listening on {args.host}:{server.server_port} (HTTP + WebSocket).', flush=True)
    print(f'Radmin VPN: join the same VPN network, then have others open this host’s Radmin IPv4 at port {server.server_port}.', flush=True)
    print('Allow Python through the firewall on the Radmin VPN network if Windows asks.', flush=True)
    print('Keep this window open while playing. Ctrl+C stops the server.', flush=True)
    if not args.no_browser:
        Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopping Puzir server…', flush=True)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
