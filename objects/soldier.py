import math
import random

from pico2d import load_image

from core import sound
from core.camera import camera
from core.state_machine import StateMachine
from core.world import World
from objects.bullet import BULLET_HEIGHT, spawn_shot
from objects.title_screen import _fill

# 적 병사 (objects/Soldier/*.png 스프라이트)
#   시트: 한 프레임 48x48, 가로 3칸 x 세로 2~3줄 (왼쪽 위부터 오른쪽으로 순서대로)
#   방향: 아래(정면) / 위(Back) / 왼쪽(L) / 오른쪽(R) 4방향
#   상태: Idle(잠깐 서 있기) <-> Wander(집 주변 배회)
#         -> 플레이어가 시야에 들어오면 Combat(잠깐 반응한 뒤 점사, 멀면 다가감)
#         -> 놓치면 Search(마지막으로 본 곳으로 가서 둘러봄) -> 다시 Idle
#         플레이어 총알에 맞으면 하얗게 번쩍이고 바로 Combat, 체력이 0이면 Dead (쓰러진 채 남음)
# World의 LAYER_MONSTER에 넣고 y축 정렬(sort_y = 발밑)로 그린다.

SHEET_DIR = 'objects/Soldier'
FRAME = 48
SCALE = 2
FOOT_OFFSET = 16        # 그림 중심에서 발바닥까지 (프레임 48px 중 발이 32px 줄에 있음 -> (32-24) x 2)
HIT_W, HIT_H = 20, 10   # 발밑 충돌 박스 (벽 판정)
PLAYER_FOOT = 26        # 플레이어 중심(y)에서 발바닥까지 (objects/player.py HIT_FOOT_OFFSET)

SHEETS = {
    'idle': {'down': 'Soldier Idle.png', 'up': 'Soldier Idle Back.png',
             'left': 'Soldier Idle L.png', 'right': 'Soldier Idle R.png'},
    'walk': {'down': 'Soldier Walking.png', 'up': 'Soldier Walking Back.png',
             'left': 'Soldier Walking L.png', 'right': 'Soldier Walking R.png'},
    'fire': {'down': 'Soldier Fire.png', 'up': 'Soldier Fire Back.png',     # 총구 화염이 그림에 들어 있음
             'left': 'Soldier Fire L.png', 'right': 'Soldier Fire R.png'},
}
ANIM = {            # 이름: (프레임 수, 초당 프레임)
    'idle': (6, 6.0),
    'walk': (6, 10.0),
    'fire': (5, 25.0),      # 한 발에 0.2초. 2번 프레임부터 총구 화염
    'death': (8, 10.0),     # Soldier Death.png (3x3, 8프레임). 1번 프레임은 하얀 실루엣
}
DEATH_SHEET = 'Soldier Death.png'
HIT_FLASH_FRAME = 1         # 사망 시트의 하얀 실루엣 프레임 -> 피격 번쩍임에 쓴다
HIT_FLASH_TIME = 0.07       # 맞았을 때 하얗게 보이는 시간 (초)

MAX_HP = 60                 # 플레이어 기본 총(데미지 20)으로 3발
BODY_HALF_W = 14            # 총알 피격 판정: 몸통 반폭 (px)
BODY_TOP = 28               # 총알 피격 판정: 중심(y)에서 몸통 위쪽까지 (아래쪽은 발바닥)
HIT_REACTION = 0.3          # 배회 중 총에 맞으면 이 시간 뒤 바로 반격 (발견보다 빠름)
FIRE_FLASH_FRAME = 2        # 이 프레임(총구 화염이 보이기 시작)에 총알이 나간다

WANDER_SPEED = 55.0         # 배회 속도 (px/초, 플레이어 걷기 200)
WANDER_RADIUS = 160.0       # 처음 위치(home)에서 이 거리 안에서만 배회
IDLE_TIME = (1.5, 3.5)      # 배회 사이에 서 있는 시간 (초, 범위 안에서 무작위)
WANDER_TIME_LIMIT = 6.0     # 목표까지 이 시간 안에 못 가면(막힘) 멈추고 쉰다
PATH_STEP = 8.0             # 직선 경로가 벽에 막히는지 이 간격(px)으로 확인

