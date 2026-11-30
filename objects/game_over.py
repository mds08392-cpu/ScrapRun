from objects.title_screen import _fill, _load_font, text_width

# 게임 오버 화면: 플레이어가 쓰러지는 애니메이션이 끝나고 잠시 뒤, 화면이 어두워지며 사망 문구와 생존 시간을 보여 준다.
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

    @property
    def progress(self):
        """0(아직 안 보임) ~ 1(다 어두워짐)."""
        return max(0.0, min(1.0, (self.timer - SHOW_DELAY) / FADE_TIME))

    @property
    def is_shown(self):
        return self.progress > 0

    def update(self, dt, death_finished):
        if death_finished:
            self.timer += dt

    def _text_center(self, font, cy, text, color):
        if font is not None:
            font.draw(self.w / 2 - text_width(font, text) / 2, cy, text, color)

    def draw(self):
        if not self.is_shown:
            return
        t = self.progress
        _fill(0, 0, self.w, self.h, DIM_COLOR + (int(DIM_ALPHA * t),))
        if t < 0.5:
            return      # 화면이 반쯤 어두워진 뒤에 글자를 띄운다
        self._text_center(self.font_big, self.h / 2 + 90, '사망했습니다', TEXT_DEAD)
        self._text_center(self.font, self.h / 2 + 35, f'생존 시간  {format_time(self.survived)}', TEXT_SUB)
