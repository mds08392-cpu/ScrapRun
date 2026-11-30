from pico2d import load_font
from sdl2 import SDL_KEYDOWN, SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP

from objects.gun import SLOTS, SLOT_NAMES
from objects.gun_parts import RARITY_COMMON, RARITY_COLOR
from objects.inventory import AMMO_ID, ITEMS, KIND_AMMO, KIND_CONSUMABLE, KIND_MATERIAL, KIND_PART
from objects.title_screen import _fill, _frame, text_width

# I키로 여는 인벤토리 창 (화면 가운데)
#   왼쪽: 총에 달린 파츠 슬롯 4개 (손잡이/배율/총구/탄창)
#   오른쪽: 가방 칸 (Inventory.cols x rows)
# UI라서 World에 넣지 않고 Game.draw에서 맨 위에 직접 그린다. 좌표는 화면 좌표(왼쪽 아래 원점).

FONT_CANDIDATES = ('C:/Windows/Fonts/malgun.ttf', 'C:/Windows/Fonts/gulim.ttc',
                   '/System/Library/Fonts/AppleSDGothicNeo.ttc')

SLOT = 56               # 칸 한 변 (화면 px)
SLOT_GAP = 6            # 칸 사이 간격
PAD = 20                # 패널 안쪽 여백
HEAD_H = 58             # 제목 + 구역 이름 줄 높이
FOOT_H = 30             # 아래 조작 안내 줄 높이
EQUIP_COL_W = 200       # 왼쪽 장착 칸 구역 폭 (칸 + 파츠 이름)
COL_GAP = 24            # 장착 구역과 가방 사이

ICON_SCALE = 3          # 아이콘 원본 12x12 px -> 36px

DIM_COLOR = (0, 0, 0, 140)              # 창 뒤 화면 어둡게
PANEL_COLOR = (22, 19, 17, 235)
BORDER_COLOR = (92, 80, 66)
SLOT_COLOR = (36, 32, 29)
SLOT_HOVER_COLOR = (54, 48, 42)
SLOT_BORDER = (70, 62, 54)
SLOT_BORDER_HOVER = (236, 182, 70)

TEXT_TITLE = (236, 182, 70)
TEXT_LABEL = (170, 160, 145)
TEXT_MAIN = (235, 235, 235)
TEXT_DIM = (110, 104, 96)
TEXT_HP = (110, 220, 110)


def _load_font(size):
    """후보 폰트 중 처음 열리는 것을 반환한다. 하나도 없으면 None."""
    for path in FONT_CANDIDATES:
        try:
            return load_font(path, size)
        except (IOError, OSError):
            continue
    return None


# ---------------------------------------------------------------
# 아이템 아이콘 (12x12 픽셀아트를 글자로 그려 두고 사각형으로 칠한다. '.'은 투명)
# ---------------------------------------------------------------
METAL = {'k': (40, 40, 44), 'm': (150, 150, 158), 'd': (100, 100, 108), 'l': (200, 200, 206),
         'a': (226, 180, 80), 'g': (90, 160, 220)}

ICONS = {
    'ammo': ({'a': (200, 110, 60), 'b': (150, 80, 45), 'c': (226, 180, 80), 'd': (140, 100, 40)}, (
        "............",
        "..a...a...a.",
        ".aaa.aaa.aaa",
        ".bbb.bbb.bbb",
        ".ccc.ccc.ccc",
        ".ccc.ccc.ccc",
        ".ccc.ccc.ccc",
        ".ccc.ccc.ccc",
        ".ccc.ccc.ccc",
        ".ccc.ccc.ccc",
        ".ddd.ddd.ddd",
        "............",
    )),
    'scrap': ({'k': (60, 56, 52), 'm': (140, 135, 128), 'l': (190, 186, 178), 'r': (150, 80, 40)}, (
        "............",
        "....kkkk....",
        "...kmmmmk...",
        "..kmllmmmk..",
        ".kmllmmmmmk.",
        ".kmmmmmrmmk.",
        ".kmmmmrrmmk.",
        "..kmmmmmmk..",
        "..kkmmmmk...",
        "....kkkk....",
        "............",
        "............",
    )),
    'bandage': ({'w': (235, 230, 220), 's': (180, 175, 165), 'r': (200, 60, 60)}, (
        "............",
        "............",
        "...wwwwww...",
        "..wsssssww..",
        ".wwwwwwwwsw.",
        ".wwwwwwwwsw.",
        ".wwrrwwwwsw.",
        ".wwrrwwwwsw.",
        ".wwwwwwwwsw.",
        "..wsssssww..",
        "...wwwwww...",
        "............",
    )),
    'medkit': ({'k': (70, 30, 30), 'r': (200, 55, 50), 'w': (240, 240, 240)}, (
        "............",
        "....kkkk....",
        "....k..k....",
        ".kkkkkkkkkk.",
        ".krrrrrrrrk.",
        ".krrrwwrrrk.",
        ".krrwwwwrrk.",
        ".krrwwwwrrk.",
        ".krrrwwrrrk.",
        ".krrrrrrrrk.",
        ".kkkkkkkkkk.",
        "............",
    )),
    'grip': (METAL, (
        "............",
        "kkkkkkkkkkkk",
        "kllllllllllk",
        "kkkkmmmkkkkk",
        "...kmmmk....",
        "...kmdmk....",
        "...kmmmk....",
        "...kmdmk....",
        "...kmmmk....",
        "...kmdmk....",
        "...kkkkk....",
        "............",
    )),
    'sight': (METAL, (
        "............",
        "............",
        "kkkk....kkkk",
        "kggkkkkkkggk",
        "kggllllllggk",
        "kggmmmmmmggk",
        "kggkkkkkkggk",
        "kkkk.kk.kkkk",
        ".....kk.....",
        "...kkkkkk...",
        "............",
        "............",
    )),
    'muzzle': (METAL, (
        "............",
        "............",
        "............",
        "...kkkkkkk..",
        "kkkkllllllk.",
        "kmmkmdmdmkmk",
        "kmmkmdmdmkmk",
        "kkkkmmmmmkk.",
        "...kkkkkkk..",
        "............",
        "............",
        "............",
    )),
    'magazine': (METAL, (
        "...kkkkk....",
        "...kaaak....",
        "..kkkkkkk...",
        "..klllllk...",
        "..kmdmmmk...",
        "..kmmmmmk...",
        "...kmdmmmk..",
        "...kmmmmmk..",
        "....kmdmmmk.",
        "....kmmmmmk.",
        "....kkkkkkk.",
        "............",
    )),
}


