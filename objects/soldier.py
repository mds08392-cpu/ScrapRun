import math
import random

from pico2d import load_image

from core.camera import camera
from core.state_machine import StateMachine

# 적 병사 (objects/Soldier/*.png 스프라이트)
#   시트: 한 프레임 48x48, 가로 3칸 x 세로 2~3줄 (왼쪽 위부터 오른쪽으로 순서대로)
#   방향: 아래(정면) / 위(Back) / 왼쪽(L) / 오른쪽(R) 4방향
#   상태: Idle(잠깐 서 있기) <-> Wander(집 주변 배회)
# World의 LAYER_MONSTER에 넣고 y축 정렬(sort_y = 발밑)로 그린다.

SHEET_DIR = 'objects/Soldier'
FRAME = 48
SCALE = 2
FOOT_OFFSET = 16        # 그림 중심에서 발바닥까지 (프레임 48px 중 발이 32px 줄에 있음 -> (32-24) x 2)
HIT_W, HIT_H = 20, 10   # 발밑 충돌 박스 (벽 판정)

SHEETS = {
    'idle': {'down': 'Soldier Idle.png', 'up': 'Soldier Idle Back.png',
             'left': 'Soldier Idle L.png', 'right': 'Soldier Idle R.png'},
    'walk': {'down': 'Soldier Walking.png', 'up': 'Soldier Walking Back.png',
             'left': 'Soldier Walking L.png', 'right': 'Soldier Walking R.png'},
}
ANIM = {            # 이름: (프레임 수, 초당 프레임)
    'idle': (6, 6.0),
    'walk': (6, 10.0),
}

WANDER_SPEED = 55.0         # 배회 속도 (px/초, 플레이어 걷기 200)
WANDER_RADIUS = 160.0       # 처음 위치(home)에서 이 거리 안에서만 배회
IDLE_TIME = (1.5, 3.5)      # 배회 사이에 서 있는 시간 (초, 범위 안에서 무작위)
WANDER_TIME_LIMIT = 6.0     # 목표까지 이 시간 안에 못 가면(막힘) 멈추고 쉰다
PATH_STEP = 8.0             # 직선 경로가 벽에 막히는지 이 간격(px)으로 확인

_images = {}


def sheet(name):
    """시트 이미지를 한 번만 로드해서 병사끼리 공유한다."""
    if name not in _images:
        _images[name] = load_image(f'{SHEET_DIR}/{name}')
    return _images[name]


def dir_from(dx, dy):
    """이동/조준 벡터 -> 4방향 이름."""
    if abs(dx) >= abs(dy):
        return 'right' if dx >= 0 else 'left'
    return 'up' if dy > 0 else 'down'


# ---------------------------------------------------------------
# 이벤트 판별 함수
# ---------------------------------------------------------------
def timeout(e):
    return e[0] == 'TIMEOUT'


def arrived(e):
    return e[0] == 'ARRIVED'


# ---------------------------------------------------------------
# 상태
# ---------------------------------------------------------------
class Idle:
    """제자리에 잠깐 서 있다가 TIMEOUT으로 배회를 시작한다."""

    @staticmethod
    def enter(s, e):
        s.set_anim('idle')
        s.timer = s.rand.uniform(*IDLE_TIME)

    @staticmethod
    def exit(s, e):
        pass

    @staticmethod
    def do(s):
        s.animate()
        s.timer -= s.dt
        if s.timer <= 0:
            if s.pick_wander_target():
                s.state_machine.handle_event(('TIMEOUT', None))
            else:
                s.timer = s.rand.uniform(*IDLE_TIME)

    @staticmethod
    def draw(s):
        s.draw_frame()


class Wander:
    """집 주변의 무작위 지점까지 천천히 걸어간다. 도착하거나 막히면 Idle."""

    @staticmethod
    def enter(s, e):
        s.set_anim('walk')
        s.timer = WANDER_TIME_LIMIT

    @staticmethod
    def exit(s, e):
        pass

    @staticmethod
    def do(s):
        s.animate()
        s.timer -= s.dt
        tx, ty = s.goal
        if s.move_toward(tx, ty, WANDER_SPEED) or s.timer <= 0:
            s.state_machine.handle_event(('ARRIVED', None))

    @staticmethod
    def draw(s):
        s.draw_frame()


