from pico2d import load_image, load_wav


class Happy:
    image = None                    # [12/7] 채굴 성공마다 이미지 · 효과음을 다시 읽지 않도록 한 번만 로드해 공유한다
    sound = None

    def __init__(self, x, y):
        if Happy.image is None:
            Happy.image = load_image('Happy.png')
            Happy.sound = load_wav('Digdone.WAV')
        self.image = Happy.image
        self.bgm2 = Happy.sound
        self.x, self.y = x, y
        self.frame = 0
    def draw(self):
        self.image.clip_draw(self.frame * 500 , 0, 500, 500, self.x, self.y, 25, 25)

    def update(self):
        pass
