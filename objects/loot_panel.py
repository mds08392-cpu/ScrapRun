from sdl2 import SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP, SDL_BUTTON_RIGHT

from core.camera import camera
from objects.inventory import ITEMS
from objects.inventory_ui import (BORDER_COLOR, PANEL_COLOR, SLOT, SLOT_BORDER, SLOT_BORDER_HOVER, SLOT_GAP,
                                  SLOT_COLOR, SLOT_HOVER_COLOR, TEXT_DIM, TEXT_MAIN, TEXT_TITLE, _load_font,
                                  draw_item_icon)
from objects.gun_parts import RARITY_COMMON, RARITY_COLOR
from objects.title_screen import _fill, _frame, text_width

# 파밍 창: 플레이어가 파밍 지점 근처에 가면 지점 옆에 내용물 칸을 보여 준다.
# 플레이어 반대쪽에 띄워서 캐릭터를 가리지 않는다. 인벤토리가 열려 있으면 인벤토리 창 오른쪽에 붙인다.
# 칸을 우클릭하면 그 아이템을, E를 누르면 전부를 인벤토리로 가져간다.
# 마우스를 올리면 인벤토리와 같은 툴팁을 보여 준다. 창 위에서 누른 마우스 버튼은 사격/조준으로 넘기지 않는다.
# UI라서 World에 넣지 않고 Game.draw에서 직접 그린다. 좌표는 화면 좌표(왼쪽 아래 원점).

COLS = 2                # 한 줄 칸 수
PAD = 10                # 창 안쪽 여백
HEAD_H = 30             # 제목 줄 높이
FOOT_H = 24             # 아래 안내 줄 높이
SPOT_GAP = 16           # 파밍 지점 칸과 창 사이
INV_GAP = 10            # 인벤토리 창과 파밍 창 사이
EDGE = 8                # 화면 가장자리 여백
TOP_MARGIN = 92         # 화면 위쪽은 상태 HUD(체력/스태미너/허기)가 있어서 비운다