def _icon_runs(palette, rows):
    """아이콘 글자 그림을 가로로 이어진 같은 색 구간 [(x0, x1, y, color)]로 바꾼다 (y는 아래에서부터)."""
    runs = []
    n = len(rows)
    for r, line in enumerate(rows):
        y = n - 1 - r
        x = 0
        while x < len(line):
            ch = line[x]
            if ch == '.':
                x += 1
                continue
            x1 = x
            while x1 + 1 < len(line) and line[x1 + 1] == ch:
                x1 += 1
            runs.append((x, x1 + 1, y, palette[ch]))
            x = x1 + 1
    return runs


ICON_RUNS = {name: _icon_runs(*data) for name, data in ICONS.items()}
ICON_SIZE = 12


def icon_name(item):
    """아이템 정의 -> 아이콘 이름."""
    if item.kind == KIND_PART:
        return item.part.slot
    if item.kind == KIND_AMMO:
        return 'ammo'
    if item.kind == KIND_CONSUMABLE:
        return 'medkit' if item.heal >= 50 else 'bandage'
    if item.kind == KIND_MATERIAL:
        return 'scrap'
    return 'scrap'


def draw_icon(name, cx, cy, scale=ICON_SCALE):
    """아이콘을 (cx, cy) 가운데에 그린다."""
    left = cx - ICON_SIZE * scale // 2
    bottom = cy - ICON_SIZE * scale // 2
    for x0, x1, y, color in ICON_RUNS[name]:
        _fill(left + x0 * scale, bottom + y * scale, left + x1 * scale, bottom + (y + 1) * scale, color)


