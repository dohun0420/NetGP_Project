import random
from pico2d import load_image


class GoldView:
    def __init__(self):
        self.image = load_image('GoldSpot.png')
        self.frame_count = 4
        self.frame_w = self.image.w // self.frame_count
        self.frame_h = self.image.h
        self.anim_states = {}  # spot_id -> {'frame': int, 'timer': float, 'interval': float}

    def _get_anim_state(self, spot_id):
        if spot_id not in self.anim_states:
            self.anim_states[spot_id] = {
                'frame': random.randint(0, self.frame_count - 1),   # 시작 프레임을 랜덤하게 분산
                'timer': random.uniform(0.0, 0.25),                  # 초기 타이머 오프셋 랜덤
                'interval': random.uniform(0.14, 0.28),              # 스팟마다 반짝이는 속도 다르게 설정
            }
        return self.anim_states[spot_id]

    def update(self, dt, golds):
        # 사라진(채굴된) 스팟 정리
        for spot_id in list(self.anim_states.keys()):
            if spot_id not in golds:
                del self.anim_states[spot_id]

        # 활성화된 스팟별 개별 프레임 갱신
        for spot_id in golds:
            state = self._get_anim_state(spot_id)
            state['timer'] += dt
            if state['timer'] >= state['interval']:
                state['timer'] -= state['interval']
                state['frame'] = (state['frame'] + 1) % self.frame_count

    def draw(self, golds):
        for spot_id, pos in golds.items():
            state = self._get_anim_state(spot_id)
            left = state['frame'] * self.frame_w
            # 원본 이미지 크기가 크면 draw_w, draw_h 값을 조절하세요 (예: 40, 40)
            self.image.clip_draw(left, 0, self.frame_w, self.frame_h, pos['x'], pos['y'], 28, 28)