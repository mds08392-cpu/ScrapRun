import math

from pico2d import load_image

from core.camera import camera
from objects.farming_hud import _load_font
from objects.title_screen import text_width

# 탈출 지점: 파밍 지역(빅팜/공장/항구)에서 기지(시작 맵)로 돌아가는 곳.
# 바닥에 초록 원을 그리고(LAYER_BG, 타일맵 다음), 플레이어 발밑이 원 안에 EXTRACT_TIME초 동안 머무르면 귀환한다.
# 시간 재기 / 귀환은 Game이 한다 (Game.update_extraction).

ZONE_IMAGE = 'resources/images/effects/extract_zone.png'   # tools/make_assets.py가 만든다
ZONE_SCALE = 2
RADIUS = 44             # 이 반지름(px) 안이면 탈출 지점 안
EXTRACT_TIME = 3.0      # 머물러야 하는 시간 (초)
LABEL = '탈출 지점'
LABEL_COLOR = (150, 255, 170)

_image = None
_font = None


class ExtractionZone:
    def __init__(self, x, y):
        global _image, _font
        if _image is None:
            _image = load_image(ZONE_IMAGE)
            _font = _load_font(13)
        self.x, self.y = x, y
        self.time = 0.0
        self.active = False         # 플레이어가 안에 있으면 True (더 밝게)

    def contains(self, x, y):
        return math.hypot(x - self.x, y - self.y) <= RADIUS

    def update(self, dt):
        self.time += dt

    def draw(self):
        sx, sy = self.x - camera.x, self.y - camera.y
        if not (-100 < sx < camera.view_w + 100 and -100 < sy < camera.view_h + 100):
            return
        pulse = 0.5 + 0.5 * math.sin(self.time * 3)
        size = _image.w * ZONE_SCALE * (1.0 + 0.05 * pulse)
        _image.opacify(1.0 if self.active else 0.55 + 0.35 * pulse)
        _image.draw(sx, sy, size, size)
        _image.opacify(1.0)
        if _font is not None:
            _font.draw(sx - text_width(_font, LABEL) / 2, sy + RADIUS + 14, LABEL, LABEL_COLOR)
