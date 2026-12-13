import math
import random

from pico2d import *

from core import sound
from core.camera import camera
from core.state_machine import StateMachine
from core.world import World
from objects.bullet import spawn_shot
from objects.gun import Gun
from objects.inventory import AMMO_ID, Inventory
from objects.player_states import *

WINDOW_W, WINDOW_H = 960, 720

FRAME_W, FRAME_H = 48, 64       # 스프라이트 한 프레임 크기
SCALE = 2                       # 화면에 그릴 배율

# 벽 충돌 박스 (발밑만 사용, 탑다운이라 상체는 벽 앞을 가려도 됨)
HIT_W, HIT_H = 24, 14           # 충돌 박스 크기 (화면 픽셀)
HIT_FOOT_OFFSET = 26            # 캐릭터 중심(y)에서 발바닥까지 거리

# 일반 걷기 시트의 행 번호 (아래에서부터 0) - 6방향
ROW = {
    'right_down': 0,
    'right_up':   1,
    'up':         2,
    'left_up':    3,
    'left_down':  4,
    'down':       5,
}

# 조준 걷기 시트의 행 번호 (아래에서부터 0) - 8방향
AIM_ROW = {
    'left':       0,
    'right':      1,
    'right_down': 2,
    'right_up':   3,
    'up':         4,
    'left_up':    5,
    'left_down':  6,
    'down':       7,
}

# 각도 45도 단위 구간 -> 방향 (0도 = 오른쪽, 반시계 방향)
AIM_DIRS = ['right', 'right_up', 'up', 'left_up', 'left', 'left_down', 'down', 'right_down']

# 서서 조준할 때 쓰는 조준 걷기 시트의 프레임 (다리가 모인 자세, 정지 화면으로 표시)
# 정지 조준 전용 시트가 없어서 Walk_while_aiming의 한 프레임을 빌려 쓴다
IDLE_AIM_FRAME = 3

# 사격 애니메이션 (총알/반동 등 사격 시스템은 추후 구현, 지금은 애니메이션만)
SHOOT_FPS = 16.0        # 서서 사격할 때 애니메이션 초당 프레임 (걷기/달리기 사격은 이동 FPS를 따름)
SHOOT_MIN_TIME = 0.25   # 좌클릭을 짧게 눌러도 사격 애니메이션을 최소한 이 시간(초)만큼 보여줌

# 재장전 (R키 또는 탄창이 비면 자동). Idle/Walk에서만 가능, Run/Dash에 들어가면 취소
# 재장전 시간은 총 능력치 gun.stat('reload_time') (탄창 파츠로 변함). 재장전 애니메이션 8프레임이 이 시간 동안 한 번 재생된다
RELOAD_KEYS = (SDLK_r,)

# 게임 시작 시 인벤토리에 들어 있는 아이템 (id, 개수). 예비 탄약 = 인벤토리의 소총 탄약 수
START_ITEMS = (
    (AMMO_ID, 90),
    ('bandage', 3),
    ('grip_vertical', 1),
    ('sight_reddot', 1),
    ('mag_extended', 1),
)

# 스태미너: Shift 달리기에 쓰고, 가만히 있거나 걸을 때(Idle/Walk) 회복한다
MAX_STAMINA = 100.0
STAMINA_RUN_COST = 20.0     # 달리는 동안 초당 소모 (가득 찬 상태에서 5초 달릴 수 있음)
STAMINA_REGEN = 18.0        # Idle/Walk에서 초당 회복
STAMINA_REGEN_DELAY = 0.8   # 달리기를 멈추고 이 시간(초)이 지나야 회복 시작
STAMINA_RUN_MIN = 25.0      # 다 떨어진(탈진) 뒤 이만큼 회복해야 다시 달릴 수 있음 (0 근처에서 달리기가 끊겼다 이어졌다 하지 않게)

# 허기: 시간이 지나면 줄고(달리면 더 빨리), 음식을 먹으면 찬다. 0이 되면 굶주려서 체력이 준다
HURT_FLASH_TIME = 0.35      # 총에 맞았을 때 화면 가장자리가 붉게 번쩍이는 시간 (초)
BODY_HALF_W = 12            # 총알 피격 판정: 몸통 반폭 (px)
BODY_TOP = 18               # 총알 피격 판정: 중심(y)에서 몸통 위쪽까지 (아래쪽은 발바닥 HIT_FOOT_OFFSET)

MAX_HUNGER = 100.0
HUNGER_DECAY = MAX_HUNGER / 600.0   # 초당 감소 (가만히 있어도 10분이면 0)
HUNGER_RUN_MULT = 2.0               # 달리는 동안 허기 감소 배율
HUNGER_LOW = 25.0                   # 이 아래(배고픔)면 스태미너 회복 속도 절반
HUNGER_LOW_REGEN_MULT = 0.5
STARVE_INTERVAL = 1.0               # 허기 0일 때 이 시간(초)마다 체력 1 감소

# 이동 입력 (dir_x, dir_y) -> 8방향 이름 (걸으며 재장전 시트용)
MOVE_DIR8 = {
    (1, 0): 'right', (-1, 0): 'left', (0, 1): 'up', (0, -1): 'down',
    (1, 1): 'right_up', (1, -1): 'right_down', (-1, 1): 'left_up', (-1, -1): 'left_down',
}

# 각도 60도 단위 구간 -> 6방향 시트 행 이름 (Idle+AIM은 6방향 Idle_Gun 시트를 쓰므로)
AIM_DIRS_6 = ['right_up', 'up', 'left_up', 'left_down', 'down', 'right_down']


# 행동(action) 종류 - 이동 상태(StateMachine)와 별개로 Player가 가진다
ACTION_NONE, ACTION_AIM, ACTION_SHOOT, ACTION_RELOAD = 'NONE', 'AIM', 'SHOOT', 'RELOAD'

