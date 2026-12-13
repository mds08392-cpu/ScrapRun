import json

from pico2d import load_image
from sdl2 import (SDL_KEYDOWN, SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT,
                  SDLK_1, SDLK_2, SDLK_3, SDLK_KP_1, SDLK_KP_2, SDLK_KP_3)

from objects.title_screen import (BORDER_COLOR, BUTTON_BORDER_HOVER, BUTTON_COLOR, BUTTON_HOVER_COLOR,
                                  TEXT_DIM, TEXT_MAIN, TEXT_SUB, TEXT_TITLE, Button, _fill, _frame, _load_font,
                                  text_width)

# 지역 이동 창: default 맵 도로 끝(출구)에 가면 열려서 이동할 맵을 카드로 고른다.
#   카드 = 미리보기 이미지(tools/make_map_thumbnails.py로 만든 것) + 이름 + 설명 + 파밍 지점 수
#   카드 클릭 또는 1~3 키 = 선택, [취소] 또는 ESC = 닫기
# UI라서 World에 넣지 않고 Game.draw에서 맨 위에 그린다. 좌표는 화면 좌표(왼쪽 아래 원점).

THUMB_DIR = 'resources/images/ui/maps'
THUMB_SIZE = 192

CARD_W, CARD_H = 228, 334
CARD_GAP = 22
PAD = 26
HEAD_H = 84             # 제목 + 안내 줄
FOOT_H = 78             # [취소] 버튼 + 조작 안내

DIM_COLOR = (0, 0, 0, 150)
PANEL_COLOR = (22, 19, 17, 240)
CARD_COLOR = (34, 30, 27)
CARD_HOVER_COLOR = (50, 43, 36)
CARD_BORDER = (70, 62, 54)
THUMB_BORDER = (12, 10, 9)
KEY_BG = (58, 48, 38)
BADGE_COLOR = (240, 196, 80)

SELECT_KEYS = {SDLK_1: 0, SDLK_2: 1, SDLK_3: 2, SDLK_KP_1: 0, SDLK_KP_2: 1, SDLK_KP_3: 2}