class Soldier:
    """적 병사. (x, y)는 그림 중심, 발밑은 y - FOOT_OFFSET."""

    def __init__(self, x, y, world, tile_map, rand=None):
        self.x, self.y = x, y
        self.home = (x, y)
        self.world, self.tile_map = world, tile_map
        self.rand = rand or random.Random()
        self.dir = self.rand.choice(('down', 'left', 'right', 'up'))
        self.anim = 'idle'
        self.frame = self.rand.uniform(0, ANIM['idle'][0])   # 여럿이 똑같이 움직이지 않게
        self.dt = 0.0
        self.timer = 0.0
        self.goal = (x, y)
        self.state_machine = StateMachine(self, Idle, {
            Idle: {timeout: Wander},
            Wander: {arrived: Idle},
        })

    # ---------------- 위치 / 충돌 ----------------
    @property
    def sort_y(self):
        return self.y - FOOT_OFFSET

    def foot_box(self, x=None, y=None):
        x = self.x if x is None else x
        foot = (self.y if y is None else y) - FOOT_OFFSET
        return x - HIT_W / 2, foot, x + HIT_W / 2, foot + HIT_H

    def can_stand(self, x, y):
        if self.tile_map is None:
            return True
        return not self.tile_map.is_blocked_rect(*self.foot_box(x, y))

    def path_clear(self, tx, ty):
        """지금 위치에서 (tx, ty)까지 직선으로 걸어갈 때 벽에 막히지 않으면 True."""
        d = math.hypot(tx - self.x, ty - self.y)
        steps = max(1, int(d / PATH_STEP))
        for i in range(1, steps + 1):
            t = i / steps
            if not self.can_stand(self.x + (tx - self.x) * t, self.y + (ty - self.y) * t):
                return False
        return True

    def pick_wander_target(self):
        """집 주변에서 직선으로 갈 수 있는 지점을 골라 goal에 넣는다. 못 찾으면 False."""
        hx, hy = self.home
        for _ in range(12):
            ang = self.rand.uniform(0, 2 * math.pi)
            dist = self.rand.uniform(WANDER_RADIUS * 0.3, WANDER_RADIUS)
            tx, ty = hx + math.cos(ang) * dist, hy + math.sin(ang) * dist
            if math.hypot(tx - self.x, ty - self.y) > 24 and self.path_clear(tx, ty):
                self.goal = (tx, ty)
                return True
        return False

    def move_toward(self, tx, ty, speed):
        """(tx, ty)로 speed만큼 이동하고 바라보는 방향을 바꾼다. 도착하면 True.
        벽에 막힌 축은 움직이지 않는다 (벽을 따라 미끄러짐)."""
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        step = speed * self.dt
        if d <= max(step, 1.0):
            if self.can_stand(tx, ty):
                self.x, self.y = tx, ty
            return True
        ux, uy = dx / d, dy / d
        self.dir = dir_from(ux, uy)
        nx, ny = self.x + ux * step, self.y + uy * step
        if self.can_stand(nx, self.y):
            self.x = nx
        if self.can_stand(self.x, ny):
            self.y = ny
        return False

    # ---------------- 애니메이션 ----------------
    def set_anim(self, name):
        if self.anim != name:
            self.anim = name
            self.frame = 0.0

    def animate(self, loop=True):
        """현재 애니메이션 프레임을 진행한다. loop=False면 마지막 프레임에서 멈추고 True를 반환한다."""
        count, fps = ANIM[self.anim]
        self.frame += fps * self.dt
        if loop:
            self.frame %= count
            return False
        if self.frame >= count - 1:
            self.frame = count - 1
            return True
        return False

    def draw_frame(self, name=None, index=None):
        """시트 name의 index번째 프레임을 그린다 (기본: 현재 애니메이션/방향/프레임)."""
        name = name or SHEETS[self.anim][self.dir]
        index = int(self.frame) if index is None else index
        img = sheet(name)
        col, row = index % 3, index // 3
        bottom = img.h - (row + 1) * FRAME
        img.clip_draw(col * FRAME, bottom, FRAME, FRAME,
                      self.x - camera.x, self.y - camera.y, FRAME * SCALE, FRAME * SCALE)

    # ---------------- 갱신 / 그리기 ----------------
    def update(self, dt):
        self.dt = dt
        self.state_machine.update()

    def draw(self):
        self.state_machine.draw()