# 사격 시점 상태별 기본 탄착 반지름(spread, px) / 한 발당 반지름 증가량(recoil, px)
# 탄착 반지름 = min(spread + 누적 bloom(recoil_acc), SPREAD_MAX). 크로스헤어 눈금도 이 값으로 벌어진다
FIRE_PROFILE = {
    'idle_aim': {'spread': 6,  'recoil': 2.2},   # 서서 조준: 가장 정확
    'walk_aim': {'spread': 9,  'recoil': 4.5},
    'idle':     {'spread': 12,  'recoil': 4.5},   # 조준 없이 좌클릭
    'walk':     {'spread': 16, 'recoil': 6.5},
    'run':      {'spread': 24, 'recoil': 9.5},   # 가장 부정확
}
RECOIL_MAX = 34         # bloom(recoil_acc) 상한
SPREAD_MAX = 68         # 탄착 반지름 상한
RECOVER_DELAY = 0.12    # 마지막 발사 후 이 시간(초)이 지나야 bloom이 줄어들기 시작
RECOVER_RATE = 70.0     # bloom이 줄어드는 속도 (px/초)
# 연사 간격은 총 능력치 gun.stat('fire_interval') (objects/gun.py BASE_STATS, 파츠로 변함)
MIN_AIM_DIST = 40       # 마우스가 캐릭터에 이보다 가까우면 이 거리로 밀어서 계산
MUZZLE_DIST = 20        # 캐릭터 중심에서 이만큼 앞에서 총알이 나온다
LOOK_K = 8.0            # 배율 조준 시 카메라 시선(look_x/y)이 목표를 따라가는 속도 (클수록 빠름)


def pick_target_point(px, py, mx, my, aim_angle, radius, rand=random.random):
    """캐릭터(px, py)가 마우스 월드 좌표(mx, my)를 향해 쏠 때, 마우스를 중심으로 한
    반지름 radius 원 안에서 고르게 한 점을 뽑아 반환한다. (pico2d 없이 테스트 가능한 순수 함수)
    마우스가 캐릭터에 MIN_AIM_DIST보다 가까우면 같은 방향으로 MIN_AIM_DIST만큼 밀어낸 점을 중심으로 쓴다."""
    dx, dy = mx - px, my - py
    d = math.hypot(dx, dy)
    if d < MIN_AIM_DIST:
        ang = math.atan2(dy, dx) if d > 0 else math.radians(aim_angle)
        mx, my = px + math.cos(ang) * MIN_AIM_DIST, py + math.sin(ang) * MIN_AIM_DIST
    r = radius * math.sqrt(rand())          # sqrt가 있어야 원 안에 고르게 퍼진다
    t = 2.0 * math.pi * rand()
    return mx + r * math.cos(t), my + r * math.sin(t)


