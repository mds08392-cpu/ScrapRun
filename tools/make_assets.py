# 탈출 차량 / 탈출 지점 / 방향 화살표 이미지를 만든다 (Pillow 필요).
# 실행: ScrapRun 폴더에서 python tools/make_assets.py
#   resources/images/objects/escape_car.png   공장 타일셋의 고장 난 자동차(2x2 타일)를 잘라낸 것
#   resources/images/effects/extract_zone.png 탈출 지점 바닥 표시 (초록 원 + 점선 테두리)
#   resources/images/ui/arrow_green.png       화면 가장자리 방향 표시 (탈출 지점)
#   resources/images/ui/arrow_gold.png        화면 가장자리 방향 표시 (차량 부품 / 차량)
#   resources/images/effects/night_mask.png   밤 어둠 (가운데 = 플레이어 주변만 밝은 원형 그라데이션, 게임에서 8배로 그림)
import math
import os

from PIL import Image, ImageDraw

TILESET = 'resources/images/tilesets/factory_tileset.png'
CAR_TILE_RECT = (192, 416, 256, 480)    # 타일 110, 111, 118, 119 (8열 타일셋의 6~7열, 13~14행)


def make_car():
    img = Image.open(TILESET).convert('RGBA').crop(CAR_TILE_RECT)
    img = img.crop(img.getbbox())
    os.makedirs('resources/images/objects', exist_ok=True)
    img.save('resources/images/objects/escape_car.png')
    print('car', img.size)


def make_zone(size=48):
    """탈출 지점: 반투명 초록 원 + 점선 테두리 (게임에서 2배로 그림 -> 96px)."""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2 - 0.5
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c)
            if r <= size / 2 - 3:
                d.point((x, y), (70, 230, 110, 46))
            if size / 2 - 3 < r <= size / 2 - 1:
                ang = math.degrees(math.atan2(y - c, x - c)) % 360
                if int(ang // 15) % 2 == 0:
                    d.point((x, y), (120, 255, 150, 230))
    # 가운데 십자 표시
    for i in range(-5, 6):
        d.point((int(c) + i, int(c)), (150, 255, 170, 200))
        d.point((int(c), int(c) + i), (150, 255, 170, 200))
    img.save('resources/images/effects/extract_zone.png')


def make_arrow(path, fill, outline):
    """오른쪽을 가리키는 16x16 화살표 (게임에서 회전해서 그린다)."""
    img = Image.new('RGBA', (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(2, 3), (14, 8), (2, 13), (5, 8)]
    d.polygon(pts, fill=fill, outline=outline)
    img.save(path)


def make_night_mask(size=256, inner=0.07, outer=0.24, max_alpha=225):
    """가운데가 투명하고 바깥으로 갈수록 어두워지는 남색 원. inner/outer는 크기에 대한 반지름 비율."""
    img = Image.new('RGBA', (size, size))
    px = img.load()
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c) / size
            t = min(1.0, max(0.0, (r - inner) / (outer - inner)))
            t = t * t * (3 - 2 * t)     # smoothstep
            px[x, y] = (6, 8, 26, int(max_alpha * t))
    img.save('resources/images/effects/night_mask.png')


def main():
    make_car()
    make_night_mask()
    make_zone()
    make_arrow('resources/images/ui/arrow_green.png', (110, 240, 140, 255), (20, 60, 30, 255))
    make_arrow('resources/images/ui/arrow_gold.png', (240, 196, 80, 255), (70, 50, 10, 255))
    print('done')


if __name__ == '__main__':
    main()