def farming_cells(map_path):
    """맵 JSON의 farming* 레이어에서 칠해진 칸 [(열, 행)] (행은 위에서부터, TileMap.farming_spots와 같은 칸)."""
    with open(map_path, encoding='utf-8') as f:
        data = json.load(f)
    cols = data['width']
    cells = []
    stack = list(data['layers'])
    while stack:
        layer = stack.pop()
        if layer.get('type') == 'group':
            stack.extend(layer.get('layers', []))
        elif layer.get('type') == 'tilelayer' and layer['name'].startswith('farming'):
            cells += [(i % cols, i // cols) for i, gid in enumerate(layer.get('data', [])) if gid]
    return sorted(set(cells))


def count_farming_spots(map_path):
    """맵의 파밍 지점 수 (카드에 '파밍 지점 n곳'으로 표시)."""
    return len(farming_cells(map_path))


class MapChoice:
    """카드 하나: 맵 이름(MAPS 키), 화면 이름, 설명 줄 목록, 미리보기, 파밍 지점 수."""

    def __init__(self, key, map_path, title, desc):
        self.key, self.title, self.desc = key, title, desc
        try:
            self.thumb = load_image(f'{THUMB_DIR}/{key}.png')
        except (IOError, OSError):
            self.thumb = None
        self.spots = count_farming_spots(map_path)
        self.badge = None           # 카드 아래쪽 강조 글자 (오늘의 차량 부품 신호 등, Game이 정한다)
        self.rect = (0, 0, 0, 0)    # 화면 위치 (l, b, r, t), MapSelectUI가 정한다


class MapSelectUI:
    """open()으로 열고, handle_event()가 고른 MapChoice / 'CANCEL' / None을 반환한다."""

    def __init__(self, view_w, view_h, choices):
        self.view_w, self.view_h = view_w, view_h
        self.choices = choices
        self.is_open = False
        self.hover = None                   # 마우스가 올라간 카드 번호
        self.font_title = _load_font(26)
        self.font_name = _load_font(22)
        self.font = _load_font(15)
        self.font_small = _load_font(13)

        n = len(choices)
        self.w = PAD * 2 + n * CARD_W + (n - 1) * CARD_GAP
        self.h = HEAD_H + CARD_H + FOOT_H
        self.l = (view_w - self.w) // 2
        self.b = (view_h - self.h) // 2
        self.r, self.t = self.l + self.w, self.b + self.h
        card_t = self.t - HEAD_H
        for i, choice in enumerate(choices):
            l = self.l + PAD + i * (CARD_W + CARD_GAP)
            choice.rect = (l, card_t - CARD_H, l + CARD_W, card_t)
        self.cancel = Button(view_w // 2, self.b + FOOT_H // 2 + 8, 160, 40, '취소')

    def open(self):
        self.is_open = True
        self.hover = None
        self.cancel.hover = False

    def close(self):
        self.is_open = False

    @staticmethod
    def _inside(rect, x, y):
        l, b, r, t = rect
        return l <= x < r and b <= y < t

    def card_at(self, x, y):
        for i, choice in enumerate(self.choices):
            if self._inside(choice.rect, x, y):
                return i
        return None

    def handle_event(self, event):
        if not self.is_open:
            return None
        if event.type == SDL_KEYDOWN and event.key in SELECT_KEYS:
            i = SELECT_KEYS[event.key]
            return self.choices[i] if i < len(self.choices) else None
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            x, y = event.x, self.view_h - 1 - event.y
            self.hover = self.card_at(x, y)
            self.cancel.hover = self.cancel.contains(x, y)
            if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                if self.hover is not None:
                    return self.choices[self.hover]
                if self.cancel.hover:
                    return 'CANCEL'
        return None

    # ---------------- 그리기 ----------------
    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def _text_center(self, font, cx, y, text, color):
        if font is not None:
            font.draw(cx - text_width(font, text) / 2, y, text, color)

    def draw_card(self, i, choice):
        hover = i == self.hover
        l, b, r, t = choice.rect
        cx = (l + r) / 2
        _fill(l, b, r, t, CARD_HOVER_COLOR if hover else CARD_COLOR)
        _frame(l, b, r, t, BUTTON_BORDER_HOVER if hover else CARD_BORDER, 3 if hover else 2)

        # 미리보기
        th_t = t - (CARD_W - THUMB_SIZE) // 2
        th_l = l + (CARD_W - THUMB_SIZE) // 2
        _fill(th_l - 3, th_t - THUMB_SIZE - 3, th_l + THUMB_SIZE + 3, th_t + 3, THUMB_BORDER)
        if choice.thumb is not None:
            choice.thumb.draw(th_l + THUMB_SIZE / 2, th_t - THUMB_SIZE / 2, THUMB_SIZE, THUMB_SIZE)

        # 번호 키 표시 (미리보기 왼쪽 위)
        kl, kt = th_l + 6, th_t - 6
        _fill(kl, kt - 24, kl + 24, kt, KEY_BG)
        _frame(kl, kt - 24, kl + 24, kt, BUTTON_BORDER_HOVER if hover else BORDER_COLOR, 1)
        self._text_center(self.font, kl + 12, kt - 12, str(i + 1), TEXT_TITLE)

        # 이름 / 설명 / 파밍 지점 수
        y = th_t - THUMB_SIZE - 26
        self._text_center(self.font_name, cx, y, choice.title, TEXT_TITLE if hover else TEXT_MAIN)
        y -= 30
        for line in choice.desc:
            self._text_center(self.font_small, cx, y, line, TEXT_SUB)
            y -= 18
        if choice.badge:
            self._text_center(self.font_small, cx, b + 35, choice.badge, BADGE_COLOR)
        self._text_center(self.font_small, cx, b + 16, f'파밍 지점 {choice.spots}곳', TEXT_DIM)

    def draw(self):
        if not self.is_open:
            return
        _fill(0, 0, self.view_w, self.view_h, DIM_COLOR)
        _fill(self.l, self.b, self.r, self.t, PANEL_COLOR)
        _frame(self.l, self.b, self.r, self.t, BORDER_COLOR, 2)

        self._text(self.font_title, self.l + PAD, self.t - 30, '지역 이동', TEXT_TITLE)
        self._text(self.font, self.l + PAD, self.t - 62, '도로 끝에 도착했습니다. 이동할 지역을 고르세요.', TEXT_SUB)
        _fill(self.l + PAD, self.t - HEAD_H + 10, self.r - PAD, self.t - HEAD_H + 11, BORDER_COLOR)

        for i, choice in enumerate(self.choices):
            self.draw_card(i, choice)

        c = self.cancel
        _fill(c.l, c.b, c.r, c.t, BUTTON_HOVER_COLOR if c.hover else BUTTON_COLOR)
        _frame(c.l, c.b, c.r, c.t, BUTTON_BORDER_HOVER if c.hover else BORDER_COLOR, 2)
        self._text_center(self.font, c.cx, c.cy, c.label, TEXT_MAIN)
        self._text_center(self.font_small, self.view_w / 2, self.b + 14, '클릭 / 1~3: 이동    ESC: 취소', TEXT_DIM)