class Player:
    """플레이어 캐릭터. 입력/방향/조준 데이터를 갖고 상태 머신에 동작을 위임한다."""

    def __init__(self):
        """위치, 프레임, 키 입력, 바라보는 방향, 조준 정보, 이미지, 상태 머신을 초기화한다."""
        # 위치 / 애니메이션
        self.x, self.y = WINDOW_W // 2, WINDOW_H // 2
        self.bound_w, self.bound_h = WINDOW_W, WINDOW_H  # 이동 가능 영역 (맵 크기로 set_bounds)
        self.tile_map = None    # 벽 충돌 판정용 맵 (set_map으로 지정)
        self.world = None       # 총알을 넣을 World (set_world로 지정)
        self.frame = 0.0
        self.dt = 0.0

        # 이동 입력 (WASD)
        self.keys = {k: False for k in MOVE_KEYS}
        self.dir_x, self.dir_y = 0, 0
        self.face_x = 'right'   # 마지막 좌우 입력
        self.face_y = 'down'    # 마지막 상하 입력
        self.last_vertical_only = True  # 마지막 이동이 상/하만이었는지 (멈췄을 때 방향 유지용)
        self.run_held = False   # Shift 누르고 있는지 (달리기)

        # 스태미너 (달리기)
        self.max_stamina = MAX_STAMINA
        self.stamina = MAX_STAMINA
        self.exhausted = False          # 스태미너가 0이 되면 True, STAMINA_RUN_MIN까지 회복하면 False
        self.since_run = STAMINA_REGEN_DELAY   # 마지막으로 달린 뒤 지난 시간 (회복 지연용)

        # 허기 (100 = 배부름, 0 = 굶주림)
        self.max_hunger = MAX_HUNGER
        self.hunger = MAX_HUNGER
        self.starve_timer = 0.0         # 굶주림 피해 누적 시간

        # 대시 (Space)
        self.dash_cooldown = 0.0        # 다음 대시까지 남은 시간
        self.dash_dx, self.dash_dy = 0, 0
        self.dash_row = 'down'          # 대시 중 고정된 스프라이트 방향

        # 조준 (우클릭 유지) / 마우스 (마우스 좌표는 화면 좌표, 왼쪽 아래 원점)
        self.aiming = False         # 실제로 조준 중인지 (Run/Dash 중에는 False)
        self.aim_held = False       # 우클릭을 누르고 있는지 (Run/Dash가 끝나면 조준 재개용)
        self.mouse_x, self.mouse_y = WINDOW_W // 2, WINDOW_H // 2
        self.aim_angle = -90.0      # 캐릭터 -> 마우스 각도 (도, 0 = 오른쪽, 반시계)
        self.aim_dir = 'down'       # 8방향 (조준 걷기 시트용)
        self.aim_dir6 = 'down'      # 6방향 (Idle_Gun 시트용)
        self.look_x, self.look_y = 0.0, 0.0   # 배율 조준 시 카메라가 캐릭터에서 밀려난 거리 (px)

        # 행동 (이동 상태와 별개): NONE / AIM / SHOOT / RELOAD
        self.action = ACTION_NONE

        # 사격 애니메이션 (좌클릭)
        self.shoot_held = False     # 좌클릭을 누르고 있는지 (Dash가 끝나면 사격 재개용)
        self.shoot_timer = 0.0      # 최소 사격 표시 시간 남은 값
        self.shoot_frame = 0.0      # 서서 사격할 때 프레임
        self.shot_queued = False    # 클릭 후 아직 한 발도 안 나갔으면 True (짧은 클릭도 한 발은 나가게)

        # 총 (부착 파츠에 따라 반동/퍼짐/연사/데미지/탄창 등이 바뀐다. objects/gun.py)
        self.gun = Gun()

        # 전투 데이터
        self.hp = self.max_hp = 100
        self.ammo = self.max_ammo        # 탄창 용량은 총 능력치 (max_ammo 프로퍼티)
        # 인벤토리 (예비 탄약은 인벤토리의 소총 탄약, reserve_ammo 프로퍼티)
        self.inventory = Inventory()
        for item_id, count in START_ITEMS:
            self.inventory.add(item_id, count)
        self.shoot_cooldown = 0.0   # 다음 발사까지 남은 시간
        self.reload_timer = 0.0     # 재장전 남은 시간
        self.reload_duration = self.gun.stat('reload_time')   # 이번 재장전 전체 시간 (시작할 때 정함)
        self.recoil_acc = 0.0       # 연사로 누적된 탄착 반지름 증가량 (bloom, px)
        self.since_shot = RECOVER_DELAY   # 마지막 발사 후 지난 시간

        # 이미지 (구현이 진행되면 사격/재장전/달리기 시트를 여기에 추가)
        self.images = {
            'idle': load_image('resources/images/characters/Idle/Normal/idle.png'),
            'walk':load_image('resources/images/characters/Walk/Normal/walk.png'),
            'walk_aim': load_image('resources/images/characters/Walk_while_Aiming - NEW/Walk_while_aiming.png'),
            'shoot': load_image('resources/images/characters/Attack/Gun/Shooting.png'),
            'walk_shoot': load_image('resources/images/characters/Walk_while_Shooting - NEW/Walk_while_Shooting.png'),
            'run_shoot': load_image('resources/images/characters/Run_while_shooting/Run_while_shooting.png'),
            'reload': load_image('resources/images/characters/Reloading/Reloading.png'),                         # 6방향
            'walk_reload': load_image('resources/images/characters/Walk_while_Reloading - NEW/Walk_while_reloading.png'),  # 8방향
            'run': load_image('resources/images/characters/Run/Normal/run.png'),
            'dash': load_image('resources/images/characters/Dash/Normal/Dash.png'),
            'dash_dust': load_image('resources/images/characters/Dash/Dust/Dash_Dust.png'),
            'dash_shadow': load_image('resources/images/characters/Dash/Dash_Shadow.png'),
            'death': load_image('resources/images/characters/Death/Normal/death_normal.png'),               # 6방향
            'death_shadow': load_image('resources/images/characters/Death_Shadow/Normal/death_normal.png'),
        }

        # 사망
        self.dead = False
        self.hidden = False         # True면 그리지 않는다 (엔딩에서 차에 탔을 때)
        self.hurt_timer = 0.0       # 총에 맞은 뒤 남은 붉은 번쩍임 시간 (Game이 화면 가장자리에 그림)
        self.death_row = 'down'         # 쓰러질 때 고정된 방향 (Death.enter에서 정함)

        # 이동 상태 머신. 어느 상태에서든 DIE 이벤트(died)가 오면 Death로 가고, Death에서는 나가지 않는다
        # Dash 종료는 dash_end(Idle)가 모든 DASH_END에 맞으므로 반드시 마지막에 둔다
        self.state_machine = StateMachine(self, Idle, {
            Idle: {died: Death, start_moving: Walk, start_running: Run, dash_key: Dash},
            Walk: {died: Death, stop_moving: Idle, start_running: Run, dash_key: Dash},
            Run: {died: Death, stop_running: Walk, stop_moving: Idle, dash_key: Dash},
            Dash: {died: Death, dash_end_run: Run, dash_end_walk: Walk, dash_end: Idle},
            Death: {},
        })

    def set_bounds(self, w, h):
        """플레이어가 움직일 수 있는 영역(보통 맵 크기)을 지정한다."""
        self.bound_w, self.bound_h = w, h

    def set_map(self, tile_map):
        """벽 충돌에 쓸 맵을 지정하고 이동 영역도 맵 크기로 맞춘다."""
        self.tile_map = tile_map
        self.set_bounds(tile_map.width, tile_map.height)

    def set_world(self, world):
        """총알을 생성해 넣을 World를 지정한다."""
        self.world = world

    @property
    def max_ammo(self):
        """탄창 용량 = 총 능력치 mag_size (탄창 파츠로 변함)."""
        return self.gun.stat('mag_size')

    @property
    def reserve_ammo(self):
        """예비 탄약 = 인벤토리에 있는 소총 탄약 수."""
        return self.inventory.count(AMMO_ID)

    def can_run(self):
        """스태미너가 남아 있고 탈진 상태가 아니면 달릴 수 있다."""
        return not self.exhausted and self.stamina > 0

    def stamina_regen_rate(self):
        """초당 스태미너 회복량. 배고프면(허기 HUNGER_LOW 이하) 절반."""
        return STAMINA_REGEN * (HUNGER_LOW_REGEN_MULT if self.is_hungry() else 1.0)

    def is_hungry(self):
        return self.hunger <= HUNGER_LOW

    def update_hunger(self, dt):
        """허기를 줄이고(달리면 HUNGER_RUN_MULT배), 0이면 STARVE_INTERVAL마다 체력을 1씩 깎는다."""
        mult = HUNGER_RUN_MULT if self.state_machine.cur_state is Run else 1.0
        self.hunger = max(0.0, self.hunger - HUNGER_DECAY * mult * dt)
        if self.hunger > 0:
            self.starve_timer = 0.0
            return
        self.starve_timer += dt
        while self.starve_timer >= STARVE_INTERVAL:
            self.starve_timer -= STARVE_INTERVAL
            self.take_damage(1)

    def eat(self, amount):
        """허기를 amount만큼 채운다. 실제로 찬 양을 반환한다."""
        old = self.hunger
        self.hunger = min(self.max_hunger, self.hunger + amount)
        return self.hunger - old

    def update_stamina(self, dt):
        """Run이면 스태미너를 소모하고 0이 되면 탈진(걷기로 전환), Idle/Walk면 잠깐 뒤부터 회복한다."""
        state = self.state_machine.cur_state
        if state is Run:
            self.since_run = 0.0
            self.stamina = max(0.0, self.stamina - STAMINA_RUN_COST * dt)
            if self.stamina <= 0:
                self.exhausted = True
                self.state_machine.handle_event(('STOP_RUN', None))   # Run -> Walk
        elif state in (Idle, Walk):
            self.since_run += dt
            if self.since_run >= STAMINA_REGEN_DELAY:
                self.stamina = min(self.max_stamina, self.stamina + self.stamina_regen_rate() * dt)
        if self.exhausted and self.stamina >= STAMINA_RUN_MIN:
            self.exhausted = False

    def restore_stamina(self, amount):
        """스태미너를 amount만큼 회복한다. 실제 회복량을 반환한다."""
        old = self.stamina
        self.stamina = min(self.max_stamina, self.stamina + amount)
        if self.exhausted and self.stamina >= STAMINA_RUN_MIN:
            self.exhausted = False
        return self.stamina - old

    def consume(self, item):
        """소모품/음식 아이템 하나의 효과(체력/허기/스태미너)를 적용한다.
        실제로 오른 값 {'체력': n, ...}을 반환한다 (비어 있으면 아무 효과가 없었으니 아이템을 쓰지 않는다)."""
        gains = {'허기': self.eat(item.food), '체력': self.heal(item.heal), '스태미너': self.restore_stamina(item.stamina)}
        return {k: v for k, v in gains.items() if v > 0}

    def hit_test(self, x, y):
        """총알 위치 (x, y)가 몸통에 들어오면 True (죽었으면 맞지 않는다).
        총알은 지면에서 떠 있는 높이로 날아오므로 그 높이(중심 y 근처)의 몸통 사각형으로 판정한다."""
        if self.dead:
            return False
        return (abs(x - self.x) <= BODY_HALF_W
                and self.y - HIT_FOOT_OFFSET <= y <= self.y + BODY_TOP)

    def take_hit(self, damage, vx=0.0, vy=0.0):
        """적 총알에 맞음: 체력을 깎고 화면 가장자리를 붉게 번쩍인다."""
        if self.dead:
            return
        self.hurt_timer = HURT_FLASH_TIME
        sound.play('hurt')
        self.take_damage(damage)

    def take_damage(self, amount):
        """체력을 amount만큼 깎고, 0이 되면 사망한다. (적 공격 등은 이 함수를 부르면 된다)"""
        if self.dead:
            return
        self.hp = max(0, self.hp - amount)
        if self.hp <= 0:
            self.die()

    def die(self):
        """사망: 조준/사격/재장전을 멈추고 상태 머신을 Death로 보낸다."""
        if self.dead:
            return
        self.dead = True
        self.hp = 0
        sound.play('player_death')
        self.cancel_reload()
        self.stop_shoot()
        self.stop_aim()
        self.action = ACTION_NONE
        self.state_machine.handle_event(('DIE', None))

    @property
    def death_finished(self):
        """쓰러지는 애니메이션이 끝나 마지막 프레임에 멈춰 있으면 True."""
        return self.dead and self.frame >= FRAME_COUNT - 1

    def heal(self, amount):
        """체력을 amount만큼 회복한다 (최대 체력까지). 실제 회복량을 반환한다."""
        old = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - old

    def equip_part(self, part):
        """총에 파츠를 단다. 원래 있던 파츠(없으면 None)를 반환한다."""
        old = self.gun.equip(part)
        self.on_parts_changed(part.slot)
        return old

    def unequip_part(self, slot):
        """총에서 slot의 파츠를 뗀다. 떼어낸 파츠(없으면 None)를 반환한다."""
        old = self.gun.unequip(slot)
        self.on_parts_changed(slot)
        return old

    def on_parts_changed(self, slot):
        """탄창을 바꾸면 재장전을 취소하고, 탄창 용량을 넘는 탄은 인벤토리 탄약으로 돌려보낸다.
        (인벤토리가 꽉 차서 못 넣은 탄은 탄창에 그대로 남겨 두어 탄을 잃지 않는다)"""
        if slot != 'magazine':
            return
        self.cancel_reload()
        if self.ammo > self.max_ammo:
            left = self.inventory.add(AMMO_ID, self.ammo - self.max_ammo)
            self.ammo = self.max_ammo + left

    @property
    def sort_y(self):
        """y축 정렬 피벗 = 발바닥 y (충돌 박스 아랫변과 같다)."""
        return self.y - HIT_FOOT_OFFSET

    def get_hitbox(self, x=None, y=None):
        """(x, y)에 서 있을 때의 발밑 충돌 박스 (left, bottom, right, top). 생략하면 현재 위치."""
        x = self.x if x is None else x
        y = self.y if y is None else y
        bottom = y - HIT_FOOT_OFFSET
        return x - HIT_W / 2, bottom, x + HIT_W / 2, bottom + HIT_H

    def can_move_to(self, x, y):
        """(x, y)로 옮겼을 때 충돌 박스가 벽에 걸리지 않으면 True."""
        if self.tile_map is None:
            return True
        return not self.tile_map.is_blocked_rect(*self.get_hitbox(x, y))

    def move_x(self, nx):
        """x를 nx로 옮긴다. 벽에 막히면 충돌 박스가 벽 경계에 딱 붙는 위치까지만 이동한다."""
        if nx == self.x or self.can_move_to(nx, self.y):
            self.x = nx
            return
        tw = self.tile_map.tile_w
        if nx > self.x:   # 오른쪽: 새로 걸친 칸의 왼쪽 경계에 박스 오른쪽을 맞춤
            edge = (nx + HIT_W / 2) // tw * tw
            sx = edge - HIT_W / 2
        else:             # 왼쪽: 새로 걸친 칸의 오른쪽 경계에 박스 왼쪽을 맞춤
            edge = ((nx - HIT_W / 2) // tw + 1) * tw
            sx = edge + HIT_W / 2
        if min(self.x, nx) <= sx <= max(self.x, nx) and self.can_move_to(sx, self.y):
            self.x = sx

    def move_y(self, ny):
        """y를 ny로 옮긴다. 벽에 막히면 충돌 박스가 벽 경계에 딱 붙는 위치까지만 이동한다."""
        if ny == self.y or self.can_move_to(self.x, ny):
            self.y = ny
            return
        th = self.tile_map.tile_h
        if ny > self.y:   # 위쪽: 박스 윗변을 위 칸의 아래 경계에 맞춤
            edge = (ny - HIT_FOOT_OFFSET + HIT_H) // th * th
            sy = edge - HIT_H + HIT_FOOT_OFFSET
        else:             # 아래쪽: 박스 아랫변을 아래 칸의 위 경계에 맞춤
            edge = ((ny - HIT_FOOT_OFFSET) // th + 1) * th
            sy = edge + HIT_FOOT_OFFSET
        if min(self.y, ny) <= sy <= max(self.y, ny) and self.can_move_to(self.x, sy):
            self.y = sy

    def draw_hitbox(self):
        """디버그용: 발밑 충돌 박스를 그린다."""
        l, b, r, t = self.get_hitbox()
        draw_rectangle(l - camera.x, b - camera.y, r - camera.x, t - camera.y, 0, 255, 0)

    def facing_row(self):
        """현재 이동 입력과 마지막 방향을 바탕으로 일반 걷기 시트의 행 이름(6방향)을 반환한다."""
        if self.dir_x == 0 and self.dir_y > 0:
            return 'up'
        if self.dir_x == 0 and self.dir_y < 0:
            return 'down'
        if self.dir_x == 0 and self.dir_y == 0 and self.last_vertical_only:
            return self.face_y
        # 좌/우가 들어간 경우 -> 바라보는 좌우 + 상/하 조합
        return f'{self.face_x}_{self.face_y}'

    def update_aim_dir(self):
        """캐릭터(화면 좌표)에서 마우스까지의 각도로 8방향 aim_dir, 6방향 aim_dir6을 갱신한다."""
        dx = self.mouse_x - (self.x - camera.x)
        dy = self.mouse_y - (self.y - camera.y)
        self.aim_angle = math.degrees(math.atan2(dy, dx))
        a = self.aim_angle % 360
        self.aim_dir = AIM_DIRS[int((a + 22.5) // 45) % 8]
        self.aim_dir6 = AIM_DIRS_6[int(a // 60) % 6]

    def apply_aim_to_facing(self):
        """조준 해제 시 조준하던 방향을 일반 걷기 방향(face_x, face_y)으로 이어받는다."""
        d = self.aim_dir6
        if d in ('up', 'down'):
            self.face_y = d
            self.last_vertical_only = True
        else:
            self.face_x, self.face_y = d.split('_')
            self.last_vertical_only = False

    def move_dir8(self):
        """현재 이동 입력의 8방향 이름 (입력이 없으면 바라보는 방향)."""
        return MOVE_DIR8.get((self.dir_x, self.dir_y), self.facing_row())

    def reload_frame(self):
        """재장전 진행도(0~1)에 맞는 재장전 애니메이션 프레임 번호."""
        progress = 1.0 - self.reload_timer / self.reload_duration
        return min(int(progress * FRAME_COUNT), FRAME_COUNT - 1)

    def draw_walk_frame(self, frame):
        """사격/조준/재장전 여부에 따라 알맞은 시트/행을 골라 걷기 프레임 한 장을 그린다."""
        if self.action == ACTION_RELOAD:   # 걸으며 재장전: 이동 방향(8방향), 프레임은 재장전 진행도
            image, row = self.images['walk_reload'], AIM_ROW[self.move_dir8()]
            frame = self.reload_frame()
        elif self.action == ACTION_SHOOT:
            image, row = self.images['walk_shoot'], AIM_ROW[self.aim_dir]
        elif self.aiming:
            image, row = self.images['walk_aim'], AIM_ROW[self.aim_dir]
        else:
            image, row = self.images['walk'], ROW[self.facing_row()]
        image.clip_draw(frame * FRAME_W, row * FRAME_H, FRAME_W, FRAME_H,
                        self.x - camera.x, self.y - camera.y, FRAME_W * SCALE, FRAME_H * SCALE)

    def draw_run_frame(self, frame):
        """달리기 프레임 한 장을 그린다. 사격 중이면 달리며 사격 시트를 마우스 방향(8방향)으로,
        아니면 맨손 달리기 시트를 바라보는 방향(6방향)으로."""
        if self.action == ACTION_SHOOT:
            image, row = self.images['run_shoot'], AIM_ROW[self.aim_dir]
        else:
            image, row = self.images['run'], ROW[self.facing_row()]
        image.clip_draw(frame * FRAME_W, row * FRAME_H, FRAME_W, FRAME_H,
                        self.x - camera.x, self.y - camera.y, FRAME_W * SCALE, FRAME_H * SCALE)

    def draw_dash_frame(self, frame):
        """대시 고정 방향(6방향)으로 그림자, 먼지, 본체 프레임을 차례로 그린다."""
        sx, sy = self.x - camera.x, self.y - camera.y
        w, h = FRAME_W * SCALE, FRAME_H * SCALE
        row = ROW[self.dash_row] * FRAME_H
        self.images['dash_shadow'].clip_draw(frame * FRAME_W, 0, FRAME_W, FRAME_H, sx, sy, w, h)
        self.images['dash_dust'].clip_draw(frame * FRAME_W, row, FRAME_W, FRAME_H, sx, sy, w, h)
        self.images['dash'].clip_draw(frame * FRAME_W, row, FRAME_W, FRAME_H, sx, sy, w, h)

    def draw_death_frame(self, frame):
        """쓰러질 때 고정한 방향(6방향)으로 사망 그림자, 본체 프레임을 차례로 그린다."""
        sx, sy = self.x - camera.x, self.y - camera.y
        w, h = FRAME_W * SCALE, FRAME_H * SCALE
        row = ROW[self.death_row] * FRAME_H
        self.images['death_shadow'].clip_draw(frame * FRAME_W, row, FRAME_W, FRAME_H, sx, sy, w, h)
        self.images['death'].clip_draw(frame * FRAME_W, row, FRAME_W, FRAME_H, sx, sy, w, h)

    def draw_idle_frame(self, frame):
        """Idle 프레임 한 장을 그린다. 사격 중이면 서서 사격 시트를 마우스 방향(8방향)으로,
        조준 중이면 조준 걷기 시트의 서 있는 자세 프레임을 고정해서,
        재장전 중이면 서서 재장전 시트를 바라보는 방향(6방향)으로,
        아니면 맨손 Idle 시트를 바라보는 방향으로."""
        if self.action == ACTION_RELOAD:
            image, row = self.images['reload'], ROW[self.facing_row()]
            frame = self.reload_frame()
        elif self.action == ACTION_SHOOT:
            image, row = self.images['shoot'], AIM_ROW[self.aim_dir]
            frame = int(self.shoot_frame)
        elif self.aiming:
            image, row = self.images['walk_aim'], AIM_ROW[self.aim_dir]
            frame = IDLE_AIM_FRAME
        else:
            image, row = self.images['idle'], ROW[self.facing_row()]
        image.clip_draw(frame * FRAME_W, row * FRAME_H, FRAME_W, FRAME_H,
                        self.x - camera.x, self.y - camera.y, FRAME_W * SCALE, FRAME_H * SCALE)

    def handle_mouse_event(self, event):
        """마우스 이동 좌표 갱신, 우클릭 누름/뗌에 따른 조준 시작/해제, 좌클릭 사격을 처리한다."""
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            self.mouse_x, self.mouse_y = event.x, WINDOW_H - 1 - event.y  # SDL은 위가 0이라 y 반전
        if event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP) and event.button == SDL_BUTTON_RIGHT:
            self.aim_held = event.type == SDL_MOUSEBUTTONDOWN
            if self.aim_held:
                self.start_aim()
            else:
                self.stop_aim()
        if event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP) and event.button == SDL_BUTTON_LEFT:
            self.shoot_held = event.type == SDL_MOUSEBUTTONDOWN
            if self.shoot_held:
                self.start_shoot()
            # 뗐을 때는 update에서 최소 표시 시간이 지나면 stop_shoot

    def handle_event(self, event):
        """마우스/WASD/Shift/Space/R 입력을 처리하고 이동·달리기·대시 시 상태 머신에 이벤트를 전달한다."""
        if self.dead:
            return      # 사망 후에는 어떤 입력도 받지 않는다
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            self.handle_mouse_event(event)
            return

        # R: 재장전
        if event.type == SDL_KEYDOWN and event.key in RELOAD_KEYS:
            self.start_reload()
            return

        # Space: 대시 (쿨다운 중이면 무시, Dash/Death 상태에서는 전이 테이블에 없어 무시됨)
        if event.type == SDL_KEYDOWN and event.key in DASH_KEYS:
            if self.dash_cooldown <= 0:
                self.state_machine.handle_event(('DASH', None))
            return

        # Shift: 이동 중일 때만 달리기 시작/종료 (Shift만 누르면 무반응, 스태미너가 없으면 달리기 시작 안 함)
        if event.type in (SDL_KEYDOWN, SDL_KEYUP) and event.key in RUN_KEYS:
            self.run_held = event.type == SDL_KEYDOWN
            if self.dir_x != 0 or self.dir_y != 0:
                if not self.run_held:
                    self.state_machine.handle_event(('STOP_RUN', None))
                elif self.can_run():
                    self.state_machine.handle_event(('START_RUN', None))
            return

        e = ('INPUT', event)
        if not move_key_event(e):
            return

        pressed = event.type == SDL_KEYDOWN
        self.keys[event.key] = pressed

        # 새로 누른 키로 바라보는 방향 갱신
        if pressed:
            if event.key == SDLK_a:
                self.face_x = 'left'
            elif event.key == SDLK_d:
                self.face_x = 'right'
            elif event.key == SDLK_w:
                self.face_y = 'up'
            elif event.key == SDLK_s:
                self.face_y = 'down'

        was_moving = self.dir_x != 0 or self.dir_y != 0
        self.dir_x = self.keys[SDLK_d] - self.keys[SDLK_a]
        self.dir_y = self.keys[SDLK_w] - self.keys[SDLK_s]
        now_moving = self.dir_x != 0 or self.dir_y != 0

        # 멈췄을 때 마지막으로 보던 방향 유지용 (상/하만 누르다 멈춘 경우)
        if now_moving:
            self.last_vertical_only = self.dir_x == 0

        if now_moving and not was_moving:
            # Shift를 누른 채 이동을 시작하면 바로 달리기 (스태미너가 있을 때만)
            self.state_machine.handle_event(('START_RUN' if self.run_held and self.can_run() else 'START_MOVE', None))
        elif was_moving and not now_moving:
            self.state_machine.handle_event(('STOP_MOVE', None))

    def release_inputs(self):
        """인벤토리를 열 때: 누르고 있던 이동/달리기/조준/사격 입력을 모두 뗀 것으로 처리한다.
        (창이 열린 동안에는 키를 떼는 이벤트가 플레이어에게 오지 않으므로 미리 멈춰 둔다)"""
        for k in self.keys:
            self.keys[k] = False
        was_moving = self.dir_x != 0 or self.dir_y != 0
        self.dir_x, self.dir_y = 0, 0
        self.run_held = False
        if was_moving:
            self.state_machine.handle_event(('STOP_MOVE', None))
        self.aim_held = False
        self.stop_aim()
        self.shoot_held = False     # 사격 애니메이션은 update에서 최소 표시 시간이 지나면 멈춘다

    def is_reloading(self):
        """재장전 중이면 True."""
        return self.action == ACTION_RELOAD

    def muzzle_point(self):
        """마우스(월드 좌표) 방향으로 MUZZLE_DIST만큼 나간 총구 위치와 단위 방향 (sx, sy, ux, uy).
        마우스가 캐릭터 위에 있으면 마지막 조준 각도를 쓴다. (레이저 표시용)"""
        dx = self.mouse_x + camera.x - self.x
        dy = self.mouse_y + camera.y - self.y
        d = math.hypot(dx, dy)
        if d < 1.0:
            ang = math.radians(self.aim_angle)
            ux, uy = math.cos(ang), math.sin(ang)
        else:
            ux, uy = dx / d, dy / d
        return self.x + ux * MUZZLE_DIST, self.y + uy * MUZZLE_DIST, ux, uy

    def can_act(self):
        """Dash/Death 중이면 False (조준/사격/재장전 불가)."""
        return self.state_machine.cur_state not in (Dash, Death)

    def start_aim(self):
        """우클릭 누름: 가능한 상태(Idle/Walk)일 때만 조준 시작, action을 AIM으로. Run/Dash/재장전 중이면 무시
        (우클릭 유지 여부는 aim_held로 기억해 두었다가 재장전이 끝나면 다시 조준)."""
        if (self.state_machine.cur_state not in (Idle, Walk) or self.aiming
                or self.action == ACTION_RELOAD):
            return
        self.aiming = True
        if self.action == ACTION_NONE:
            self.action = ACTION_AIM
        self.update_aim_dir()

    def stop_aim(self):
        """조준 해제 (우클릭 뗌, Run/Dash 진입): 조준하던 방향을 바라보는 방향으로 이어받는다."""
        if not self.aiming:
            return
        self.aiming = False
        if self.action == ACTION_AIM:
            self.action = ACTION_NONE
        self.update_aim_dir()
        self.apply_aim_to_facing()

    def start_shoot(self):
        """좌클릭: Dash/Death/재장전 중이 아니면 action을 SHOOT로 바꿔 사격 애니메이션을 시작한다.
        실제 발사는 update에서 쿨다운/탄약을 확인한 뒤 fire()로 한다."""
        if not self.can_act() or self.action == ACTION_RELOAD:
            return
        if self.ammo == 0 and self.reserve_ammo == 0:
            sound.play('dry_fire')      # 탄창도 예비 탄약도 없음: 찰칵
        if self.action != ACTION_SHOOT:
            self.action = ACTION_SHOOT
            self.shoot_frame = 0.0
        self.shoot_timer = SHOOT_MIN_TIME
        self.shot_queued = True
        self.update_aim_dir()

    def stop_shoot(self):
        """사격 종료: 조준 중이면 AIM으로, 아니면 NONE으로 돌아가고 사격하던 방향을 바라본다.
        (추후: 반동 회복 시작)"""
        if self.action != ACTION_SHOOT:
            return
        self.shot_queued = False
        if self.aiming:
            self.action = ACTION_AIM
        else:
            self.action = ACTION_NONE
            self.apply_aim_to_facing()

    def can_reload(self):
        """Idle/Walk 중이고, 재장전 중이 아니고, 탄창이 덜 찼고, 예비 탄약이 있으면 True."""
        return (self.state_machine.cur_state in (Idle, Walk) and self.action != ACTION_RELOAD
                and self.ammo < self.max_ammo and self.reserve_ammo > 0)

    def start_reload(self):
        """R키 또는 탄약 0: 가능하면 조준/사격을 멈추고 action을 RELOAD로, 재장전 타이머 시작."""
        if not self.can_reload():
            return
        self.stop_shoot()
        self.stop_aim()          # 조준하던 방향을 바라보는 방향으로 이어받음 (aim_held는 유지)
        self.action = ACTION_RELOAD
        self.reload_duration = self.gun.stat('reload_time')
        self.reload_timer = self.reload_duration
        sound.play('reload')

    def cancel_reload(self):
        """Run/Dash 진입 시 재장전 취소 (탄약 변화 없음)."""
        if self.action == ACTION_RELOAD:
            self.action = ACTION_NONE
            self.reload_timer = 0.0

    def finish_reload(self):
        """재장전 시간이 끝나면 인벤토리 탄약에서 탄창을 채우고, 누르고 있던 조준/사격을 다시 시작한다."""
        self.ammo += self.inventory.remove(AMMO_ID, max(0, self.max_ammo - self.ammo))
        sound.play('reload_done')
        self.action = ACTION_NONE
        self.reload_timer = 0.0
        if self.aim_held:
            self.start_aim()
        if self.shoot_held:
            self.start_shoot()

    def accuracy_state(self):
        """사격 시점의 (이동 상태, AIM 여부)로 FIRE_PROFILE 키를 반환한다."""
        s = self.state_machine.cur_state
        if s is Run:
            return 'run'
        if s is Walk:
            return 'walk_aim' if self.aiming else 'walk'
        return 'idle_aim' if self.aiming else 'idle'   # Idle (Dash/Death는 사격 불가라 여기 안 옴)

    def spread_radius(self):
        """지금 쏘면 총알이 향할 수 있는 원의 반지름(px) = 자세별 기본값 x 총 퍼짐 배율 + 누적 bloom.
        조준 중이면 aim_spread, 아니면 hip_spread 배율을 추가로 곱한다 (배율/손잡이 파츠)."""
        state = self.accuracy_state()
        base = FIRE_PROFILE[state]['spread'] * self.gun.stat('spread')
        base *= self.gun.stat('aim_spread' if state.endswith('_aim') else 'hip_spread')
        return min(base + self.recoil_acc, SPREAD_MAX)

    def pick_target(self, radius):
        """마우스 월드 좌표를 중심으로 한 반지름 radius 원 안의 한 점(총알 방향)을 고른다."""
        return pick_target_point(self.x, self.y, self.mouse_x + camera.x, self.mouse_y + camera.y,
                                 self.aim_angle, radius)

    def can_fire(self):
        """사격 중이고 (좌클릭 유지 또는 아직 한 발도 안 쏜 클릭), 쿨다운이 끝났고 탄약이 있으면 True."""
        return (self.action == ACTION_SHOOT and (self.shoot_held or self.shot_queued)
                and self.shoot_cooldown <= 0 and self.ammo > 0)

    def fire(self):
        """지금 반지름의 원 안으로 총알을 쏜 뒤 bloom을 늘린다. (쏘고 나서 벌려야 첫 발이 작은 원 안에 들어감)"""
        prof = FIRE_PROFILE[self.accuracy_state()]
        tx, ty = self.pick_target(self.spread_radius())
        if self.world is not None:
            d = math.hypot(tx - self.x, ty - self.y) or 1.0
            sx = self.x + (tx - self.x) / d * MUZZLE_DIST
            sy = self.y + (ty - self.y) / d * MUZZLE_DIST
            g = self.gun
            spawn_shot(self.world, self.tile_map, World.LAYER_BULLET, sx, sy, tx, ty,   # 총알 + 총구 화염
                       damage=g.stat('damage'), speed=g.stat('bullet_speed'), max_range=g.stat('bullet_range'),
                       flash=not g.has_flag('hide_flash'), target_layer=World.LAYER_MONSTER)   # 적에게 맞음
        self.recoil_acc = min(self.recoil_acc + prof['recoil'] * self.gun.stat('recoil'), RECOIL_MAX)
        self.shoot_cooldown = self.gun.stat('fire_interval')
        sound.play('shot', 0.6 if self.gun.has_flag('hide_flash') else 1.0)   # 소염기를 달면 조금 작게
        self.since_shot = 0.0
        self.shot_queued = False
        self.ammo -= 1

    def recover_recoil(self):
        """마지막 발사 후 RECOVER_DELAY가 지나면 누적 bloom을 RECOVER_RATE x 총 회복 배율로 줄인다."""
        if self.since_shot >= RECOVER_DELAY:
            rate = RECOVER_RATE * self.gun.stat('recover')
            self.recoil_acc = max(0.0, self.recoil_acc - rate * self.dt)

    def update_look(self):
        """배율(zoom) 파츠를 달고 조준 중이면 카메라 시선을 마우스 쪽으로 최대 zoom px까지 민다.
        마우스가 화면 가장자리에 있을 때 최대이고, 조준을 풀면 캐릭터로 돌아온다 (부드럽게 따라감).
        마우스는 화면 좌표라 카메라가 움직여도 목표가 흔들리지 않는다."""
        zoom = self.gun.stat('zoom') if self.aiming else 0.0
        tx = ty = 0.0
        if zoom > 0:
            nx = max(-1.0, min(1.0, (self.mouse_x - WINDOW_W / 2) / (WINDOW_W / 2)))
            ny = max(-1.0, min(1.0, (self.mouse_y - WINDOW_H / 2) / (WINDOW_H / 2)))
            tx, ty = nx * zoom, ny * zoom
        k = 1.0 - math.exp(-LOOK_K * self.dt)
        self.look_x += (tx - self.look_x) * k
        self.look_y += (ty - self.look_y) * k

    def camera_target(self):
        """카메라가 화면 중앙에 둘 월드 좌표 (캐릭터 + 배율 조준 시선)."""
        return self.x + self.look_x, self.y + self.look_y

    def current_sheet(self):
        """(이동 상태, action) 조합으로 이미지/행 테이블에서 시트와 방향 행을 고른다."""
        pass

    def update(self, dt):
        """dt를 저장하고 상태 머신을 업데이트하며, 조준 중이면 조준 방향을 갱신한다."""
        self.dt = dt
        self.hurt_timer = max(0.0, self.hurt_timer - dt)
        if self.dash_cooldown > 0:
            self.dash_cooldown -= dt
        self.state_machine.update()
        if self.dead:
            return      # 사망 후에는 쓰러지는 애니메이션만 진행 (스태미너/허기/사격/재장전 멈춤)
        self.update_stamina(dt)
        self.update_hunger(dt)

        self.shoot_cooldown = max(0.0, self.shoot_cooldown - dt)
        self.since_shot += dt
        self.recover_recoil()
        if self.can_fire():
            self.update_aim_dir()
            self.fire()

        if self.action == ACTION_RELOAD:
            self.reload_timer -= dt
            if self.reload_timer <= 0:
                self.finish_reload()
        elif self.ammo == 0:
            self.start_reload()     # 탄창이 비면 자동 재장전 (Run 중이면 Run이 끝난 뒤)

        if self.action == ACTION_SHOOT:
            self.shoot_frame = (self.shoot_frame + SHOOT_FPS * dt) % FRAME_COUNT
            self.shoot_timer -= dt
            if not self.shoot_held and self.shoot_timer <= 0:
                self.stop_shoot()

        if self.aiming or self.action == ACTION_SHOOT:
            self.update_aim_dir()  # 카메라가 움직이면 마우스가 가만히 있어도 각도가 바뀜
        self.update_look()

    def draw(self):
        """상태 머신에 그리기를 위임한다."""
        if self.hidden:
            return
        self.state_machine.draw()
