import ctypes

from pico2d import draw_rectangle, load_font
import pico2d.pico2d as pico2d_core
from sdl2 import SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND, SDL_BLENDMODE_NONE
from sdl2.sdlttf import TTF_SizeUTF8

# 메인(타이틀) 화면: 배경과 제목

FONT_CANDIDATES = ('C:/Windows/Fonts/malgunbd.ttf', 'C:/Windows/Fonts/malgun.ttf',
                   'C:/Windows/Fonts/gulim.ttc', '/System/Library/Fonts/AppleSDGothicNeo.ttc')

TITLE_TEXT = 'SCRAP RUN'
SUBTITLE_TEXT = '고철을 모아 살아남아라'

BG_COLOR = (22, 19, 17)
STRIPE_COLOR = (30, 26, 23)

TEXT_TITLE = (236, 182, 70)
TEXT_SUB = (170, 160, 145)


def _load_font(size):
    """후보 폰트 중 처음 열리는 것을 반환한다. 하나도 없으면 None."""
    for path in FONT_CANDIDATES:
        try:
            return load_font(path, size)
        except (IOError, OSError):
            continue
    return None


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


class TitleScreen:
    """메인 화면 (배경과 제목)."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.font_title = _load_font(64)
        self.font_sub = _load_font(16)

    def handle_event(self, event):
        return None

    def update(self, dt):
        pass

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
        self._text_center(self.font_title, w // 2, h - 150, TITLE_TEXT, TEXT_TITLE)
        self._text_center(self.font_sub, w // 2, h - 205, SUBTITLE_TEXT, TEXT_SUB)
