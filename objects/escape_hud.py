import math

from pico2d import load_image

from core.camera import camera
from objects.extraction import EXTRACT_TIME
from objects.farming_hud import _load_font
from objects.inventory import ITEMS
from objects.inventory_ui import draw_icon, icon_name
from objects.title_screen import _fill, _frame, text_width

# 7일 / 차량 탈출 UI (World에 넣지 않고 Game.draw에서 직접 그린다, 화면 좌표)
#   오른쪽 위: 날짜 + 시계 + 하루 진행 막대, 차량 부품 모음 현황, 지금 할 일
#   밤: 화면 전체를 어두운 남색으로 덮는다 (HUD보다 먼저)
#   길잡이: 화면 밖 목표(탈출 지점 = 초록, 차량 부품 / 차량 = 금색)는 화면 가장자리 화살표, 화면 안 부품은 위에서 까딱이는 화살표
#   탈출 지점 안: 화면 아래쪽 귀환 진행 막대
#   차량 근처: 차 위에 부품 칸 5개 + 조작 안내

PANEL_W = 236
EDGE = 12
PANEL_COLOR = (16, 13, 11, 200)
BORDER_COLOR = (92, 80, 66)
TEXT_MAIN = (235, 235, 235)
TEXT_SUB = (170, 160, 145)
TEXT_DIM = (110, 104, 96)
GOLD = (240, 196, 80)
GREEN = (120, 240, 150)
RED = (235, 95, 80)
NIGHT_COLOR = (6, 8, 26)
NIGHT_ALPHA = 70            # 한밤중 화면 전체에 덮는 색의 불투명도 (플레이어 주변 포함)
NIGHT_MASK = 'resources/images/effects/night_mask.png'   # 플레이어 주변만 밝은 어둠 (tools/make_assets.py)
NIGHT_MASK_SIZE = 2048      # 화면에 그리는 크기 (반지름 1024 > 화면 폭이라 플레이어가 어디 있어도 화면을 덮는다)
ICON_SCALE = 2              # 부품 아이콘 12px -> 24px
ARROW_SIZE = 28
ARROW_MARGIN = 26           # 화면 가장자리에서 화살표까지


