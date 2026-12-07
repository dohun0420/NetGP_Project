from pico2d import load_image


class Sad:
    image = None                    # [12/7] 채굴 실패마다 다시 읽지 않도록 한 번만 로드해 공유한다

    def __init__(self, x, y):
        if Sad.image is None:
            Sad.image = load_image('Sad.png')
        self.image = Sad.image
        self.x, self.y = x, y
        self.frame = 0

    def draw(self):
        self.image.clip_draw(self.frame * 225 , 0, 225, 225, self.x, self.y, 25, 25)

    def update(self):
        pass