class LootPanel:
    """Game이 매 프레임 set_spot()으로 가까운 파밍 지점을 정해 주면 그 내용물을 칸으로 그린다."""

    def __init__(self, view_w, view_h, inventory_ui):
        self.view_w, self.view_h = view_w, view_h
        self.inventory_ui = inventory_ui    # 툴팁 그리기를 빌려 쓴다
        self.font = _load_font(14)
        self.font_small = _load_font(12)
        self.spot = None            # 보여 줄 파밍 지점 (없으면 None = 창 숨김)
        self.player_x = 0           # 플레이어 월드 x (창을 플레이어 반대쪽에 띄우려고)
        self.beside = None          # 인벤토리 창 (l, b, r, t). 열려 있으면 그 옆에 붙인다
        self.w = PAD * 2 + COLS * SLOT + (COLS - 1) * SLOT_GAP
        self.l = self.b = self.r = self.t = 0
        self.mouse = (-1, -1)       # 화면 좌표 마우스 위치

    def set_spot(self, spot, player_x=0, beside=None):
        self.spot, self.player_x, self.beside = spot, player_x, beside
        if spot is not None:
            self.layout()

    @property
    def is_shown(self):
        return self.spot is not None

    @property
    def items(self):
        return self.spot.items if self.spot is not None and self.spot.items else []

    # ---------------- 위치 ----------------
    def layout(self):
        """창 위치 (l, b, r, t)를 정한다."""
        rows = max(1, (len(self.items) + COLS - 1) // COLS)
        h = HEAD_H + rows * SLOT + (rows - 1) * SLOT_GAP + FOOT_H + PAD // 2
        if self.beside is not None:
            il, ib, ir, it = self.beside
            l, t = ir + INV_GAP, it
            if l + self.w > self.view_w - EDGE:
                l = il - INV_GAP - self.w
        else:
            sl, sb, sr, st = self.spot.rect
            if self.player_x > self.spot.x:         # 플레이어가 오른쪽이면 창은 왼쪽에
                l = sl - camera.x - SPOT_GAP - self.w
            else:
                l = sr - camera.x + SPOT_GAP
            t = (sb + st) / 2 - camera.y + h / 2
        l = max(EDGE, min(self.view_w - EDGE - self.w, l))
        top = self.view_h - EDGE if self.beside is not None else self.view_h - TOP_MARGIN
        t = max(EDGE + h, min(top, t))
        self.l, self.t = int(l), int(t)
        self.r, self.b = self.l + self.w, self.t - h

    def slot_rect(self, index):
        """index번째 칸의 (l, b, r, t)."""
        c, r = index % COLS, index // COLS
        l = self.l + PAD + c * (SLOT + SLOT_GAP)
        t = self.t - HEAD_H - r * (SLOT + SLOT_GAP)
        return l, t - SLOT, l + SLOT, t

    @staticmethod
    def _inside(rect, x, y):
        l, b, r, t = rect
        return l <= x < r and b <= y < t

    def contains(self, x, y):
        return self.is_shown and self._inside((self.l, self.b, self.r, self.t), x, y)

    def hit_test(self, x, y):
        """마우스 위치의 칸 번호 (없으면 None)."""
        for i in range(len(self.items)):
            if self._inside(self.slot_rect(i), x, y):
                return i
        return None

    # ---------------- 이벤트 ----------------
    def handle_event(self, event):
        """마우스 이벤트를 받는다. 반환: (창이 이 이벤트를 가져갔는지, 우클릭으로 가져갈 칸 번호 또는 None).
        창 위에서 누른 버튼만 가져가고, 이동/떼기는 Game이 플레이어(조준선)에게도 넘기게 False를 돌려준다."""
        if event.type not in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            return False, None
        self.mouse = (event.x, self.view_h - 1 - event.y)
        if event.type != SDL_MOUSEBUTTONDOWN or not self.contains(*self.mouse):
            return False, None
        if event.button == SDL_BUTTON_RIGHT:
            return True, self.hit_test(*self.mouse)
        return True, None

    # ---------------- 그리기 ----------------
    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def draw_slot(self, index, hover):
        item_id, count = self.items[index]
        item = ITEMS[item_id]
        l, b, r, t = self.slot_rect(index)
        _fill(l, b, r, t, SLOT_HOVER_COLOR if hover else SLOT_COLOR)
        border = RARITY_COLOR[item.rarity] if item.rarity != RARITY_COMMON else SLOT_BORDER
        if hover:
            border = SLOT_BORDER_HOVER
        _frame(l, b, r, t, border, 2)
        cx, cy = (l + r) // 2, (b + t) // 2
        draw_item_icon(item, cx, cy)
        if count > 1 and self.font_small is not None:
            s = str(count)
            self.font_small.draw(r - 4 - text_width(self.font_small, s), b + 9, s, TEXT_MAIN)

    def draw(self):
        if not self.is_shown:
            return
        _fill(self.l, self.b, self.r, self.t, PANEL_COLOR)
        _frame(self.l, self.b, self.r, self.t, BORDER_COLOR, 2)
        self._text(self.font, self.l + PAD, self.t - HEAD_H // 2, '파밍', TEXT_TITLE)
        items = self.items
        if items and self.font_small is not None:
            s = 'E: 모두'
            self.font_small.draw(self.r - PAD - text_width(self.font_small, s), self.t - HEAD_H // 2, s, TEXT_DIM)
        hover = self.hit_test(*self.mouse)
        self._text(self.font_small, self.l + PAD, self.b + FOOT_H // 2 + 2,
                   '우클릭: 가져가기' if items else '', TEXT_DIM)
        if not items:
            l, b, r, t = self.slot_rect(0)
            self._text(self.font_small, self.l + PAD + 4, (b + t) / 2, '비어 있음', TEXT_DIM)
        for i in range(len(items)):
            self.draw_slot(i, i == hover)
        if hover is not None:
            item_id, count = items[hover]
            ui = self.inventory_ui
            ui.draw_lines(ui.item_lines(ITEMS[item_id], count, '우클릭: 가져가기'), self.mouse)
