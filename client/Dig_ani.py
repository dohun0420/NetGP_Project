from pico2d import load_image


class Dig_ani:
    image = None                    # [12/7] 채굴할 때마다 다시 읽지 않도록 한 번만 로드해 공유한다

    def __init__(self, x, y):
        if Dig_ani.image is None:
            Dig_ani.image = load_image('dig_animation.png')
        self.image = Dig_ani.image
        self.frame = 0
        self.x, self.y = x, y
        self.frame_time = 0

    def draw(self):
        self.image.clip_draw(self.frame * 25 , 0, 25, 25, self.x, self.y, 25, 25)

    def update(self):
        self.frame_time += 0.01
        if self.frame_time >= 0.1:
            self.frame = (self.frame + 1) % 2
            self.frame_time = 0