# ---- 전투 (난이도) ----
SIGHT_RANGE = 300.0         # 이 거리 안에서 벽에 가리지 않으면 플레이어를 발견 (화면 반폭 480보다 짧음)
FIRE_RANGE = 230.0          # 이보다 멀면 다가가고, 가까우면 서서 쏜다
CHASE_SPEED = 85.0          # 추격 속도 (플레이어 걷기 200보다 느려서 도망칠 수 있다)
REACTION_TIME = 0.6         # 발견하고 첫 사격까지 ('!' 표시, 숨거나 먼저 쏠 틈)
BURST = 3                   # 한 번에 쏘는 발 수 (점사)
SHOT_INTERVAL = 0.2         # 점사 안에서 발 사이 간격 (사격 애니메이션 한 번 = 0.2초)
BURST_COOLDOWN = (1.2, 1.8) # 점사 사이 쉬는 시간 (초, 범위 안에서 무작위)
SPREAD_DEG = 7.0            # 조준 오차 (도, 좌우 이 범위 안 무작위) -> 멀수록 빗나감
BULLET_DAMAGE = 6           # 한 발 피해 (플레이어 체력 100)
BULLET_SPEED = 480.0        # 플레이어 총알(900)보다 느려서 보고 피할 수 있다
BULLET_RANGE = 420.0
LOSE_TIME = 2.5             # 플레이어가 이 시간 동안 안 보이면 놓침 -> Search
SEARCH_TIME = 4.0           # 마지막으로 본 곳에서 둘러보는 시간
LOOK_INTERVAL = 0.2         # 시야 검사 간격 (매 프레임 하지 않음)
SIGHT_STEP = 8.0            # 시야 직선 검사 간격 (px)

# 방향별 총구 위치 (총알 높이 기준, 그림 중심에서의 화면 px. 그림의 총구 화염 자리)
MUZZLE_OFFSET = {'right': (30, -4), 'left': (-30, -4), 'down': (0, -8), 'up': (2, 8)}
ALERT_COLOR = (250, 210, 60)
ALERT_OUTLINE = (30, 20, 10)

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


def spotted(e):
    return e[0] == 'SPOT'


def lost(e):
    return e[0] == 'LOST'


def calm(e):
    return e[0] == 'CALM'


def hurt(e):
    return e[0] == 'HIT'


def died(e):
    return e[0] == 'DIE'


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
        if s.look_for_target():
            return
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
        if s.look_for_target():
            return
        s.timer -= s.dt
        tx, ty = s.goal
        if s.move_toward(tx, ty, WANDER_SPEED) or s.timer <= 0:
            s.state_machine.handle_event(('ARRIVED', None))

    @staticmethod
    def draw(s):
        s.draw_frame()


class Combat:
    """플레이어를 보고 쏜다. 처음 REACTION_TIME 동안은 '!'만 띄우고 쏘지 않는다.
    멀면(FIRE_RANGE 밖) 다가가고, 가까우면 서서 BURST발씩 점사한다.
    안 보이면 마지막으로 본 곳으로 가다가 LOSE_TIME이 지나면 LOST -> Search."""

    @staticmethod
    def enter(s, e):
        if e[0] == 'SPOT':
            s.reaction = REACTION_TIME
        elif e[0] == 'HIT':
            s.reaction = HIT_REACTION
        s.lost_timer = 0.0
        s.shots_left, s.shot_timer = BURST, 0.0
        s.set_anim('idle')

    @staticmethod
    def exit(s, e):
        s.firing = False
        s.reaction = 0.0

    @staticmethod
    def do(s):
        t = s.target
        if t is None or t.dead:
            s.state_machine.handle_event(('CALM', None))
            return
        if s.firing:                      # 사격 애니메이션 중에는 서서 쏜다
            s.update_fire()
            return
        sees = s.can_see(t)
        if sees:
            s.remember(t)
            s.lost_timer = 0.0
            s.face(t.x - s.x, t.y - s.y)
        else:
            s.lost_timer += s.dt
            if s.lost_timer >= LOSE_TIME:
                s.state_machine.handle_event(('LOST', None))
                return

        s.reaction = max(0.0, s.reaction - s.dt)
        s.shot_timer = max(0.0, s.shot_timer - s.dt)
        if sees and s.distance_to(t) <= FIRE_RANGE:
            s.set_anim('idle')
            s.animate()
            if s.reaction <= 0 and s.shot_timer <= 0:
                s.start_fire()
        else:                             # 멀거나 안 보이면 (마지막으로 본 곳으로) 다가간다
            s.set_anim('walk')
            s.animate()
            facing = s.dir
            gx, gy = s.last_seen
            s.move_toward(gx, gy, CHASE_SPEED)
            if sees:
                s.dir = facing            # 걸으면서도 플레이어 쪽을 본다

    @staticmethod
    def draw(s):
        s.draw_frame()
        if s.reaction > 0:
            s.draw_alert()


