from sdl2 import SDL_KEYDOWN, SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT

from objects.title_screen import (BORDER_COLOR, BUTTON_BORDER_HOVER, BUTTON_COLOR, BUTTON_HOVER_COLOR, TEXT_MAIN,
                                  TEXT_SUB, TEXT_TITLE, TEXT_DIM, Button, _fill, _frame, _load_font, text_width)

# 일시 정지 창 (게임 중 ESC). 열려 있는 동안 게임 시간(7일 시계 포함)이 멈춘다.
# [계속하기] / ESC = 닫기, [메인 화면], [게임 종료]. 오른쪽에 조작법을 보여 준다.
# UI라서 World에 넣지 않고 Game.draw에서 맨 위에 그린다. 좌표는 화면 좌표(왼쪽 아래 원점).

DIM_COLOR = (0, 0, 0, 160)
PANEL_COLOR = (22, 19, 17, 240)

CONTROLS = (
    ('WASD', '이동'),
    ('Shift', '달리기'),
    ('Space', '대시'),
    ('좌클릭', '사격'),
    ('우클릭', '조준'),
    ('R', '재장전'),
    ('E', '파밍 / 차량 부품 장착'),
    ('I', '인벤토리'),
    ('M', '소리 켜기/끄기'),
    ('F3', '총기 능력치'),
)


class PauseMenu:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.is_open = False
        self.font_title = _load_font(30)
        self.font = _load_font(18)
        self.font_small = _load_font(14)
        self.pw, self.ph = 620, 420
        self.l, self.b = w // 2 - self.pw // 2, h // 2 - self.ph // 2
        self.r, self.t = self.l + self.pw, self.b + self.ph
        bx = self.l + 150
        self.buttons = [
            (Button(bx, self.t - 130, 220, 50, '계속하기'), 'RESUME'),
            (Button(bx, self.t - 200, 220, 50, '메인 화면'), 'TITLE'),
            (Button(bx, self.t - 270, 220, 50, '게임 종료'), 'QUIT'),
        ]

    def open(self):
        self.is_open = True

    def close(self):
        self.is_open = False
        for b, _ in self.buttons:
            b.hover = False

    def handle_event(self, event):
        """버튼을 누르면 'RESUME' / 'TITLE' / 'QUIT'."""
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            x, y = event.x, self.h - 1 - event.y
            for button, result in self.buttons:
                button.hover = button.contains(x, y)
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT and button.hover:
                    return result
        return None

    def _text(self, font, x, y, text, color):
        if font is not None:
            font.draw(x, y, text, color)

    def draw(self, info=None):
        """info: 패널 아래쪽에 보여 줄 진행 상황 한 줄."""
        if not self.is_open:
            return
        _fill(0, 0, self.w, self.h, DIM_COLOR)
        _fill(self.l, self.b, self.r, self.t, PANEL_COLOR)
        _frame(self.l, self.b, self.r, self.t, BORDER_COLOR, 2)
        self._text(self.font_title, self.l + 30, self.t - 40, '일시 정지', TEXT_TITLE)
        _fill(self.l + 30, self.t - 70, self.r - 30, self.t - 69, BORDER_COLOR)
        for button, _ in self.buttons:
            _fill(button.l, button.b, button.r, button.t, BUTTON_HOVER_COLOR if button.hover else BUTTON_COLOR)
            _frame(button.l, button.b, button.r, button.t,
                   BUTTON_BORDER_HOVER if button.hover else BORDER_COLOR, 2)
            if self.font is not None:
                self.font.draw(button.cx - text_width(self.font, button.label) / 2, button.cy, button.label,
                               TEXT_MAIN)
        # 조작법
        x, y = self.l + 310, self.t - 100
        self._text(self.font, x, y, '조작법', TEXT_TITLE)
        y -= 30
        for key, desc in CONTROLS:
            self._text(self.font_small, x, y, key, TEXT_MAIN)
            self._text(self.font_small, x + 80, y, desc, TEXT_SUB)
            y -= 24
        if info:
            self._text(self.font_small, self.l + 30, self.b + 24, info, TEXT_DIM)
