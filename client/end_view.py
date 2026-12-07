from pico2d import *

class Ending:
    def __init__(self):
        self.x, self.y = 500, 300
        self.image = load_image('Ending.png')
        self.font = load_font('arial.ttf', 24)

    def update(self):
        pass

    def draw(self, result):
        self.image.draw(self.x, self.y, 1000, 600)
        self.font.draw(740, 260, f'{result * 1000000:,}', (255, 255, 255))   # [12/7] 0개일 때 '0,000,000' 이 아니라 '0'
        self.font.draw(430, 40, '[Press ESC]', (0, 0, 0))
