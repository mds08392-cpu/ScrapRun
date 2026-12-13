from sdl2 import (SDL_KEYDOWN, SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_BUTTON_LEFT,
                  SDLK_RETURN, SDLK_KP_ENTER)

from objects.title_screen import (BORDER_COLOR, BUTTON_BORDER_HOVER, BUTTON_COLOR, BUTTON_HOVER_COLOR, TEXT_MAIN,
                                  Button, _fill, _frame, _load_font, text_width)

# 결과 화면: 플레이어가 쓰러지는 애니메이션이 끝나고 잠시 뒤, 화면이 어두워지며 결과 문구와 기록을 보여 준다.
# 다 어두워지면 [다시 시작] / [메인 화면] 버튼을 누를 수 있다 (Enter = 다시 시작).
# configure()로 제목/색/기록 줄을 바꿔 사망, 시간 초과(7일), 탈출 성공(엔딩) 화면으로 쓴다.
# UI라서 World에 넣지 않고 Game.draw에서 맨 위에 그린다.

SHOW_DELAY = 0.8        # 쓰러진 뒤 화면이 어두워지기 시작할 때까지 (초)
FADE_TIME = 1.2         # 어두워지는 데 걸리는 시간 (초)
DIM_ALPHA = 190         # 다 어두워졌을 때 덮는 색의 불투명도

DIM_COLOR = (20, 4, 4)
TEXT_DEAD = (215, 65, 60)
TEXT_SUB = (170, 160, 145)


def format_time(seconds):
    """초 -> 'm분 ss초' (1시간 이상이면 'h시간 mm분')."""
    s = int(seconds)
    if s >= 3600:
        return f'{s // 3600}시간 {s % 3600 // 60:02d}분'
    return f'{s // 60}분 {s % 60:02d}초'


class GameOverScreen:
    """Game이 플레이어 사망 후 매 프레임 update(dt, 쓰러짐 끝남 여부)를 부르면 시간이 지나 화면을 띄운다."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.font_big = _load_font(56)
        self.font = _load_font(18)
        self.timer = 0.0            # 쓰러지는 애니메이션이 끝난 뒤 지난 시간
        self.survived = 0.0         # 생존 시간 (사망 시 Game이 정해 줌)
        self.title, self.title_color, self.dim_color = '사망했습니다', TEXT_DEAD, DIM_COLOR
        self.lines = None           # 기록 줄 [(글자, 색)] (None이면 생존 시간 한 줄)
        self.font_line = _load_font(16)
        self.font_button = _load_font(22)
        cx, cy = w // 2, h // 2 - 120     # 화면 가운데(쓰러진 캐릭터)를 가리지 않게 아래쪽
        self.buttons = [
            (Button(cx - 130, cy, 220, 52, '다시 시작'), 'RESTART'),
            (Button(cx + 130, cy, 220, 52, '메인 화면'), 'TITLE'),
        ]

    def configure(self, title, title_color, lines, dim_color=DIM_COLOR):
        """결과 문구를 정한다. lines: [(글자, 색)]."""
        self.title, self.title_color, self.lines, self.dim_color = title, title_color, lines, dim_color

    @property
    def progress(self):
        """0(아직 안 보임) ~ 1(다 어두워짐)."""
        return max(0.0, min(1.0, (self.timer - SHOW_DELAY) / FADE_TIME))

    @property
    def is_shown(self):
        return self.progress > 0

    @property
    def is_ready(self):
        """다 어두워져서 버튼을 누를 수 있으면 True."""
        return self.progress >= 1.0

    def update(self, dt, death_finished):
        if death_finished:
            self.timer += dt

    def handle_event(self, event):
        """버튼을 누르면 'RESTART' / 'TITLE'을, 아니면 None을 반환한다. 다 어두워지기 전에는 무시한다."""
        if not self.is_ready:
            return None
        if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_KP_ENTER):
            return 'RESTART'
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            x, y = event.x, self.h - 1 - event.y
            for button, result in self.buttons:
                button.hover = button.contains(x, y)
                if (event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT
                        and button.hover):
                    return result
        return None

    def _text_center(self, font, cy, text, color):
        if font is not None:
            font.draw(self.w / 2 - text_width(font, text) / 2, cy, text, color)

    def draw(self):
        if not self.is_shown:
            return
        t = self.progress
        _fill(0, 0, self.w, self.h, self.dim_color + (int(DIM_ALPHA * t),))
        if t < 0.5:
            return      # 화면이 반쯤 어두워진 뒤에 글자를 띄운다
        self._text_center(self.font_big, self.h / 2 + 130, self.title, self.title_color)
        lines = self.lines or [(f'생존 시간  {format_time(self.survived)}', TEXT_SUB)]
        y = self.h / 2 + 70
        for text, color in lines:
            self._text_center(self.font_line, y, text, color)
            y -= 26
        if not self.is_ready:
            return
        for button, _ in self.buttons:
            _fill(button.l, button.b, button.r, button.t, BUTTON_HOVER_COLOR if button.hover else BUTTON_COLOR)
            _frame(button.l, button.b, button.r, button.t, BUTTON_BORDER_HOVER if button.hover else BORDER_COLOR, 3)
            if self.font_button is not None:
                self.font_button.draw(button.cx - text_width(self.font_button, button.label) / 2, button.cy,
                                      button.label, TEXT_MAIN)
        self._text_center(self.font, self.h / 2 - 180, 'Enter: 다시 시작    ESC: 종료', TEXT_SUB)
