import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))

from common.constants import GOLD_SPOT_COUNT
import random


def generate_gold_spots(count=GOLD_SPOT_COUNT):
    # [12/1] 원작 GoldSpot 좌표 범위 반영 : x in [10, 1000], y in [10, 300]
    spots = []
    for spot_id in range(count):
        x = random.randint(10, 1000)
        y = random.randint(10, 300)
        spots.append((spot_id, x, y))
    return spots


if __name__ == "__main__":
    spots = generate_gold_spots()
    for spot in spots:
        print(f"Spot ID: {spot[0]}, X: {spot[1]}, Y: {spot[2]}")