class Search:
    """마지막으로 플레이어를 본 곳까지 가서 SEARCH_TIME 동안 두리번거린다. 다시 보이면 Combat."""

    @staticmethod
    def enter(s, e):
        s.set_anim('walk')
        s.timer = SEARCH_TIME
        s.look_turn = 0.0

    @staticmethod
    def exit(s, e):
        s.home = (s.x, s.y)               # 이 근처를 새 배회 구역으로 삼는다

    @staticmethod
    def do(s):
        s.animate()
        if s.look_for_target():
            return
        if s.anim == 'walk':
            gx, gy = s.last_seen
            s.timer -= s.dt
            if s.move_toward(gx, gy, WANDER_SPEED * 1.3) or s.timer <= 0:
                s.set_anim('idle')
                s.timer = SEARCH_TIME
            return
        s.timer -= s.dt
        s.look_turn -= s.dt
        if s.look_turn <= 0:              # 두리번거리기
            s.dir = s.rand.choice(('down', 'left', 'right', 'up'))
            s.look_turn = 0.8
        if s.timer <= 0:
            s.state_machine.handle_event(('CALM', None))

    @staticmethod
    def draw(s):
        s.draw_frame()


class Dead:
    """쓰러지는 애니메이션 후 마지막 프레임(쓰러진 자세)으로 남는다. 나가는 전이 없음."""

    @staticmethod
    def enter(s, e):
        s.firing = False
        s.reaction = 0.0
        s.anim, s.frame = 'death', 0.0

    @staticmethod
    def exit(s, e):
        pass

    @staticmethod
    def do(s):
        s.animate(loop=False)

    @staticmethod
    def draw(s):
        s.draw_frame(DEATH_SHEET)


