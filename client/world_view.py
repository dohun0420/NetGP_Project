"""클라이언트가 화면에 표시할 서버의 게임 데이터"""
import os
import sys
import time
import sdl2

sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))
from common import protocol
from common.constants import PLAYER_SPEED

SHOP_RESULT_MESSAGES = {
    0: "구매 완료!",
    1: "금괴가 부족합니다.",
    2: "이미 보유 중이거나 더 높은 등급의 장비가 있습니다.",
    3: "잘못된 아이템 번호입니다.",
}

ERROR_MESSAGES = {
    1: "방이 가득 차서 접속할 수 없습니다.",
    2: "게임이 이미 진행 중입니다.",
    3: "다른 플레이어의 접속이 끊겨 게임이 강제 종료되었습니다.",
}


class ClientWorld:
    def __init__(self):
        self.time_limit = 0
        self.costs = ()
        self.players = {}                # player_id -> 위치, 방향, 상태
        self.gold_count = 0
        self.golds = {}                  # spot_id -> 위치
        self.remain_x10 = 0              # STATE 패킷과 같은 0.1초 단위
        self.team_gold = 0
        self.item_level = 0
        self.running = False
        self.selection = 1               # 상점에서 선택된 아이템 번호 (1 장갑 ~ 4 드릴, 상점 진입시 기본 1)
        self.store_mode = False
        self.shop_message = ""           # [11/27] 최근 상점 구매 결과 안내 메시지
        self.result = None               # [11/30] 게임 종료 후 결과
        self.error_message = None        # [12/1] 강제 종료/접속 거부 에러 메시지
        self.waiting_count = 1           # [12/2] 로비 대기 인원 (접속 직후 본인 포함 1명부터 표시)
        self._recent_mined = set()       # [12/1] 방금 GOLD_MINED 로 채굴 성공한 player_id
        self.mining_results = {}         # [12/1] player_id -> {'kind': 'happy'|'sad', 'until': float}

    def init_from_start(self, time_limit, costs, players, gold_count, golds):
        self.time_limit = time_limit
        self.costs = tuple(costs)
        self.players = {
            player_id: {'x': float(x), 'y': float(y), 'dir': 0, 'state': 0, 'dx': 0.0, 'dy': 0.0}
            for player_id, x, y in players
        }
        self.gold_count = gold_count
        self.golds = {
            spot_id: {'x': x, 'y': y}
            for spot_id, x, y in golds
        }
        self.remain_x10 = time_limit * 10
        self.team_gold = 0
        self.item_level = 0
        self.shop_message = ""
        self.result = None
        self.error_message = None
        self._recent_mined.clear()
        self.mining_results.clear()
        self.running = True

    def calc_dir(self, player_id, new_x, new_y):
        # STATE 패킷에 dir 이 없을 때 좌표 변화량으로 방향 계산 (dir : 0 아래 / 1 왼쪽 / 2 오른쪽 / 3 위)
        player = self.players[player_id]
        dx = new_x - player['x']
        dy = new_y - player['y']
        if dx == 0 and dy == 0:
            return
        if abs(dx) >= abs(dy):
            player['dir'] = 2 if dx > 0 else 1
        else:
            player['dir'] = 3 if dy > 0 else 0

    def interpolate(self, dt):
        speed = PLAYER_SPEED  # 초당 픽셀 이동량
        for player in self.players.values():
            if player['state'] == 1:  # 이동 중인 플레이어만 보간
                if abs(player['dx']) < 0.01 and abs(player['dy']) < 0.01:
                    player['dx'] = 0.0
                    player['dy'] = 0.0
                    continue
                dx = speed * dt
                if abs(player['dx']) < dx:
                    dx = abs(player['dx'])

                if player['dx'] > 0:
                    player['x'] += dx
                    player['dx'] -= dx
                else:
                    player['x'] -= dx
                    player['dx'] += dx

                dy = speed * dt
                if abs(player['dy']) < dy:
                    dy = abs(player['dy'])
                if player['dy'] > 0:
                    player['y'] += dy
                    player['dy'] -= dy
                else:
                    player['y'] -= dy
                    player['dy'] += dy

    def apply_world_message(self, name, payload):
        if name == 'StoC_LOBBY_STATE':
            val = protocol.unpack_lobby_state(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.waiting_count = val[0] if isinstance(val, tuple) else val
        elif name == 'StoC_GAME_START':
            data = protocol.unpack_game_start(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.init_from_start(*data)
        elif name == 'StoC_GOLD_MINED':
            data = protocol.unpack_gold_mined(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.apply_gold_mined(*data)
        elif name == 'StoC_GOLD_RESPAWN':
            data = protocol.unpack_gold_respawn(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.apply_gold_respawn(data)
        elif name == 'StoC_SHOP_RESULT':
            data = protocol.unpack_shop_result(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.apply_shop_result(*data)
        elif name == 'StoC_STATE':
            data = protocol.unpack_state(payload) if isinstance(payload, (bytes, bytearray)) else payload
            remain_x10, team_gold, item_level, players = data
            now = time.monotonic()
            for p_info in players:
                if len(p_info) == 5:
                    player_id, x, y, direction, state = p_info
                    player = self.players[player_id]
                    player['dir'] = direction
                else:
                    player_id, x, y, state = p_info
                    player = self.players[player_id]
                    self.calc_dir(player_id, x, y)

                # [12/1] 채굴(state == 2) 종료 직후 성공(Happy) / 실패(Sad) 애니메이션 0.5초 트리거
                prev_state = player['state']
                if prev_state == 2 and state != 2:
                    kind = 'happy' if player_id in self._recent_mined else 'sad'
                    self.mining_results[player_id] = {'kind': kind, 'until': now + 0.5}
                    self._recent_mined.discard(player_id)

                player['dx'] = float(x) - float(player['x'])
                player['dy'] = float(y) - float(player['y'])
                player['state'] = state
            self.remain_x10 = remain_x10
            self.team_gold = team_gold
            self.item_level = item_level
        elif name == 'StoC_GAME_END':
            data = protocol.unpack_game_end(payload) if isinstance(payload, (bytes, bytearray)) else payload
            team_gold = int.from_bytes(data) if isinstance(payload, (bytes, bytearray)) else payload
            self.result = team_gold[0] if isinstance(team_gold, tuple) else team_gold
            print(self.result)
            self.running = False
        elif name == 'StoC_ERROR':
            reason = protocol.unpack_error(payload) if isinstance(payload, (bytes, bytearray)) else payload
            self.error_message = ERROR_MESSAGES.get(reason, f"오류가 발생했습니다. (코드: {reason})")
            self.running = False
        elif name == 'DISCONNECTED':
            if self.result is None and self.error_message is None:
                self.error_message = "다른 플레이어의 접속이 끊겨 게임이 강제 종료되었습니다."
            self.running = False

    def update(self, dt):
        self.interpolate(dt)
        now = time.monotonic()
        expired = [pid for pid, info in self.mining_results.items() if now >= info['until']]
        for pid in expired:
            del self.mining_results[pid]

    def apply_gold_mined(self, spot_id, player_id, team_gold):
        # [11/24] GOLD_MINED 반영 : 해당 금괴를 지우면 GoldView 가 다음 프레임부터 그리지 않는다.
        self.golds.pop(spot_id, None)
        self.gold_count = len(self.golds)
        self.team_gold = team_gold
        self._recent_mined.add(player_id)

    def apply_gold_respawn(self, golds):
        self.golds = {spot_id: {'x': x, 'y': y} for spot_id, x, y in golds}
        self.gold_count = len(self.golds)

    def apply_shop_result(self, result, item_id, item_level, team_gold):
        # [11/27] 구매 결과 반영 : 성공 시 팀 아이템 등급과 팀 금괴 갱신, 실패 시 안내 메시지 기록
        self.shop_message = SHOP_RESULT_MESSAGES.get(result, f"알 수 없는 응답 ({result})")
        if result == 0:
            self.item_level = item_level
            self.team_gold = team_gold

    def handle_store_key(self, event):
        if event.key == sdl2.SDLK_w:        # 1,2 면 1, 3,4 면 3
            self.selection = 1 if self.selection in (1, 2) else 3
        elif event.key == sdl2.SDLK_s:      # 1,2 면 2, 3,4 면 4
            self.selection = 2 if self.selection in (1, 2) else 4
        elif event.key == sdl2.SDLK_a:      # 1,3 면 1, 2,4 면 2
            self.selection = 1 if self.selection in (1, 3) else 2
        elif event.key == sdl2.SDLK_d:      # 1,3 면 3, 2,4 면 4
            self.selection = 3 if self.selection in (1, 3) else 4

    def _stop_player_movement(self, client):
        # 상점 진입 시 기존에 눌려 있던 이동 키(WASD)를 모두 뗀 것으로 처리해 서버에 정지 전송
        if client is None:
            return
        release_events = []
        for key in (sdl2.SDLK_w, sdl2.SDLK_a, sdl2.SDLK_s, sdl2.SDLK_d):
            ev = sdl2.SDL_Event()
            ev.type = sdl2.SDL_KEYUP
            ev.key.keysym.sym = key
            release_events.append(ev)
        client.play_state(release_events)

    def handle_event(self, events, client):     # 상점 모드 전환 및 구매 요청 처리
        if self.store_mode:
            keyup_events = []
            for event in events:
                if event.type == sdl2.SDL_KEYDOWN:
                    if event.key == sdl2.SDLK_p:
                        self.store_mode = False
                        self.shop_message = ""
                        if client is not None:
                            client.exit_shop()
                    elif event.key == sdl2.SDLK_SPACE:
                        if client is not None:
                            client.send_shop_buy(self.selection)
                    else:
                        self.handle_store_key(event)
                elif event.type == sdl2.SDL_KEYUP:
                    keyup_events.append(event)
            # 상점 안에서 이동 키를 떼더라도 play_state 내부 눌림 목록에서 제거되도록 전달
            if keyup_events and client is not None:
                client.play_state(keyup_events)
        else:
            for event in events:
                if event.type == sdl2.SDL_KEYDOWN:
                    if event.key == sdl2.SDLK_p:
                        self.store_mode = True
                        self._stop_player_movement(client)
                        return
            if client is not None:
                client.play_state(events)

    def print_data(self):
        print(f"ClientWorld: time_limit={self.time_limit}, costs={self.costs},"
              f" players={self.players}, gold_count={self.gold_count}, "
              f"golds={self.golds}, remain_x10={self.remain_x10}, "
              f"team_gold={self.team_gold}, item_level={self.item_level}, selection={self.selection}")