class EscapeHud:
    def __init__(self, view_w, view_h):
        self.view_w, self.view_h = view_w, view_h
        self.font_big = _load_font(20)
        self.font = _load_font(14)
        self.font_small = _load_font(12)
        self.arrows = {'green': load_image('resources/images/ui/arrow_green.png'),
                       'gold': load_image('resources/images/ui/arrow_gold.png')}
        self.night_mask = load_image(NIGHT_MASK)
        self.time = 0.0

    def update(self, dt):
        self.time += dt

    # ---------------- 글자 ----------------
    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def _text_right(self, font, r, y, text, color):
        if font is not None:
            font.draw(r - text_width(font, text), y, text, color)

    def _text_center(self, font, cx, y, text, color):
        if font is not None:
            font.draw(cx - text_width(font, text) / 2, y, text, color)

    # ---------------- 밤 ----------------
    def draw_night(self, darkness, px, py):
        """밤: 화면 전체를 살짝 어둡게 하고, 플레이어 화면 좌표 (px, py) 주변만 남기고 더 어둡게 덮는다."""
        if darkness <= 0.01:
            return
        _fill(0, 0, self.view_w, self.view_h, NIGHT_COLOR + (int(NIGHT_ALPHA * darkness),))
        self.night_mask.opacify(darkness)
        self.night_mask.draw(px, py, NIGHT_MASK_SIZE, NIGHT_MASK_SIZE)
        self.night_mask.opacify(1.0)

    # ---------------- 오른쪽 위 패널 ----------------
    def draw_part_icon(self, item_id, cx, cy, state):
        """state: 'installed'(차에 달림) / 'bag'(가방에 있음) / 'missing'(아직 없음)."""
        s = 12 * ICON_SCALE // 2 + 3
        _fill(cx - s, cy - s, cx + s, cy + s, (36, 32, 29))
        border = {'installed': GREEN, 'bag': GOLD, 'missing': (70, 62, 54)}[state]
        _frame(cx - s, cy - s, cx + s, cy + s, border, 2 if state != 'missing' else 1)
        draw_icon(icon_name(ITEMS[item_id]), cx, cy, ICON_SCALE)
        if state == 'missing':
            _fill(cx - s + 1, cy - s + 1, cx + s - 1, cy + s - 1, (20, 18, 16, 170))

    def part_state(self, item_id, progress, inventory):
        if item_id in progress.installed:
            return 'installed'
        return 'bag' if inventory.count(item_id) > 0 else 'missing'

    def objective(self, progress, inventory, at_base, ending=False):
        """지금 할 일 한 줄."""
        if ending:
            return '마을을 빠져나가는 중...', GREEN
        if progress.is_complete:
            return '차량에서 E: 시동 걸고 탈출!', GOLD
        in_bag = sum(1 for i in progress.missing() if inventory.count(i) > 0)
        if in_bag and at_base:
            return '차량 옆에서 E: 부품 장착', GOLD
        if in_bag:
            return '탈출 지점으로 가서 기지로 귀환', GREEN
        if at_base:
            return '도로 끝 출구로 파밍 지역에 가자', TEXT_SUB
        return '금색 화살표의 차량 부품을 찾자', TEXT_SUB

    def draw_panel(self, days, progress, inventory, at_base, ending=False):
        r, t = self.view_w - EDGE, self.view_h - EDGE
        l = r - PANEL_W
        b = t - 134
        _fill(l, b, r, t, PANEL_COLOR)
        _frame(l, b, r, t, BORDER_COLOR, 1)

        # 날짜 + 시계
        last = days.day == days.day_count
        self._text(self.font_big, l + 12, t - 20, f'{days.day}일차', RED if last else GOLD)
        self._text(self.font_small, l + 74, t - 20, f'/ {days.day_count}일', TEXT_SUB)
        dark = days.darkness() > 0.5
        self._text_right(self.font_big, r - 12, t - 20, days.clock_text(), (150, 170, 255) if dark else TEXT_MAIN)
        self._text_right(self.font_small, r - 72, t - 20, '밤' if dark else '낮', TEXT_DIM)
        # 하루 진행 막대
        bl, bb, br = l + 12, t - 40, r - 12
        _fill(bl, bb, br, bb + 5, (40, 36, 32))
        _fill(bl, bb, bl + (br - bl) * days.time / days.day_length, bb + 5, RED if last else GOLD)

        # 차량 부품
        n = len(progress.installed)
        self._text(self.font, l + 12, t - 58, '차량 부품', TEXT_MAIN)
        self._text_right(self.font, r - 12, t - 58, f'{n} / {len(progress.part_ids)} 장착', GREEN if n else TEXT_SUB)
        gap = (PANEL_W - 24) / len(progress.part_ids)
        for i, item_id in enumerate(progress.part_ids):
            cx = l + 12 + gap * (i + 0.5)
            self.draw_part_icon(item_id, cx, t - 88, self.part_state(item_id, progress, inventory))

        text, color = self.objective(progress, inventory, at_base, ending)
        self._text(self.font_small, l + 12, b + 13, text, color)

    # ---------------- 길잡이 ----------------
    def draw_arrow(self, kind, sx, sy, angle, bob=False):
        img = self.arrows[kind]
        if bob:
            sy += 4 * math.sin(self.time * 5)
        img.composite_draw(angle, '', sx, sy, ARROW_SIZE, ARROW_SIZE)

    def draw_waypoints(self, targets, from_x, from_y):
        """targets: [(월드 x, 월드 y, 'green'/'gold')]. 화면 안이면 위에 까딱이는 화살표, 밖이면 가장자리 화살표."""
        cx, cy = from_x - camera.x, from_y - camera.y
        for wx, wy, kind in targets:
            sx, sy = wx - camera.x, wy - camera.y
            if 0 <= sx < self.view_w and 0 <= sy < self.view_h:
                if kind == 'gold':
                    self.draw_arrow(kind, sx, sy + 36, -math.pi / 2, bob=True)
                continue
            ang = math.atan2(sy - cy, sx - cx)
            # 화면 가운데(플레이어)에서 목표 쪽으로 그은 선이 가장자리와 만나는 곳
            m = ARROW_MARGIN
            dx, dy = math.cos(ang), math.sin(ang)
            ts = []
            if dx > 1e-6:
                ts.append((self.view_w - m - cx) / dx)
            if dx < -1e-6:
                ts.append((m - cx) / dx)
            if dy > 1e-6:
                ts.append((self.view_h - m - cy) / dy)
            if dy < -1e-6:
                ts.append((m - cy) / dy)
            tmin = max(0.0, min(ts)) if ts else 0.0
            self.draw_arrow(kind, cx + dx * tmin, cy + dy * tmin, ang)

    # ---------------- 탈출 지점 진행 ----------------
    def draw_extract_bar(self, timer):
        w, h = 300, 14
        l, b = self.view_w / 2 - w / 2, 120
        _fill(l - 10, b - 12, l + w + 10, b + h + 34, PANEL_COLOR)
        _frame(l - 10, b - 12, l + w + 10, b + h + 34, GREEN, 1)
        left = max(0.0, EXTRACT_TIME - timer)
        self._text_center(self.font, self.view_w / 2, b + h + 16, f'기지로 귀환 중...  {left:.1f}초', GREEN)
        _fill(l, b, l + w, b + h, (30, 40, 32))
        _fill(l, b, l + w * min(1.0, timer / EXTRACT_TIME), b + h, GREEN)

    # ---------------- 차량 ----------------
    def draw_car_panel(self, car, progress, inventory):
        """차 위에 부품 칸과 안내."""
        cx = car.x - camera.x
        b = car.bottom + car.h - camera.y + 16
        n = len(progress.part_ids)
        w = n * 34 + 24
        h = 86
        l = cx - w / 2
        _fill(l, b, l + w, b + h, PANEL_COLOR)
        _frame(l, b, l + w, b + h, GOLD if progress.is_complete else BORDER_COLOR, 2)
        self._text_center(self.font, cx, b + h - 14, f'탈출 차량  {len(progress.installed)} / {n}', GOLD)
        for i, item_id in enumerate(progress.part_ids):
            self.draw_part_icon(item_id, l + 12 + 17 + i * 34, b + 44, self.part_state(item_id, progress, inventory))
        if progress.is_complete:
            hint, color = 'E: 시동 걸고 탈출', GOLD
        elif any(inventory.count(i) > 0 for i in progress.missing()):
            hint, color = 'E: 가방의 부품 장착', GOLD
        else:
            hint, color = '파밍 지역에서 부품을 찾아오자', TEXT_SUB
        self._text_center(self.font_small, cx, b + 13, hint, color)
