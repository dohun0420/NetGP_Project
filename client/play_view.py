import time
from pico2d import load_font
from BGM import BGM
from Dig_ani import Dig_ani
from gold_view import GoldView
from Happy import Happy
from hud import HUD
from map_view import MapView
from player_view import PlayerView
from Sad import Sad
from Selection_view import Selection
from Store import Store
from end_view import Ending


def facing_from_dir(direction):
    # dir : 0 아래 / 1 왼쪽 / 2 오른쪽 / 3 위
    if direction == 1:
        return 'a'
    elif direction == 2:
        return 'd'
    elif direction == 3:
        return 'w'
    else:
        return 's'


class PlayView:
    # 플레이 화면 하나를 그린다. 서버가 보낸 값을 담은 ClientWorld 를 받아서
    # 배경 -> 금괴 -> 플레이어 3명 -> HUD 순서로 그리기만 한다. (이동 · 채굴 · 시간 계산은 서버가 한다)
    def __init__(self):
        self.tracks = {}
        self.current_track = None
        self.map = MapView()
        self.golds = GoldView()
        self.hud = HUD()
        self.players = {}                   # player_id -> PlayerView (처음 나왔을 때 만든다)
        self.dig_anis = {}                  # [12/1] player_id -> Dig_ani
        self.result_anis = {}               # [12/1] player_id -> (kind, Happy|Sad)
        self.selection = Selection()
        self.store = Store()
        self.ending = Ending()
        self.shop_font = load_font('gulim.ttc', 28)     # 폰트 객체 재사용 / 한글 폰트 깨짐 현상으로 인해 변경
        self.last_update_time = None

    def set_bgm(self, filename):
        if filename == self.current_track:
            return
        if self.current_track is not None:
            self.tracks[self.current_track].stop()
        if filename is not None:
            if filename not in self.tracks:
                self.tracks[filename] = BGM(filename)
            self.tracks[filename].play()
        self.current_track = filename

    def _player_view(self, player_id):
        if player_id not in self.players:
            self.players[player_id] = PlayerView(player_id)
        return self.players[player_id]

    def update(self, world):
        now = time.monotonic()
        dt = 0.016 if self.last_update_time is None else (now - self.last_update_time)
        self.last_update_time = now

        self.set_bgm('Store.mp3' if world.store_mode else 'Cave.mp3')
        # 매 프레임 호출 : 서버 값을 PlayerView 에 넣고, 애니메이션 프레임을 진행한다.
        if world.store_mode:
            self.selection.move(world.selection)
        else:
            self.golds.update(dt, world.golds)  # [12/2] 금괴 스팟 개별 랜덤 애니메이션 업데이트

            for player_id, data in world.players.items():
                view = self._player_view(player_id)
                is_mining = (data['state'] == 2)
                view.set_state(
                    data['x'], data['y'], facing_from_dir(data['dir']),
                    moving=data['state'] == 1,
                    mining=is_mining,
                )
                view.update()

                # [12/1] 채굴 중 머리 위 애니메이션(Dig_ani)
                if is_mining:
                    if player_id not in self.dig_anis:
                        self.dig_anis[player_id] = Dig_ani(data['x'], data['y'] + 40)
                    else:
                        self.dig_anis[player_id].x = data['x']
                        self.dig_anis[player_id].y = data['y'] + 40
                    self.dig_anis[player_id].update()
                else:
                    self.dig_anis.pop(player_id, None)

            # [12/1] 채굴 성공(Happy) / 실패(Sad) 애니메이션 0.5초 동기화
            for player_id in list(self.result_anis.keys()):
                if player_id not in world.mining_results:
                    del self.result_anis[player_id]

            for player_id, info in world.mining_results.items():
                pdata = world.players.get(player_id)
                if pdata is None:
                    continue
                kind = info['kind']
                if player_id not in self.result_anis or self.result_anis[player_id][0] != kind:
                    ani = Happy(pdata['x'], pdata['y'] + 40) if kind == 'happy' else Sad(pdata['x'], pdata['y'] + 40)
                    if kind == 'happy' and hasattr(ani, 'bgm2'):
                        ani.bgm2.play()
                    self.result_anis[player_id] = (kind, ani)
                else:
                    _, ani = self.result_anis[player_id]
                    ani.x, ani.y = pdata['x'], pdata['y'] + 40
                    ani.update()

    def draw(self, world):
        if world.store_mode:
            self.store.draw()
            self.selection.draw()
            self.hud.draw_count_only(world.team_gold)  # 상점 모드에서는 gold count 만 그린다.
            # [11/27] 서버가 GAME_START 로 전달한 3인 기준 비용표 및 보유/구매 결과 표시
            if len(world.costs) == 4:
                cost_positions = ((320, 360), (320, 170), (815, 360), (815, 170))
                for idx, (cx, cy) in enumerate(cost_positions, start=1):
                    label = "OWNED" if world.item_level >= idx else f"X {world.costs[idx - 1]}"
                    color = (255, 255, 255) if world.item_level >= idx else (40, 40, 40)
                    self.shop_font.draw(cx, cy, label, color)
            if world.shop_message:
                self.shop_font.draw(320, 510, world.shop_message, (255, 230, 100))
        else:
            self.map.draw()
            self.golds.draw(world.golds)
            # 화면 위쪽(y 가 큰 쪽)이 먼저 그려져야 아래쪽 캐릭터가 위에 겹쳐 보인다.
            for view in sorted(self.players.values(), key=lambda v: -v.y):
                view.draw()
            for ani in self.dig_anis.values():
                ani.draw()
            for _, ani in self.result_anis.values():
                ani.draw()
            self.hud.draw(world.team_gold, world.remain_x10, world.item_level)

    def draw_lobby(self, world):
        self.map.draw()
        self.shop_font.draw(340, 300, f"Waiting for players... ({world.waiting_count} / 3)", (255, 255, 255))

    def draw_ending(self, world):
        self.set_bgm('Ending.mp3')
        self.ending.draw(world.result)

    def draw_error(self, world):
        self.set_bgm(None)
        self.map.draw()
        self.shop_font.draw(120, 320, world.error_message, (255, 90, 90))
        self.shop_font.draw(260, 260, "[Press SPACE to Retry / ESC to Quit]", (255, 255, 255))