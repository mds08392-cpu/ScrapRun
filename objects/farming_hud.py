from pico2d import load_font

from core.camera import camera
from objects.title_screen import _fill, _frame, text_width

# 파밍 UI: 가까운 파밍 지점 위에 "[E] 파밍" 안내, 화면 위쪽에 획득 알림
# UI라서 World에 넣지 않고 Game.draw에서 직접 그린다.

FONT_CANDIDATES = ('C:/Windows/Fonts/malgun.ttf', 'C:/Windows/Fonts/gulim.ttc',
                   '/System/Library/Fonts/AppleSDGothicNeo.ttc')

TOAST_TIME = 2.5            # 획득 알림을 보여 주는 시간 (초)
TOAST_Y_FROM_TOP = 60       # 화면 위에서 알림 줄까지
BOX_COLOR = (16, 13, 11, 200)
BORDER_COLOR = (92, 80, 66)
KEY_COLOR = (236, 182, 70)
TEXT_COLOR = (235, 235, 235)
WARN_COLOR = (235, 95, 80)


def _load_font(size):
    for path in FONT_CANDIDATES:
        try:
            return load_font(path, size)
        except (IOError, OSError):
            continue
    return None


class FarmingHud:
    """Game이 매 프레임 가까운 파밍 지점(target)을 정해 주면 그 위에 안내를 그리고,
    show()로 받은 획득 알림을 잠깐 보여 준다."""

    def __init__(self, view_w, view_h):
        self.view_w, self.view_h = view_w, view_h
        self.font = _load_font(14)
        self.target = None          # 안내를 띄울 파밍 지점 (없으면 None)
        self.toasts = []            # [(글자, 색, 남은 시간)]

    def show(self, text, warn=False):
        """화면 위쪽에 알림 한 줄을 추가한다 (최근 3줄까지)."""
        self.toasts.append([text, WARN_COLOR if warn else TEXT_COLOR, TOAST_TIME])
        self.toasts = self.toasts[-3:]

    def update(self, dt):
        for t in self.toasts:
            t[2] -= dt
        self.toasts = [t for t in self.toasts if t[2] > 0]

    def _box_text(self, cx, cy, parts):
        """[(글자, 색)]를 이어서 (cx, cy) 가운데에 반투명 상자와 함께 그린다."""
        if self.font is None:
            return
        widths = [text_width(self.font, s) for s, _ in parts]
        w = sum(widths) + 20
        l, b, r, t = cx - w // 2, cy - 13, cx + w // 2, cy + 13
        _fill(l, b, r, t, BOX_COLOR)
        _frame(l, b, r, t, BORDER_COLOR, 1)
        x = l + 10
        for (s, color), sw in zip(parts, widths):
            self.font.draw(x, cy, s, color)
            x += sw

    def draw(self):
        if self.target is not None:
            spot = self.target
            top = spot.rect[3]
            self._box_text(int(spot.x - camera.x), int(top - camera.y + 18), [('[E] ', KEY_COLOR), ('파밍', TEXT_COLOR)])
        y = self.view_h - TOAST_Y_FROM_TOP
        for text, color, _ in self.toasts:
            self._box_text(self.view_w // 2, y, [(text, color)])
            y -= 30