class Soldier:
    """적 병사. (x, y)는 그림 중심, 발밑은 y - FOOT_OFFSET. target(플레이어)을 발견하면 쏜다."""

    def __init__(self, x, y, world, tile_map, target=None, rand=None):
        self.x, self.y = x, y
        self.home = (x, y)
        self.world, self.tile_map = world, tile_map
        self.target = target
        self.rand = rand or random.Random()
        self.dir = self.rand.choice(('down', 'left', 'right', 'up'))
        self.anim = 'idle'
        self.frame = self.rand.uniform(0, ANIM['idle'][0])   # 여럿이 똑같이 움직이지 않게
        self.dt = 0.0
        self.timer = 0.0
        self.goal = (x, y)
        self.last_seen = (x, y)           # 플레이어를 마지막으로 본 곳 (병사 중심 좌표로 바꿔 둠)
        self.alerted = False              # 플레이어를 한 번이라도 발견했는지 (발견 효과음용)
        self.reaction = 0.0               # 남은 반응 시간 ('!' 표시)
        self.lost_timer = 0.0
        self.look_timer = self.rand.uniform(0, LOOK_INTERVAL)
        self.look_turn = 0.0
        self.shots_left, self.shot_timer = BURST, 0.0
        self.firing, self.shot_spawned = False, False
        self.hp = MAX_HP
        self.dead = False
        self.hit_flash = 0.0
        self.state_machine = StateMachine(self, Idle, {
            Idle: {timeout: Wander, spotted: Combat, hurt: Combat, died: Dead},
            Wander: {arrived: Idle, spotted: Combat, hurt: Combat, died: Dead},
            Combat: {lost: Search, calm: Idle, died: Dead},
            Search: {spotted: Combat, calm: Idle, hurt: Combat, died: Dead},
            Dead: {},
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

    # ---------------- 피격 / 사망 ----------------
    def hit_test(self, x, y):
        """총알 위치 (x, y)가 몸통에 들어오면 True (쓰러진 병사는 맞지 않는다)."""
        if self.dead:
            return False
        return abs(x - self.x) <= BODY_HALF_W and self.y - FOOT_OFFSET <= y <= self.y + BODY_TOP

    def take_hit(self, damage, vx=0.0, vy=0.0):
        """플레이어 총알에 맞음: 하얗게 번쩍이고, 쏜 쪽(플레이어)을 알아채 반격한다. 체력이 0이면 사망."""
        if self.dead:
            return
        self.hp -= damage
        self.hit_flash = HIT_FLASH_TIME
        sound.play_at('hit', self.x, self.y)
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            sound.play_at('enemy_death', self.x, self.y)
            self.state_machine.handle_event(('DIE', None))
            return
        if self.target is not None:
            self.remember(self.target)
            self.face(-vx, -vy)               # 총알이 날아온 쪽을 본다
        self.state_machine.handle_event(('HIT', None))

    @property
    def death_finished(self):
        return self.dead and self.frame >= ANIM['death'][0] - 1

    # ---------------- 시야 / 사격 ----------------
    def distance_to(self, t):
        """발밑끼리 거리."""
        return math.hypot(t.x - self.x, (t.y - PLAYER_FOOT) - (self.y - FOOT_OFFSET))

    def can_see(self, t):
        """t(플레이어)가 SIGHT_RANGE 안에 있고 사이에 벽이 없으면 True (발밑 높이로 직선 검사)."""
        if t is None or t.dead:
            return False
        sx, sy = self.x, self.y - FOOT_OFFSET
        tx, ty = t.x, t.y - PLAYER_FOOT
        d = math.hypot(tx - sx, ty - sy)
        if d > SIGHT_RANGE:
            return False
        if self.tile_map is None:
            return True
        steps = max(1, int(d / SIGHT_STEP))
        for i in range(1, steps):
            x, y = sx + (tx - sx) * i / steps, sy + (ty - sy) * i / steps
            if self.tile_map.is_blocked_rect(x - 1, y - 1, x + 1, y + 1):
                return False
        return True

    def remember(self, t):
        """플레이어가 서 있는 곳을 병사 중심 좌표로 기억한다 (발밑끼리 맞춤)."""
        self.last_seen = (t.x, t.y - PLAYER_FOOT + FOOT_OFFSET)

    def look_for_target(self):
        """LOOK_INTERVAL마다 시야를 검사해 플레이어가 보이면 SPOT 이벤트를 보내고 True."""
        self.look_timer -= self.dt
        if self.look_timer > 0:
            return False
        self.look_timer = LOOK_INTERVAL
        if self.can_see(self.target):
            if not self.alerted:
                self.alerted = True
                sound.play_at('alert', self.x, self.y)    # 처음 발견했을 때만 삑
            self.remember(self.target)
            self.face(self.target.x - self.x, self.target.y - self.y)
            self.state_machine.handle_event(('SPOT', None))
            return True
        return False

    def face(self, dx, dy):
        self.dir = dir_from(dx, dy)

    def muzzle(self):
        """지금 방향의 총구 위치 (총알 높이 기준 월드 좌표)."""
        ox, oy = MUZZLE_OFFSET[self.dir]
        return self.x + ox, self.y - FOOT_OFFSET + BULLET_HEIGHT + oy

    def start_fire(self):
        """한 발 사격 애니메이션을 시작한다 (총알은 총구 화염 프레임에 나간다)."""
        self.firing, self.shot_spawned = True, False
        self.anim, self.frame = 'fire', 0.0

    def update_fire(self):
        done = self.animate(loop=False)
        if not self.shot_spawned and self.frame >= FIRE_FLASH_FRAME:
            self.shot_spawned = True
            self.shoot()
        if done:
            self.firing = False
            self.set_anim('idle')
            self.shots_left -= 1
            if self.shots_left > 0:
                self.shot_timer = 0.0         # 사격 애니메이션 한 번(SHOT_INTERVAL)이 곧 발 사이 간격
            else:
                self.shots_left = BURST
                self.shot_timer = self.rand.uniform(*BURST_COOLDOWN)

    def shoot(self):
        """플레이어 몸통 쪽으로 조준 오차를 섞어 붉은 총알을 쏜다 (플레이어 레이어에만 맞는다)."""
        t = self.target
        if t is None or self.world is None:
            return
        mx, my = self.muzzle()
        sound.play_at('shot_enemy', mx, my)
        ang = math.atan2(t.y - my, t.x - mx) + math.radians(self.rand.uniform(-SPREAD_DEG, SPREAD_DEG))
        spawn_shot(self.world, self.tile_map, World.LAYER_BULLET, mx, my,
                   mx + math.cos(ang) * 100, my + math.sin(ang) * 100,
                   damage=BULLET_DAMAGE, speed=BULLET_SPEED, max_range=BULLET_RANGE,
                   flash=False, target_layer=World.LAYER_PLAYER, image='enemy_bullet')

    def draw_alert(self):
        """머리 위 '!' (발견 직후 반응 시간 동안)."""
        x, y = int(self.x - camera.x), int(self.y - camera.y + 30)
        _fill(x - 4, y - 2, x + 4, y + 20, ALERT_OUTLINE)
        _fill(x - 2, y + 6, x + 2, y + 18, ALERT_COLOR)
        _fill(x - 2, y, x + 2, y + 4, ALERT_COLOR)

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
        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.state_machine.update()

    def draw(self):
        if self.hit_flash > 0 and not self.dead:
            self.draw_frame(DEATH_SHEET, HIT_FLASH_FRAME)    # 맞은 순간 하얀 실루엣
            return
        self.state_machine.draw()
