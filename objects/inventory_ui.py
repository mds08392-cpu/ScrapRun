from pico2d import load_font, load_image
from sdl2 import (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP,
                  SDL_BUTTON_LEFT, SDL_BUTTON_RIGHT)

from core import sound
from objects.gun import SLOTS, SLOT_NAMES
from objects.gun_parts import RARITY_COMMON, RARITY_COLOR
from objects.inventory import (AMMO_ID, ITEMS, KIND_AMMO, KIND_CONSUMABLE, KIND_FOOD, KIND_MATERIAL, KIND_NAMES,
                               KIND_PART, KIND_VEHICLE, USABLE_KINDS, ItemStack)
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

ICON_SCALE = 3          # 글자 그림 아이콘 원본 12x12 px -> 36px
IMAGE_ICON_SCALE = 2    # 이미지 아이콘(음식 등) 원본 16x16 px -> 32px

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

TOOLTIP_W = 260
TOOLTIP_PAD = 10
TOOLTIP_LINE_H = 18
TOOLTIP_COLOR = (12, 10, 9)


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


# 차량 탈출 부품 아이콘 (아이콘 이름 = 아이템 id)
VEHICLE_ICONS = {
    'car_battery': ({'k': (24, 24, 28), 'd': (70, 72, 80), 'y': (226, 180, 80), 'r': (210, 60, 50),
                     'b': (80, 140, 220)}, (
        "............",
        "..kk....kk..",
        "..rk....bk..",
        "kkkkkkkkkkkk",
        "kddddddddddk",
        "kdyyyyyyyydk",
        "kdyyyyyyyydk",
        "kddddddddddk",
        "kddddddddddk",
        "kddddddddddk",
        "kkkkkkkkkkkk",
        "............",
    )),
    'car_tire': ({'k': (16, 16, 18), 't': (52, 52, 56), 'm': (150, 150, 158), 'l': (205, 205, 210),
                  'd': (90, 90, 96)}, (
        "....kkkk....",
        "..kkttttkk..",
        ".kttttttttk.",
        ".ktttmmtttk.",
        "kttmmddmmttk",
        "kttmdlldmttk",
        "kttmdlldmttk",
        "kttmmddmmttk",
        ".ktttmmtttk.",
        ".kttttttttk.",
        "..kkttttkk..",
        "....kkkk....",
    )),
    'spark_plug': ({'k': (30, 30, 34), 'l': (200, 200, 206), 'w': (235, 232, 222), 'm': (150, 150, 158),
                    'd': (100, 100, 108), 'a': (255, 170, 60)}, (
        ".....kk.....",
        ".....ll.....",
        "....kllk....",
        "....kwwk....",
        "....kwwk....",
        "....kwwk....",
        "...kmmmmk...",
        "...kmddmk...",
        "...kmmmmk...",
        "....kmmk....",
        ".....mk.....",
        "....a..a....",
    )),
    'fuel_can': ({'k': (30, 14, 12), 'm': (150, 150, 158), 'r': (180, 46, 36), 'R': (232, 96, 72)}, (
        "....kkk.....",
        "...kmmk.....",
        "..kkkkkkkk..",
        ".krrrrrrrrk.",
        ".krRrrrrRrk.",
        ".krrRrrRrrk.",
        ".krrrRRrrrk.",
        ".krrRrrRrrk.",
        ".krRrrrrRrk.",
        ".krrrrrrrrk.",
        ".kkkkkkkkkk.",
        "............",
    )),
    'engine_part': ({'k': (34, 34, 38), 'm': (160, 160, 168), 'd': (100, 100, 108)}, (
        ".....kk.....",
        "..k.kmmk.k..",
        ".kmkmmmmkmk.",
        "..kmmmmmmk..",
        ".kmmmddmmmk.",
        "kmmmd..dmmmk",
        "kmmmd..dmmmk",
        ".kmmmddmmmk.",
        "..kmmmmmmk..",
        ".kmkmmmmkmk.",
        "..k.kmmk.k..",
        ".....kk.....",
    )),
}
ICONS.update(VEHICLE_ICONS)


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
    if item.kind == KIND_VEHICLE:
        return item.id
    return 'scrap'


