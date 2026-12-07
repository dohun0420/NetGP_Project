import os
import queue
import socket
import sys
import threading
import time
from pico2d import *

sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))
from common import protocol
from common.constants import PORT
from common.net_utils import PacketBuffer, send_packet

DISCONNECTED = 'DISCONNECTED'       # 연결이 끊겼을 때 inbox 에 들어가는 메시지 이름

# 패킷 종류 번호 -> 이름 (ex. 101 -> "StoC_JOIN_OK")
PACKET_NAMES = {number: name for name, number in protocol.packet_types.items()}

# 패킷 종류 -> 본문을 값으로 바꾸는 함수 전체 등록
DECODERS = {
    protocol.packet_types["StoC_JOIN_OK"]: protocol.unpack_join_ok,
    protocol.packet_types["StoC_LOBBY_STATE"]: protocol.unpack_lobby_state,
    protocol.packet_types["StoC_GAME_START"]: protocol.unpack_game_start,
    protocol.packet_types["StoC_STATE"]: protocol.unpack_state,
    protocol.packet_types["StoC_GOLD_MINED"]: protocol.unpack_gold_mined,
    protocol.packet_types["StoC_GOLD_RESPAWN"]: protocol.unpack_gold_respawn,
    protocol.packet_types["StoC_SHOP_RESULT"]: protocol.unpack_shop_result,
    protocol.packet_types["StoC_GAME_END"]: protocol.unpack_game_end,
    protocol.packet_types["StoC_ERROR"]: protocol.unpack_error,
}


def title():
    if len(sys.argv) < 2:
        ip = '127.0.0.1'
    else:
        ip = sys.argv[1]
    return ip