class InventoryUI:
    """플레이어 인벤토리 창. is_open일 때만 그리고, 열려 있는 동안 Game이 이벤트를 이쪽으로 보낸다."""

    def __init__(self, player, view_w, view_h):
        self.player = player
        self.view_w, self.view_h = view_w, view_h
        self.is_open = False
        self.font_title = _load_font(20)
        self.font = _load_font(14)
        self.font_small = _load_font(12)
        self.mouse = (-1, -1)          # 화면 좌표 마우스 위치

        inv = player.inventory
        grid_w = inv.cols * SLOT + (inv.cols - 1) * SLOT_GAP
        grid_h = inv.rows * SLOT + (inv.rows - 1) * SLOT_GAP
        equip_h = len(SLOTS) * SLOT + (len(SLOTS) - 1) * SLOT_GAP
        body_h = max(grid_h, equip_h)
        self.w = PAD + EQUIP_COL_W + COL_GAP + grid_w + PAD
        self.h = HEAD_H + body_h + FOOT_H + PAD // 2
        self.l = (view_w - self.w) // 2
        self.b = (view_h - self.h) // 2
        self.r, self.t = self.l + self.w, self.b + self.h
        self.body_t = self.t - HEAD_H                   # 칸 구역 위쪽
        self.equip_l = self.l + PAD
        self.grid_l = self.l + PAD + EQUIP_COL_W + COL_GAP
        self.grid_w = grid_w

    # ---------------- 열기 / 닫기 ----------------
    def open(self):
        self.is_open = True

    def close(self):
        self.is_open = False

    def toggle(self):
        if self.is_open:
            self.close()
        else:
            self.open()

    # ---------------- 칸 위치 ----------------
    def grid_rect(self, index):
        """가방 index 칸의 (l, b, r, t)."""
        cols = self.player.inventory.cols
        c, r = index % cols, index // cols
        l = self.grid_l + c * (SLOT + SLOT_GAP)
        t = self.body_t - r * (SLOT + SLOT_GAP)
        return l, t - SLOT, l + SLOT, t

    def equip_rect(self, slot):
        """총 파츠 slot 칸의 (l, b, r, t)."""
        i = SLOTS.index(slot)
        t = self.body_t - i * (SLOT + SLOT_GAP)
        return self.equip_l, t - SLOT, self.equip_l + SLOT, t

    @staticmethod
    def _inside(rect, x, y):
        l, b, r, t = rect
        return l <= x < r and b <= y < t

    def hit_test(self, x, y):
        """마우스 위치의 칸: ('grid', 칸 번호) / ('equip', 슬롯) / None."""
        for i in range(len(self.player.inventory)):
            if self._inside(self.grid_rect(i), x, y):
                return 'grid', i
        for slot in SLOTS:
            if self._inside(self.equip_rect(slot), x, y):
                return 'equip', slot
        return None

    # ---------------- 이벤트 ----------------
    def handle_event(self, event):
        """창이 열려 있을 때 Game이 넘겨주는 이벤트를 처리한다."""
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            self.mouse = (event.x, self.view_h - 1 - event.y)

    # ---------------- 그리기 ----------------
    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def _text_right(self, font, r, y, text, color):
        if font is not None:
            font.draw(r - text_width(font, text), y, text, color)

    def draw_slot_box(self, rect, item, hover):
        """칸 배경/테두리. 아이템이 희귀하면 테두리를 희귀도 색으로."""
        l, b, r, t = rect
        _fill(l, b, r, t, SLOT_HOVER_COLOR if hover else SLOT_COLOR)
        border = SLOT_BORDER
        if item is not None and item.rarity != RARITY_COMMON:
            border = RARITY_COLOR[item.rarity]
        if hover:
            border = SLOT_BORDER_HOVER
        _frame(l, b, r, t, border, 2)

    def draw_stack(self, stack, cx, cy):
        """아이템 아이콘 + 개수(2개 이상일 때)를 그린다."""
        item = stack.item
        draw_icon(icon_name(item), cx, cy)
        if stack.count > 1:
            self._text_right(self.font_small, cx + SLOT // 2 - 4, cy - SLOT // 2 + 9, str(stack.count), TEXT_MAIN)

    def draw(self):
        if not self.is_open:
            return
        p, inv = self.player, self.player.inventory
        hover = self.hit_test(*self.mouse)

        _fill(0, 0, self.view_w, self.view_h, DIM_COLOR)
        _fill(self.l, self.b, self.r, self.t, PANEL_COLOR)
        _frame(self.l, self.b, self.r, self.t, BORDER_COLOR, 2)

        # 제목 줄: 이름 / 체력 / 탄약
        title_y = self.t - 20
        self._text(self.font_title, self.l + PAD, title_y, '인벤토리', TEXT_TITLE)
        self._text_right(self.font, self.r - PAD, title_y,
                         f'체력 {p.hp}/{p.max_hp}    탄약 {p.ammo} / {inv.count(AMMO_ID)}', TEXT_HP)
        _fill(self.l + PAD, self.t - 38, self.r - PAD, self.t - 37, BORDER_COLOR)
        head_y = self.body_t + 10
        self._text(self.font, self.equip_l, head_y, f'{p.gun.name} 파츠', TEXT_LABEL)
        self._text(self.font, self.grid_l, head_y, '가방', TEXT_LABEL)
        used = sum(1 for s in inv.slots if s is not None)
        self._text_right(self.font_small, self.grid_l + self.grid_w, head_y, f'{used}/{len(inv)}', TEXT_DIM)

        # 장착 칸
        for slot in SLOTS:
            rect = self.equip_rect(slot)
            part = p.gun.parts[slot]
            item = ITEMS[part.id] if part is not None else None
            self.draw_slot_box(rect, item, hover == ('equip', slot))
            l, b, r, t = rect
            cx, cy = (l + r) // 2, (b + t) // 2
            if item is not None:
                draw_icon(icon_name(item), cx, cy)
                self._text(self.font, r + 10, cy + 9, SLOT_NAMES[slot], TEXT_LABEL)
                self._text(self.font, r + 10, cy - 10, part.name, RARITY_COLOR[part.rarity])
            else:
                self._text(self.font, r + 10, cy + 9, SLOT_NAMES[slot], TEXT_LABEL)
                self._text(self.font, r + 10, cy - 10, '비어 있음', TEXT_DIM)

        # 가방 칸
        for i, stack in enumerate(inv.slots):
            rect = self.grid_rect(i)
            self.draw_slot_box(rect, stack.item if stack else None, hover == ('grid', i))
            if stack is not None:
                l, b, r, t = rect
                self.draw_stack(stack, (l + r) // 2, (b + t) // 2)

        self._text(self.font_small, self.l + PAD, self.b + FOOT_H // 2 + 2, 'I / ESC: 닫기', TEXT_DIM)