def draw_icon(name, cx, cy, scale=ICON_SCALE):
    """아이콘을 (cx, cy) 가운데에 그린다."""
    left = cx - ICON_SIZE * scale // 2
    bottom = cy - ICON_SIZE * scale // 2
    for x0, x1, y, color in ICON_RUNS[name]:
        _fill(left + x0 * scale, bottom + y * scale, left + x1 * scale, bottom + (y + 1) * scale, color)


_image_cache = {}


def draw_item_icon(item, cx, cy):
    """아이템 아이콘을 (cx, cy) 가운데에 그린다. 이미지가 있으면 이미지(정수 배율), 없으면 글자 그림."""
    if item.image is None:
        draw_icon(icon_name(item), cx, cy)
        return
    img = _image_cache.get(item.image)
    if img is None:
        img = _image_cache[item.image] = load_image(item.image)
    img.draw(cx, cy, img.w * IMAGE_ICON_SCALE, img.h * IMAGE_ICON_SCALE)


class InventoryUI:
    """플레이어 인벤토리 창. is_open일 때만 그리고, 열려 있는 동안 Game이 이벤트를 이쪽으로 보낸다.

    조작: 좌클릭 드래그 = 칸 이동 / 같은 아이템 합치기 / 다른 아이템과 맞바꾸기 / 파츠를 장착 칸에 놓아 장착,
          장착 칸에서 가방으로 끌어 해제
          우클릭 = 파츠 장착·해제, 소모품 사용, 음식 먹기
          [정렬] 버튼 = 종류/희귀도 순 정렬 + 같은 아이템 합치기
    """

    def __init__(self, player, view_w, view_h):
        self.player = player
        self.view_w, self.view_h = view_w, view_h
        self.is_open = False
        self.font_title = _load_font(20)
        self.font = _load_font(14)
        self.font_small = _load_font(12)
        self.mouse = (-1, -1)          # 화면 좌표 마우스 위치
        self.drag = None               # 끌고 있는 칸: ('grid', 칸 번호) / ('equip', 슬롯) / None
        self.message, self.message_timer = '', 0.0   # 아래 줄 알림 (가방 가득 참 등)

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
        # [정렬] 버튼: 가방 머리줄 오른쪽 (칸 수 표시 왼쪽)
        sort_r = self.grid_l + grid_w - 44
        self.sort_rect = (sort_r - 44, self.body_t + 2, sort_r, self.body_t + 20)

    # ---------------- 열기 / 닫기 ----------------
    def open(self):
        self.is_open = True
        self.drag = None

    def close(self):
        self.is_open = False
        self.drag = None

    def toggle(self):
        if self.is_open:
            self.close()
        else:
            self.open()

    def notify(self, text, duration=2.0):
        """창 아래 줄에 잠깐 알림을 띄운다."""
        self.message, self.message_timer = text, duration

    def update(self, dt):
        if self.message_timer > 0:
            self.message_timer -= dt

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

    def item_at(self, where):
        """칸 위치의 아이템 정의 (없으면 None)."""
        if where is None:
            return None
        kind, key = where
        if kind == 'grid':
            stack = self.player.inventory.slots[key]
            return stack.item if stack else None
        part = self.player.gun.parts[key]
        return ITEMS[part.id] if part else None

    # ---------------- 동작 ----------------
    def equip_from_grid(self, index):
        """가방 index 칸의 파츠를 장착한다. 원래 달려 있던 파츠는 그 칸으로 들어간다 (맞바꾸기).
        (탄창을 바꿔 넘친 탄이 가방으로 돌아올 때 그 칸을 차지하지 않도록, 칸을 먼저 채운 뒤 장착한다)"""
        inv = self.player.inventory
        stack = inv.slots[index]
        if stack is None or stack.item.kind != KIND_PART:
            return False
        part = stack.item.part
        old = self.player.gun.parts[part.slot]
        inv.slots[index] = ItemStack(old.id) if old else None
        self.player.equip_part(part)
        return True

    def unequip_to_grid(self, slot, index=None):
        """slot 파츠를 떼어 가방 index 칸(None이면 첫 빈 칸)에 넣는다.
        index 칸에 같은 슬롯 파츠가 있으면 그 파츠와 맞바꿔 장착한다."""
        inv = self.player.inventory
        part = self.player.gun.parts[slot]
        if part is None:
            return False
        if index is not None and inv.slots[index] is not None:
            other = inv.slots[index].item
            if other.kind == KIND_PART and other.part.slot == slot:
                return self.equip_from_grid(index)
            index = None                        # 다른 아이템이 있으면 빈 칸으로
        if index is None:
            index = inv.first_empty()
        if index is None:
            self.notify('가방이 가득 찼습니다')
            return False
        inv.slots[index] = ItemStack(part.id)
        self.player.unequip_part(slot)
        return True

    def use_item(self, index):
        """가방 index 칸의 소모품/음식을 하나 쓴다. 아무 효과가 없으면(전부 가득 참) 쓰지 않는다."""
        inv = self.player.inventory
        stack = inv.slots[index]
        if stack is None or stack.item.kind not in USABLE_KINDS:
            return False
        item = stack.item
        gains = self.player.consume(item)
        if not gains:
            self.notify('배가 부릅니다' if item.kind == KIND_FOOD else '체력이 가득 차 있습니다')
            return False
        inv.remove_at(index, 1)
        sound.play('eat' if item.kind == KIND_FOOD else 'heal')
        verb = '먹음' if item.kind == KIND_FOOD else '사용'
        self.notify(f'{item.name} {verb}: ' + ', '.join(f'{k} +{round(v)}' for k, v in gains.items()))
        return True

    def right_click(self, where):
        """우클릭: 파츠면 장착/해제, 소모품이면 사용, 음식이면 먹기."""
        if where is None:
            return
        kind, key = where
        if kind == 'equip':
            self.unequip_to_grid(key)
            return
        item = self.item_at(where)
        if item is None:
            return
        if item.kind == KIND_PART:
            self.equip_from_grid(key)
        elif item.kind in USABLE_KINDS:
            self.use_item(key)

    def drop(self, src, dst):
        """드래그를 dst 칸에서 놓았다. 칸 밖이면 취소."""
        if dst is None or src == dst:
            return
        if src[0] == 'grid' and dst[0] == 'grid':
            self.player.inventory.move(src[1], dst[1])
        elif src[0] == 'grid' and dst[0] == 'equip':
            item = self.item_at(src)
            if item.kind == KIND_PART and item.part.slot == dst[1]:
                self.equip_from_grid(src[1])
            else:
                self.notify(f'{SLOT_NAMES[dst[1]]} 칸에는 {SLOT_NAMES[dst[1]]} 파츠만 달 수 있습니다')
        elif src[0] == 'equip' and dst[0] == 'grid':
            self.unequip_to_grid(src[1], dst[1])

    # ---------------- 이벤트 ----------------
    def handle_event(self, event):
        """창이 열려 있을 때 Game이 넘겨주는 이벤트를 처리한다."""
        if event.type not in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            return
        self.mouse = (event.x, self.view_h - 1 - event.y)
        where = self.hit_test(*self.mouse)
        if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
            if self._inside(self.sort_rect, *self.mouse):
                self.player.inventory.sort()
            elif self.item_at(where) is not None:
                self.drag = where
        elif event.type == SDL_MOUSEBUTTONUP and event.button == SDL_BUTTON_LEFT:
            if self.drag is not None:
                src, self.drag = self.drag, None
                self.drop(src, where)
        elif event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_RIGHT:
            if self.drag is None:
                self.right_click(where)

    # ---------------- 그리기 ----------------
    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def _text_right(self, font, r, y, text, color):
        if font is not None:
            font.draw(r - text_width(font, text), y, text, color)

    def draw_slot_box(self, rect, item, hover, highlight=False):
        """칸 배경/테두리. 아이템이 희귀하면 테두리를 희귀도 색으로, 마우스가 올라가거나
        끌고 있는 파츠를 놓을 수 있는 칸이면 강조색으로."""
        l, b, r, t = rect
        _fill(l, b, r, t, SLOT_HOVER_COLOR if hover else SLOT_COLOR)
        border = SLOT_BORDER
        if item is not None and item.rarity != RARITY_COMMON:
            border = RARITY_COLOR[item.rarity]
        if hover or highlight:
            border = SLOT_BORDER_HOVER
        _frame(l, b, r, t, border, 2)

    def draw_stack(self, stack, cx, cy):
        """아이템 아이콘 + 개수(2개 이상일 때)를 그린다."""
        item = stack.item
        draw_item_icon(item, cx, cy)
        if stack.count > 1:
            self._text_right(self.font_small, cx + SLOT // 2 - 4, cy - SLOT // 2 + 9, str(stack.count), TEXT_MAIN)

    def wrap(self, font, text, max_w):
        """text를 max_w px 폭에 맞게 줄바꿈한다 (공백 단위, 긴 단어는 글자 단위)."""
        if font is None:
            return [text]
        lines, cur = [], ''
        for word in text.split(' '):
            cand = f'{cur} {word}' if cur else word
            if text_width(font, cand) <= max_w:
                cur = cand
                continue
            if cur:
                lines.append(cur)
            cur = word
            while text_width(font, cur) > max_w:      # 한 단어가 너무 길면 자른다
                n = len(cur)
                while n > 1 and text_width(font, cur[:n]) > max_w:
                    n -= 1
                lines.append(cur[:n])
                cur = cur[n:]
        if cur:
            lines.append(cur)
        return lines

    def item_lines(self, item, count=1, hint=None):
        """아이템 툴팁 줄 목록 [(글자, 색, 폰트)]: 이름(희귀도 색), 종류(+개수), 설명, 조작 안내.
        파밍 창(objects/loot_panel.py)도 이 함수로 툴팁을 만든다."""
        lines = [(item.name, RARITY_COLOR[item.rarity] if item.rarity != RARITY_COMMON else TEXT_MAIN, self.font)]
        sub = KIND_NAMES[item.kind]
        if item.kind == KIND_PART:
            sub = f'{sub} - {SLOT_NAMES[item.part.slot]}'
        if count > 1:
            sub += f'   x{count}'
        lines.append((sub, TEXT_LABEL, self.font_small))
        for line in self.wrap(self.font_small, item.desc, TOOLTIP_W - 2 * TOOLTIP_PAD):
            lines.append((line, TEXT_MAIN, self.font_small))
        if hint:
            lines.append((hint, TEXT_DIM, self.font_small))
        return lines

    def tooltip_lines(self, where):
        """인벤토리 칸 툴팁 줄 목록."""
        item = self.item_at(where)
        count = self.player.inventory.slots[where[1]].count if where[0] == 'grid' else 1
        hint = None
        if where[0] == 'equip':
            hint = '우클릭: 해제'
        elif item.kind == KIND_PART:
            hint = '우클릭: 장착'
        elif item.kind == KIND_CONSUMABLE:
            hint = '우클릭: 사용'
        elif item.kind == KIND_FOOD:
            hint = '우클릭: 먹기'
        elif item.kind == KIND_VEHICLE:
            hint = '기지의 차량 옆에서 E: 장착'
        return self.item_lines(item, count, hint)

    def draw_tooltip(self, where):
        self.draw_lines(self.tooltip_lines(where), self.mouse)

    def draw_lines(self, lines, mouse):
        """툴팁 상자를 마우스 옆에 그린다 (화면 오른쪽을 넘으면 왼쪽에)."""
        h = TOOLTIP_PAD * 2 + len(lines) * TOOLTIP_LINE_H
        mx, my = mouse
        l, t = mx + 18, my - 12
        if l + TOOLTIP_W > self.view_w:
            l = mx - 18 - TOOLTIP_W
        t = max(t, h)
        _fill(l, t - h, l + TOOLTIP_W, t, TOOLTIP_COLOR)
        _frame(l, t - h, l + TOOLTIP_W, t, BORDER_COLOR, 1)
        y = t - TOOLTIP_PAD - TOOLTIP_LINE_H // 2
        for text, color, font in lines:
            self._text(font, l + TOOLTIP_PAD, y, text, color)
            y -= TOOLTIP_LINE_H

    def draw(self):
        if not self.is_open:
            return
        p, inv = self.player, self.player.inventory
        hover = self.hit_test(*self.mouse)
        drag_item = self.item_at(self.drag)
        drag_slot = drag_item.part.slot if drag_item is not None and drag_item.kind == KIND_PART else None

        _fill(0, 0, self.view_w, self.view_h, DIM_COLOR)
        _fill(self.l, self.b, self.r, self.t, PANEL_COLOR)
        _frame(self.l, self.b, self.r, self.t, BORDER_COLOR, 2)

        # 제목 줄: 이름 / 체력 / 탄약
        title_y = self.t - 20
        self._text(self.font_title, self.l + PAD, title_y, '인벤토리', TEXT_TITLE)
        self._text_right(self.font, self.r - PAD, title_y,
                         f'체력 {p.hp}/{p.max_hp}   허기 {round(p.hunger)}   탄약 {p.ammo} / {inv.count(AMMO_ID)}', TEXT_HP)
        _fill(self.l + PAD, self.t - 38, self.r - PAD, self.t - 37, BORDER_COLOR)
        head_y = self.body_t + 10
        self._text(self.font, self.equip_l, head_y, f'{p.gun.name} 파츠', TEXT_LABEL)
        self._text(self.font, self.grid_l, head_y, '가방', TEXT_LABEL)
        used = sum(1 for s in inv.slots if s is not None)
        self._text_right(self.font_small, self.grid_l + self.grid_w, head_y, f'{used}/{len(inv)}', TEXT_DIM)

        # [정렬] 버튼
        sort_hover = self._inside(self.sort_rect, *self.mouse)
        l, b, r, t = self.sort_rect
        _fill(l, b, r, t, SLOT_HOVER_COLOR if sort_hover else SLOT_COLOR)
        _frame(l, b, r, t, SLOT_BORDER_HOVER if sort_hover else SLOT_BORDER, 1)
        if self.font_small:
            self._text(self.font_small, (l + r) / 2 - text_width(self.font_small, '정렬') / 2, (b + t) / 2,
                       '정렬', TEXT_MAIN)

        # 장착 칸
        for slot in SLOTS:
            rect = self.equip_rect(slot)
            part = p.gun.parts[slot]
            item = ITEMS[part.id] if part is not None else None
            self.draw_slot_box(rect, item, hover == ('equip', slot), highlight=(drag_slot == slot))
            l, b, r, t = rect
            cx, cy = (l + r) // 2, (b + t) // 2
            self._text(self.font, r + 10, cy + 9, SLOT_NAMES[slot], TEXT_LABEL)
            if item is not None:
                if self.drag != ('equip', slot):
                    draw_item_icon(item, cx, cy)
                self._text(self.font, r + 10, cy - 10, part.name, RARITY_COLOR[part.rarity])
            else:
                self._text(self.font, r + 10, cy - 10, '비어 있음', TEXT_DIM)

        # 가방 칸
        for i, stack in enumerate(inv.slots):
            rect = self.grid_rect(i)
            self.draw_slot_box(rect, stack.item if stack else None, hover == ('grid', i))
            if stack is not None and self.drag != ('grid', i):
                l, b, r, t = rect
                self.draw_stack(stack, (l + r) // 2, (b + t) // 2)

        # 아래 줄: 조작 안내 또는 알림
        foot_y = self.b + FOOT_H // 2 + 2
        if self.message_timer > 0:
            self._text(self.font_small, self.l + PAD, foot_y, self.message, TEXT_TITLE)
        else:
            self._text(self.font_small, self.l + PAD, foot_y,
                       '드래그: 이동/장착    우클릭: 장착·해제·사용·먹기    I / ESC: 닫기', TEXT_DIM)

    def draw_overlay(self):
        """끌고 있는 아이템은 마우스 위치에, 아니면 마우스 아래 아이템 툴팁.
        파밍 창보다 위에 보이도록 Game이 draw()와 따로, 파밍 창 다음에 부른다."""
        if not self.is_open:
            return
        inv = self.player.inventory
        hover = self.hit_test(*self.mouse)
        if self.drag is not None:
            if self.drag[0] == 'grid':
                self.draw_stack(inv.slots[self.drag[1]], *self.mouse)
            else:
                draw_item_icon(self.item_at(self.drag), *self.mouse)
        elif self.item_at(hover) is not None:
            self.draw_tooltip(hover)