class NetworkClient:
    def __init__(self):
        self.sock = None            # TCP 소켓
        self.inbox = queue.Queue()  # 수신 스레드 -> 메인 스레드. 항목 : (이름, 값)
        self.running = False
        self.last_error = ''
        self._thread = None
        self.keys = set()           # 눌린 키 상태를 저장하는 집합
        self.last_input_time = 0.0  # 마지막으로 send_input()을 호출한 시간
        self.last_sent_flags = None

    def connect(self, ip, port=PORT):
        # 서버에 접속하고 수신 스레드를 시작한다. 성공 True / 실패 False (사유는 last_error).
        try:
            sock = socket.create_connection((ip, port), timeout=3.0)
        except OSError as e:
            self.last_error = f'서버에 접속할 수 없습니다. ({e})'
            return False
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # 작은 패킷이 지연되지 않게
        sock.settimeout(0.5)            # recv 가 0.5초마다 깨어나 종료 요청(running)을 확인한다
        self.sock = sock
        self.running = True
        self._thread = threading.Thread(target=self.recv_loop, daemon=True)
        self._thread.start()
        return True

    def recv_loop(self):
        buffer = PacketBuffer()
        sock = self.sock                # [12/7] close() 가 self.sock 을 None 으로 바꿔도 이 스레드는 자기 소켓을 쓴다
        try:
            while self.running:
                try:
                    data = sock.recv(4096)
                except socket.timeout:
                    continue
                if not data:
                    break               # 서버가 연결을 닫았다
                for packet in buffer.feed(data):
                    self._dispatch(packet)
        except (OSError, ValueError):
            pass                        # 연결 끊김 또는 잘못된 패킷
        finally:
            was_running = self.running
            self.running = False
            self._shutdown_socket()
            if was_running:             # 내가 close() 한 경우가 아니라 서버/네트워크 때문에 끊긴 경우만 알린다
                self.inbox.put((DISCONNECTED, '서버와의 연결이 끊어졌습니다.'))

    def _dispatch(self, packet):
        ptype, length = protocol.unpack_header(packet[:3])
        payload = packet[3:3 + length]
        name = PACKET_NAMES.get(ptype)
        if name is None:
            return                      # 알 수 없는 종류는 무시
        decoder = DECODERS.get(ptype)
        value = decoder(payload) if decoder else payload
        self.inbox.put((name, value))

    def poll(self):
        messages = []
        while True:
            try:
                messages.append(self.inbox.get_nowait())
            except queue.Empty:
                return messages

    def send(self, packet):
        sock = self.sock
        if not self.running or sock is None:
            return False
        try:
            send_packet(sock, packet)
            return True
        except OSError:
            # [12/7] 여기서 self.sock 을 None 으로 만들면 다음 프레임의 send() 가 None.sendall 로 죽을 수 있었다.
            #        소켓만 끊어 두면 수신 스레드가 깨어나 정리하고 DISCONNECTED 를 알린다.
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return False

    def keys_to_flags(self, keys, key_flags=0):
        if 'p' in keys:
            return protocol.KEY_P   # 상점 진입 시 KEY_P(32) 전송
        flags = key_flags
        if 'w' in keys:
            flags |= protocol.KEY_W
        if 'a' in keys:
            flags |= protocol.KEY_A
        if 's' in keys:
            flags |= protocol.KEY_S
        if 'd' in keys:
            flags |= protocol.KEY_D
        if 'space' in keys:
            flags |= protocol.KEY_SPACE
        return flags

    def send_input(self, key_flags):
        return self.send(protocol.pack_input(key_flags))

    def play_state(self, events):
        space_tapped = False                # [12/7] 이번 프레임에 Space 를 누른 적이 있는지
        for event in events:
            if event.type == SDL_KEYDOWN:
                if event.key == SDLK_w:
                    self.keys.add('w')
                elif event.key == SDLK_a:
                    self.keys.add('a')
                elif event.key == SDLK_s:
                    self.keys.add('s')
                elif event.key == SDLK_d:
                    self.keys.add('d')
                elif event.key == SDLK_p:
                    self.keys.add('p')
                elif event.key == SDLK_SPACE:
                    self.keys.add('space')
                    space_tapped = True
            elif event.type == SDL_KEYUP:
                if event.key == SDLK_w:
                    self.keys.discard('w')
                elif event.key == SDLK_a:
                    self.keys.discard('a')
                elif event.key == SDLK_s:
                    self.keys.discard('s')
                elif event.key == SDLK_d:
                    self.keys.discard('d')
                elif event.key == SDLK_SPACE:
                    self.keys.discard('space')

        key_flags = self.keys_to_flags(self.keys)
        now = time.time()
        # [12/7] 같은 프레임 안에 Space 를 눌렀다 뗐으면 Space 가 포함된 입력을 먼저 한 번 보낸다.
        #        (서버는 한 틱 안에 들어온 Space 를 기억하므로 바로 뒤에 0 이 와도 채굴이 시작된다)
        if space_tapped and not key_flags & protocol.KEY_SPACE:
            self.send_input(key_flags | protocol.KEY_SPACE)
            self.last_sent_flags = None
        # 키 상태가 바뀌었을 때 또는 0.5초마다 재전송 (계획서 4.2절 규칙)
        if key_flags != self.last_sent_flags or (now - self.last_input_time) >= 0.5:
            self.send_input(key_flags)
            self.last_sent_flags = key_flags
            self.last_input_time = now

    def release_move_keys(self):
        # [12/7] 상점 진입 시 눌려 있던 이동 키(W/A/S/D)를 뗀 것으로 처리하고 바로 서버에 보낸다.
        #        (기존에는 가짜 SDL_KEYUP 이벤트를 만들어 play_state() 에 넘겼는데, sdl2.SDL_Event 의 .key 는
        #         숫자가 아니라 구조체라서 event.key == SDLK_w 비교가 항상 거짓이었고 키가 풀리지 않았다)
        self.keys -= {'w', 'a', 's', 'd'}
        key_flags = self.keys_to_flags(self.keys)
        self.send_input(key_flags)
        self.last_sent_flags = key_flags
        self.last_input_time = time.time()

    def exit_shop(self):
        self.keys.discard('p')
        self.last_sent_flags = None  # 상점 종료 직후 현재 키 상태를 즉시 다시 전송하도록 초기화

    def send_shop_buy(self, item_id):
        return self.send(protocol.pack_shop_buy(item_id))

    def close(self):
        self.running = False
        self._shutdown_socket()

    def _shutdown_socket(self):
        # [12/7] 메인 스레드(close)와 수신 스레드(finally)가 동시에 불러도 안전하도록 먼저 꺼내고 None 으로 바꾼다
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass