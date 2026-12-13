import ctypes

from pico2d import draw_rectangle, load_font
import pico2d.pico2d as pico2d_core
from sdl2 import (SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND, SDL_BLENDMODE_NONE,
                  SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT,
                  SDL_KEYDOWN, SDLK_RETURN, SDLK_KP_ENTER)
from sdl2.sdlttf import TTF_SizeUTF8

# 메인(타이틀) 화면: 제목, [게임 시작] 버튼, 목표와 조작법 패널

FONT_CANDIDATES = ('C:/Windows/Fonts/malgunbd.ttf', 'C:/Windows/Fonts/malgun.ttf',
                   'C:/Windows/Fonts/gulim.ttc', '/System/Library/Fonts/AppleSDGothicNeo.ttc')

TITLE_TEXT = 'SCRAP RUN'
SUBTITLE_TEXT = '7일 안에 차를 고쳐 이 마을을 탈출하라'
GOAL_LINES = (
    '매일 아침 무전으로 차량 부품 하나의 위치가 잡힌다.',
    '파밍 지역(빅팜 / 공장 / 항구)에서 부품과 물자를 챙기고,',
    '초록 탈출 지점에서 버텨 기지로 돌아와 차량에 달자.',
    '부품 5개를 모두 달고 시동을 걸면 탈출 성공.',
)
CONTROL_LINES = (
    ('WASD 이동', 'Shift 달리기', 'Space 대시'),
    ('좌클릭 사격', '우클릭 조준', 'R 재장전'),
    ('E 파밍 / 장착', 'I 인벤토리', 'ESC 일시 정지'),
)

BG_COLOR = (22, 19, 17)
STRIPE_COLOR = (30, 26, 23)
PANEL_COLOR = (16, 13, 11, 200)
BORDER_COLOR = (92, 80, 66)
BUTTON_COLOR = (58, 48, 38)
BUTTON_HOVER_COLOR = (96, 74, 40)
BUTTON_BORDER_HOVER = (236, 182, 70)
SLOT_COLOR = (34, 30, 27)
SLOT_HOVER_COLOR = (44, 39, 35)

TEXT_TITLE = (236, 182, 70)
TEXT_SUB = (170, 160, 145)
TEXT_MAIN = (235, 235, 235)
TEXT_DIM = (110, 104, 96)


def _load_font(size):
    """후보 폰트 중 처음 열리는 것을 반환한다. 하나도 없으면 None."""
    for path in FONT_CANDIDATES:
        try:
            return load_font(path, size)
        except (IOError, OSError):
            continue
    return None


class Button:
    """화면 좌표(왼쪽 아래 원점) 사각형 버튼. enabled가 False면 눌리지 않는다."""

    def __init__(self, cx, cy, w, h, label, enabled=True):
        self.l, self.b = cx - w // 2, cy - h // 2
        self.r, self.t = self.l + w, self.b + h
        self.cx, self.cy = cx, cy
        self.label = label
        self.enabled = enabled
        self.hover = False

    def contains(self, x, y):
        return self.l <= x < self.r and self.b <= y < self.t


def text_width(font, text):
    """글자열을 그렸을 때의 폭(px)."""
    w, h = ctypes.c_int(0), ctypes.c_int(0)
    TTF_SizeUTF8(font.font, text.encode('utf-8'), ctypes.byref(w), ctypes.byref(h))
    return w.value


def _fill(l, b, r, t, color):
    if len(color) == 4:
        SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_BLEND)
        draw_rectangle(l, b, r - 1, t - 1, *color, True)
        SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_NONE)
    else:
        draw_rectangle(l, b, r - 1, t - 1, *color, 255, True)


def _frame(l, b, r, t, color, thick=2):
    _fill(l, b, r, b + thick, color)
    _fill(l, t - thick, r, t, color)
    _fill(l, b, l + thick, t, color)
    _fill(r - thick, b, r, t, color)


class TitleScreen:
    """메인 화면. handle_event가 'START'를 반환하면 main이 게임을 시작한다."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.font_title = _load_font(64)
        self.font_sub = _load_font(16)
        self.font_button = _load_font(24)
        self.font_text = _load_font(15)
        self.time = 0.0

        cx = w // 2
        self.start_button = Button(cx, h // 2 + 50, 280, 56, '게임 시작')
        self.panel_w = 560
        self.panel_t = h // 2 - 4
        self.panel_b = self.panel_t - 250

    def handle_event(self, event):
        """이벤트를 처리하고 선택 결과('START' / None)를 반환한다."""
        if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_KP_ENTER):
            return 'START'
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            x, y = event.x, self.h - 1 - event.y
            self.start_button.hover = self.start_button.contains(x, y)
            if (event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT
                    and self.start_button.contains(x, y)):
                return 'START'
        return None

    def update(self, dt):
        self.time += dt

    @staticmethod
    def _text_center(font, cx, cy, text, color):
        """글자열을 (cx, cy) 가운데에 그린다."""
        if font is None:
            return
        font.draw(cx - text_width(font, text) / 2, cy, text, color)

    def draw(self):
        w, h = self.w, self.h
        _fill(0, 0, w, h, BG_COLOR)
        for y in range(0, h, 8):    # 가로 줄무늬 배경
            _fill(0, y, w, y + 4, STRIPE_COLOR)

        # 제목
        self._text_center(self.font_title, w // 2, h - 140, TITLE_TEXT, TEXT_TITLE)
        self._text_center(self.font_sub, w // 2, h - 195, SUBTITLE_TEXT, TEXT_SUB)

        # 게임 시작 버튼
        btn = self.start_button
        _fill(btn.l, btn.b, btn.r, btn.t, BUTTON_HOVER_COLOR if btn.hover else BUTTON_COLOR)
        _frame(btn.l, btn.b, btn.r, btn.t, BUTTON_BORDER_HOVER if btn.hover else BORDER_COLOR, 3)
        self._text_center(self.font_button, btn.cx, btn.cy, btn.label, TEXT_MAIN)

        # 목표 / 조작법 패널
        pl, pr = w // 2 - self.panel_w // 2, w // 2 + self.panel_w // 2
        _fill(pl, self.panel_b, pr, self.panel_t, PANEL_COLOR)
        _frame(pl, self.panel_b, pr, self.panel_t, BORDER_COLOR)
        y = self.panel_t - 22
        self._text_center(self.font_text, w // 2, y, '목표', TEXT_TITLE)
        y -= 26
        for line in GOAL_LINES:
            self._text_center(self.font_text, w // 2, y, line, TEXT_MAIN)
            y -= 22
        y -= 8
        _fill(pl + 20, y + 8, pr - 20, y + 9, BORDER_COLOR)
        y -= 14
        self._text_center(self.font_text, w // 2, y, '조작법', TEXT_TITLE)
        y -= 24
        col_w = (self.panel_w - 40) / 3
        for row in CONTROL_LINES:
            for i, text in enumerate(row):
                self._text_center(self.font_text, pl + 20 + col_w * (i + 0.5), y, text, TEXT_SUB)
            y -= 20

        self._text_center(self.font_sub, w // 2, 30, 'Enter / 클릭: 게임 시작    ESC: 종료', TEXT_DIM)
