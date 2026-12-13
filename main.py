from pico2d import *

from core import sound
from core.camera import camera
from core.world import World
from objects.crosshair import Crosshair
from objects.day_cycle import DayCycle
from objects.escape import EscapeProgress
from objects.escape_hud import EscapeHud
from objects.extraction import EXTRACT_TIME, ExtractionZone
from objects.farming_hud import FarmingHud
from objects.game_over import GameOverScreen, format_time
from objects.hud import AmmoHud, GunPartsHud, StatusHud
from objects.inventory import ITEMS
from objects.inventory_ui import InventoryUI
from objects.laser import LaserSight
from objects.loot import describe, loot_spot, open_spot, take_from_spot
from objects.loot_panel import LootPanel
from objects.map_select import MapChoice, MapSelectUI, farming_cells
from objects.pause_menu import PauseMenu
from objects.player import HURT_FLASH_TIME, Player
from objects.soldier import FOOT_OFFSET as SOLDIER_FOOT_OFFSET, Soldier
from objects.tile_map import TileMap
from objects.title_screen import TitleScreen, _fill
from objects.vehicle import EscapeCar

WINDOW_W, WINDOW_H = 960, 720
OUTSIDE_MAP_COLOR = (12, 10, 9)   # 맵이 창보다 작을 때 맵 바깥(빈 곳)을 칠할 색
MAX_DT = 0.1                      # 창을 끌거나 멈칫해도 한 프레임에 이 이상 시간이 흐르지 않게

# 맵 목록 (F2로 순서대로 바꿔 가며 확인). 타일셋은 맵 JSON에 포함되어 있거나 tilesets/*.tsx를 참조한다
MAPS = [
    ('farm', 'resources/images/maps/farm_maps.json'),
    ('default', 'resources/images/maps/default_map.json'),
    ('farm_big', 'resources/images/maps/farm_big.json'),
    ('factory', 'resources/images/maps/factory.json'),
    ('harbor', 'resources/images/maps/harbor.json'),
]
START_MAP = 1  # 게임 시작 시 맵 (MAPS 인덱스, default_map = 기지)
BASE_MAP = 'default'    # 기지: 탈출 차량이 있고, 파밍 지역의 탈출 지점으로 돌아오는 맵

# 지역 이동 출구: 맵 이름 -> 도로가 맵 밖으로 이어지는 끝 칸 범위 [(왼쪽 열, 위쪽 행, 오른쪽 열, 아래쪽 행)]
# (Tiled 칸 좌표, 행은 위에서부터). 플레이어 발밑 충돌 박스가 이 칸에 들어가면 맵 선택 창이 뜬다.
# 플레이어는 스프라이트가 맵 밖으로 안 나가게 가장자리에서 1~2칸 앞에서 멈추므로, 출구는 가장자리에서
# 안쪽으로 몇 칸 깊게, 도로 양옆(갓길)까지 넓게 잡는다.
MAP_EXITS = {
    'default': [
        (9, 0, 14, 3),      # 위쪽 도로 끝 (도로 10~13열 + 양옆 1칸, 위에서 4줄)
        (0, 13, 2, 17),     # 왼쪽 도로 끝 (도로 14~16행 + 위아래 1칸, 왼쪽 3줄)
        (22, 13, 24, 17),   # 오른쪽 도로 끝 (도로 14~16행 + 위아래 1칸, 오른쪽 3줄)
    ],
}
# 탈출 지점: 맵 이름 -> 원 중심 칸 [(열, 행)]. 안에 EXTRACT_TIME초 머무르면 기지로 돌아간다.
# 시작 위치(맵 중앙)에서 걸어서 갈 수 있는, 주변 3x3칸이 빈 땅인 가장자리 칸 (도로 끝 등)
EXTRACTION_POINTS = {
    'farm_big': [(2, 24), (47, 13)],                # 왼쪽 큰길 끝 / 오른쪽 위 샛길
    'factory': [(24, 47), (47, 24)],                # 아래쪽 도로 끝 / 오른쪽 도로 끝
    'harbor': [(5, 45), (97, 45), (47, 92)],        # 서쪽 부두 / 동쪽 부두 / 남쪽 잔교
}
# 탈출 차량: 기지 맵의 이 칸(왼쪽 아래 칸)에 차 왼쪽 아래 모서리를 맞춘다 (도로 아래 왼쪽 공터)
CAR_CELL = (3, 20)

# 적 병사 배치: 맵 이름 -> 병사가 처음 서 있을 칸 [(열, 행)] (Tiled 칸 좌표, 행은 위에서부터)
# 각 병사는 이 칸 주변(반경 160px)을 배회한다. 시작 위치(맵 중앙)에서 충분히 떨어진 빈 땅에 둔다.
SOLDIER_SPAWNS = {
    'farm_big': [
        (8, 20),    # 왼쪽 위 헛간 앞마당
        (24, 10),   # 위쪽 길
        (38, 21),   # 오른쪽 위 집 앞
        (44, 32),   # 오른쪽 밭 옆
        (20, 40),   # 왼쪽 아래 창고 옆
    ],
    'factory': [(5, 37), (6, 26), (9, 10), (31, 39), (40, 10), (41, 36)],
    'harbor': [(26, 28), (28, 9), (63, 59), (72, 46), (74, 15), (75, 29), (85, 22), (93, 62)],
}

# 출구에서 고를 수 있는 지역: (MAPS 이름, 화면 이름, 설명 줄 목록). 차량 부품도 이 지역들의 파밍 지점에 놓인다
EXIT_DESTINATIONS = (
    ('farm_big', '빅팜', ('넓은 농장 지대.', '헛간과 창고가 흩어져 있다.')),
    ('factory', '공장', ('버려진 공장 단지.', '건물이 크고 통로가 좁다.')),
    ('harbor', '항구', ('바다를 낀 가장 넓은 지역.', '창고와 부두가 늘어서 있다.')),
)
REGION_NAMES = {key: title for key, title, _ in EXIT_DESTINATIONS}
LOOT_DIST = 40  # 플레이어 발밑에서 파밍 지점 칸까지 이 거리(px) 이내면 옆에 파밍 창이 뜬다
TRAVEL_FADE_TIME = 0.7     # 지역 이동 후 검은 화면에서 밝아지는 시간 (초)
HURT_EDGE = 70                 # 피격 시 붉게 칠하는 화면 가장자리 두께 (px)
HURT_ALPHA = 150               # 피격 직후 가장자리 붉은색 불투명도 (시간이 지나면 0까지)
DEBUG_DAMAGE = 25   # F4(테스트용)를 누르면 받는 피해 (사망/게임 오버 확인용)
ENDING_DRIVE_TIME = 2.0        # 엔딩: 차가 출발하고 결과 화면이 뜨기까지 (초)

GOLD = (240, 196, 80)
GREEN = (120, 240, 150)
RED = (215, 65, 60)
SUB = (170, 160, 145)


def load_map(world, player, path, old_map=None):
    """맵을 읽어 World에 넣고(이전 맵과 총알은 제거) 플레이어를 맵 중앙 근처 빈 곳에 세운다."""
    if old_map is not None:
        world.remove_object(old_map)
        for obj in old_map.map_objects:
            world.remove_object(obj)
    world.layers[World.LAYER_BULLET].clear()
    world.layers[World.LAYER_MONSTER].clear()   # 이전 맵의 적

    tile_map = TileMap(path)
    world.add_object(tile_map, World.LAYER_BG)                    # 바닥
    world.add_objects(tile_map.map_objects, World.LAYER_ITEM)     # 건물/소품/파밍 상자 (y축 정렬)
    camera.set_world_size(tile_map.width, tile_map.height)

    player.set_map(tile_map)  # 벽 충돌 판정 + 이동 영역
    player.x, player.y = find_spawn(tile_map, player)
    return tile_map


def find_spawn(tile_map, player):
    """맵 중앙에서 가장 가까운, 플레이어 충돌 박스가 벽에 걸리지 않는 칸 중심을 찾는다."""
    cx, cy = tile_map.width // 2, tile_map.height // 2
    tw, th = tile_map.tile_w, tile_map.tile_h
    for ring in range(max(tile_map.cols, tile_map.rows)):
        for dc in range(-ring, ring + 1):
            for dr in range(-ring, ring + 1):
                if max(abs(dc), abs(dr)) != ring:
                    continue
                x, y = cx + dc * tw, cy + dr * th
                if 0 < x < tile_map.width and 0 < y < tile_map.height and player.can_move_to(x, y):
                    return x, y
    return cx, cy


class Game:
    """게임 플레이 화면: World/Player/맵/HUD를 만들고 이벤트·update·draw를 처리한다.

    진행: 1일차 06:00 시작 -> 하루(DAY_LENGTH초)마다 차량 부품 하나가 파밍 지역 어딘가의 파밍 지점에 놓인다 ->
    부품을 주워 파밍 지역의 탈출 지점으로 기지에 돌아와 차량에 단다 -> 5개를 다 달고 시동 = 탈출 엔딩.
    7일이 지나도록 탈출하지 못하거나 체력이 0이 되면 게임 오버.
    """

    def __init__(self, map_index=START_MAP):
        self.world = World()

        self.player = Player()
        self.player.set_world(self.world)   # 총알 생성용
        self.world.add_object(self.player, World.LAYER_PLAYER)
        sound.listener = self.player        # 적 총소리 등은 플레이어와 멀수록 작게

        # 7일 / 차량 탈출 진행
        self.days = DayCycle()
        self.escape = EscapeProgress()
        self.part_cells = {key: farming_cells(dict(MAPS)[key]) for key in REGION_NAMES}  # 부품을 놓을 수 있는 칸
        self.kills = 0
        self.car = None             # 기지 맵에 있을 때만 EscapeCar
        self.zones = []             # 지금 맵의 탈출 지점
        self.extract_timer = 0.0    # 탈출 지점 안에 머문 시간

        self.map_index = map_index
        self.tile_map = load_map(self.world, self.player, MAPS[map_index][1])
        self.setup_map()

        self.crosshair = Crosshair(self.player)   # UI라서 World(y축 정렬)에 넣지 않고 맨 마지막에 직접 그린다
        self.ammo_hud = AmmoHud(self.player)      # 왼쪽 아래 탄약 표시 (UI)
        self.status_hud = StatusHud(self.player)  # 왼쪽 위 체력/스태미너/허기 막대 (UI)
        self.parts_hud = GunPartsHud(self.player, WINDOW_W, WINDOW_H)   # 오른쪽 아래 총기 파츠/능력치 (F3 켜기/끄기)
        self.escape_hud = EscapeHud(WINDOW_W, WINDOW_H)  # 오른쪽 위 날짜/차량 부품, 밤, 길잡이 화살표
        self.laser = LaserSight(self.player)      # 레이저 도트 파츠를 달았을 때만 보임 (y축 정렬 없이 월드 위에)
        self.inventory_ui = InventoryUI(self.player, WINDOW_W, WINDOW_H)   # I키 인벤토리 창 (맨 위에 그림)
        self.farming_hud = FarmingHud(WINDOW_W, WINDOW_H)   # 획득 알림
        self.loot_panel = LootPanel(WINDOW_W, WINDOW_H, self.inventory_ui)   # 가까운 파밍 지점 옆 내용물 창
        self.game_over = GameOverScreen(WINDOW_W, WINDOW_H)  # 결과 화면 (맨 위에 그림)
        self.pause = PauseMenu(WINDOW_W, WINDOW_H)           # ESC 일시 정지
        map_paths = dict(MAPS)
        self.map_select = MapSelectUI(WINDOW_W, WINDOW_H, [MapChoice(key, map_paths[key], title, desc)
                                                           for key, title, desc in EXIT_DESTINATIONS])
        self.exit_armed = True      # 출구 밖으로 나갔다 다시 들어와야 지역 이동 창이 또 열린다
        self.fade = 0.0             # 지역 이동 후 남은 밝아지기 시간
        self.skip_dt = False        # 맵을 읽느라 걸린 시간을 다음 프레임 dt에 넣지 않기
        self.play_time = 0.0    # 살아 있던 시간 (결과 화면의 생존 시간)
        self.cursor_shown = False   # 결과 화면에서 시스템 커서를 켰는지
        self.result = None          # None / 'dead' / 'timeup' / 'escaped'
        self.ending = False         # 시동을 걸어 엔딩 연출 중
        self.over_sound_played = False

        self.show_collision = False  # F1: 벽 칸 / 덩어리 / 실내 영역 / 피벗 / 파밍 지점 / 충돌 박스 디버그 표시

        self.start_day(1)
        sound.play_music('bgm_ambient')

    # ---------------- 이벤트 ----------------
    def handle_event(self, event):
        """이벤트를 처리한다. 결과 화면/일시 정지 창에서 버튼을 누르면 'RESTART' / 'TITLE' / 'QUIT'을 반환한다."""
        if self.result is not None:
            # 결과(사망/시간 초과/탈출) 후에는 게임 입력을 받지 않고 결과 화면만 입력을 받는다
            result = self.game_over.handle_event(event)
            if result:
                sound.play('click')
            return result
        if self.pause.is_open:
            result = self.pause.handle_event(event)
            if result:
                sound.play('click')
            if result == 'RESUME':
                self.close_pause()
                return None
            return result
        if self.ending:
            return None     # 차가 떠나는 동안은 입력 없음
        if self.map_select.is_open:
            # 지역 이동 창이 열린 동안에는 창만 입력을 받는다
            result = self.map_select.handle_event(event)
            if result == 'CANCEL':
                self.close_map_select()
            elif isinstance(result, MapChoice):
                sound.play('click')
                self.travel(result)
            return None
        taken, index = self.loot_panel.handle_event(event)
        if taken:
            # 파밍 창 위에서 누른 마우스 버튼은 사격/조준/인벤토리 대신 파밍 창이 받는다 (우클릭 = 가져가기)
            if index is not None:
                self.take_loot(index)
            return None
        if event.type == SDL_KEYDOWN and event.key == SDLK_F1:
            self.show_collision = not self.show_collision
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F3:
            self.parts_hud.toggle()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F4:
            self.player.take_damage(DEBUG_DAMAGE)   # (테스트용) 체력 깎기
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F2:
            self.change_map((self.map_index + 1) % len(MAPS))
        elif event.type == SDL_KEYDOWN and event.key == SDLK_m:
            muted = sound.toggle_mute()
            self.farming_hud.show('소리 끔' if muted else '소리 켬')
        elif event.type == SDL_KEYDOWN and event.key == SDLK_i:
            self.toggle_inventory()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_e:
            self.interact()     # 차량 근처면 부품 장착/시동, 아니면 파밍 창 전부 가져가기 (인벤토리를 연 채로도)
        elif self.inventory_ui.is_open:
            self.inventory_ui.handle_event(event)   # 창이 열린 동안에는 플레이어가 입력을 받지 않는다
        else:
            self.world.handle_event(event)
        return None

    def on_escape(self):
        """ESC: 결과 화면이면 'QUIT'(종료). 열린 창이 있으면 닫고, 없으면 일시 정지 창을 열고 닫는다."""
        if self.result is not None:
            return 'QUIT'
        if self.ending:
            return None
        if self.pause.is_open:
            self.close_pause()
        elif self.map_select.is_open:
            self.close_map_select()
        elif self.inventory_ui.is_open:
            self.close_inventory()
        elif not self.player.dead:
            self.open_pause()
        return None

    def open_pause(self):
        self.player.release_inputs()
        self.pause.open()
        show_cursor()

    def close_pause(self):
        self.pause.close()
        hide_cursor()
        self.skip_dt = True

    # ---------------- 맵 ----------------
    @property
    def map_key(self):
        return MAPS[self.map_index][0]

    def change_map(self, index):
        """MAPS[index] 맵을 불러와 플레이어를 그 맵에 세운다 (이전 맵/총알/차량/탈출 지점은 지운다)."""
        if self.car is not None:
            self.world.remove_object(self.car)
            self.car = None
        for zone in self.zones:
            self.world.remove_object(zone)
        self.zones = []
        self.map_index = index
        self.tile_map = load_map(self.world, self.player, MAPS[index][1], self.tile_map)
        self.setup_map()
        self.exit_armed = True
        self.skip_dt = True

    def setup_map(self):
        """지금 맵의 출구, 병사, 탈출 지점, 차량, 놓인 차량 부품을 준비한다."""
        self.exit_rects = self.build_exit_rects()
        self.spawn_soldiers()
        self.extract_timer = 0.0
        for col, row in EXTRACTION_POINTS.get(self.map_key, []):
            l, b, r, t = self.tile_map.cell_rect(col, row)
            zone = ExtractionZone((l + r) / 2, (b + t) / 2)
            self.zones.append(zone)
            self.world.add_object(zone, World.LAYER_BG)     # 타일맵 다음 = 바닥 위, 캐릭터 아래
        if self.map_key == BASE_MAP:
            l, b, _, _ = self.tile_map.cell_rect(*CAR_CELL)
            self.car = EscapeCar(0, b, self.escape)
            self.car.x = l + self.car.w / 2
            self.car.block_cells(self.tile_map)
            self.world.add_object(self.car, World.LAYER_ITEM)
        self.place_parts()

    def place_parts(self):
        """이 맵에 놓인 차량 부품을 해당 파밍 지점 내용물에 넣는다 (맵을 다시 와도 부품은 그대로 있다)."""
        for part in self.escape.pending_on(self.map_key):
            spot = self.spot_at(part.col, part.row)
            if spot is None:
                continue
            open_spot(spot)
            if all(item_id != part.item_id for item_id, _ in spot.items):
                spot.items.append((part.item_id, 1))

    def spot_at(self, col, row):
        return next((s for s in self.tile_map.farming_spots if (s.col, s.row) == (col, row)), None)

    def spawn_soldiers(self):
        """지금 맵의 SOLDIER_SPAWNS 칸마다 병사를 세운다 (발밑이 칸 중심)."""
        for col, row in SOLDIER_SPAWNS.get(self.map_key, []):
            l, b, r, t = self.tile_map.cell_rect(col, row)
            soldier = Soldier((l + r) / 2, (b + t) / 2 + SOLDIER_FOOT_OFFSET, self.world, self.tile_map,
                              target=self.player)
            self.world.add_object(soldier, World.LAYER_MONSTER)

    def travel(self, choice):
        """지역 이동 창에서 고른 맵으로 이동하고 화면을 검은색에서 밝아지게 한다."""
        index = [name for name, _ in MAPS].index(choice.key)
        self.close_map_select()
        self.change_map(index)
        self.fade = TRAVEL_FADE_TIME
        self.farming_hud.show(f'{choice.title}에 도착했습니다')
        if self.escape.pending_on(choice.key):
            self.farming_hud.show('이 지역 어딘가에 차량 부품이 있다 (금색 화살표)', color=GOLD)
        self.farming_hud.show('초록 탈출 지점에서 3초 버티면 기지로 돌아간다', color=GREEN)

    # ---------------- 7일 ----------------
    def start_day(self, day):
        """새 날: 알림 + 오늘의 차량 부품을 파밍 지역 어딘가의 파밍 지점에 놓는다."""
        sound.play('day_start')
        if day == 1:
            self.farming_hud.show('7일 안에 차량 부품 5개를 모아 기지의 차를 고쳐 탈출하라', color=GOLD, duration=6)
        else:
            self.farming_hud.show(f'{day}일차 아침이 밝았다 (남은 날 {self.days.days_left}일)', duration=4)
        part = self.escape.spawn_daily(self.player.inventory, self.part_cells, day)
        if part is not None:
            self.farming_hud.show(f'무전: {REGION_NAMES[part.map_key]}에서 {ITEMS[part.item_id].name} 신호가 잡혔다',
                                  color=GOLD, duration=6)
            if part.map_key == self.map_key:
                self.place_parts()
        self.update_badges()

    def update_badges(self):
        """지역 이동 카드에 차량 부품이 놓인 지역을 표시한다."""
        for choice in self.map_select.choices:
            n = len(self.escape.pending_on(choice.key))
            choice.badge = (f'★ 차량 부품 신호 {n}개' if n > 1 else '★ 차량 부품 신호') if n else None

    def update_days(self, dt):
        for name, day in self.days.update(dt):
            if name == 'NEW_DAY':
                self.start_day(day)
            elif name == 'LAST_NIGHT':
                self.farming_hud.show('마지막 밤이 다가온다. 서둘러 탈출하자!', warn=True, duration=5)
            elif name == 'TIME_UP':
                self.show_result('timeup')

    def sync_parts(self):
        """가방에 들어온 차량 부품 알림 (파밍 창에서 가져온 경우 모두)."""
        got = self.escape.sync(self.player.inventory)
        for part in got:
            sound.play('pickup_special')
            self.loot_message(f'{ITEMS[part.item_id].name} 획득! 기지로 돌아가 차량에 달자', color=GOLD)
        if got:
            self.update_badges()

    # ---------------- 탈출 지점 ----------------
    def update_extraction(self, dt):
        """플레이어 발밑이 탈출 지점 안에 EXTRACT_TIME초 머무르면 기지로 돌아간다 (나가면 처음부터)."""
        inside = None
        if not self.player.dead and not self.map_select.is_open:
            inside = next((z for z in self.zones if z.contains(self.player.x, self.player.sort_y)), None)
        for zone in self.zones:
            zone.active = zone is inside
        if inside is None:
            self.extract_timer = 0.0
            return
        before = self.extract_timer
        self.extract_timer += dt
        if int(before) != int(self.extract_timer):
            sound.play('extract_tick')
        if self.extract_timer >= EXTRACT_TIME:
            self.extract()

    def extract(self):
        sound.play('extract')
        if self.inventory_ui.is_open:
            self.close_inventory()
        self.change_map([name for name, _ in MAPS].index(BASE_MAP))
        self.fade = TRAVEL_FADE_TIME
        self.farming_hud.show('기지로 귀환했습니다', color=GREEN)
        if any(self.player.inventory.count(i) for i in self.escape.missing()):
            self.farming_hud.show('차량 옆에서 E를 눌러 부품을 달자', color=GOLD)

    # ---------------- 차량 / 엔딩 ----------------
    def interact(self):
        """E: 차량 근처면 부품 장착 / 시동, 아니면 파밍 창의 아이템 전부 가져가기."""
        if self.car is not None and self.car.is_near(self.player.x, self.player.sort_y):
            self.use_car()
        else:
            self.try_loot()

    def use_car(self):
        if self.escape.is_complete:
            self.start_ending()
            return
        done = self.escape.install_from(self.player.inventory)
        if not done:
            self.loot_message('장착할 차량 부품이 없습니다', warn=True)
            return
        sound.play('install')
        self.loot_message('장착: ' + ', '.join(ITEMS[i].name for i in done), color=GREEN)
        if self.escape.is_complete:
            sound.play('pickup_special')
            self.loot_message('차량 수리 완료! 한 번 더 E를 눌러 시동을 걸자', color=GOLD)

    def start_ending(self):
        """시동: 플레이어가 차에 타고(숨김) 차가 떨리다가 오른쪽으로 달려 나간다."""
        if self.inventory_ui.is_open:
            self.close_inventory()
        self.player.release_inputs()
        self.player.hidden = True
        self.ending = True
        self.car.start_engine()
        sound.stop_music()
        sound.play('engine')

    def update_ending(self):
        if self.result is None and self.car.gone_time >= ENDING_DRIVE_TIME:
            self.show_result('escaped')

    def show_result(self, kind):
        """결과 화면 문구를 정한다: 'dead' / 'timeup' / 'escaped'."""
        self.result = kind
        self.player.release_inputs()
        if self.inventory_ui.is_open:
            self.close_inventory()
        if self.pause.is_open:
            self.pause.close()
        if self.map_select.is_open:
            self.map_select.close()
        d = self.days
        stats = (f'생존 시간  {format_time(self.play_time)}      처치한 적  {self.kills}명', SUB)
        parts = (f'장착한 차량 부품  {len(self.escape.installed)} / {len(self.escape.part_ids)}', SUB)
        sound.stop_music()
        if kind == 'escaped':
            self.game_over.configure('탈출 성공!', GOLD, [
                (f'{d.day}일차 {d.clock_text()}, 고친 차를 타고 마을을 빠져나갔다.', (235, 235, 235)),
                (f'기한을 {d.days_left - 1}일 남기고 탈출했다.' if d.days_left > 1 else '마지막 날, 아슬아슬하게 탈출했다.',
                 SUB),
                stats,
            ], dim_color=(6, 6, 4))
            sound.play('victory')
            self.over_sound_played = True
        elif kind == 'timeup':
            self.game_over.configure('7일이 지났다', RED, [
                ('기한 안에 차를 고치지 못해 마을에 갇혔다.', (235, 235, 235)), parts, stats])
        else:
            self.game_over.configure('사망했습니다', RED, [
                (f'{d.day}일차 {d.clock_text()}에 쓰러졌다.', (235, 235, 235)), parts, stats])

    def result_ready(self):
        """결과 화면이 어두워지기 시작해도 되면 True."""
        if self.result == 'dead':
            return self.player.death_finished
        return True

    # ---------------- 그리기 보조 ----------------
    def draw_hurt_flash(self):
        """총에 맞으면 화면 가장자리를 붉게 칠했다가 서서히 지운다 (안쪽으로 갈수록 옅게 3겹)."""
        t = self.player.hurt_timer / HURT_FLASH_TIME
        if t <= 0:
            return
        for i in range(3):
            a = int(HURT_ALPHA * t * (1.0 - i * 0.3))
            e = HURT_EDGE * (i + 1) // 3
            color = (170, 10, 10, max(0, a // 3))
            _fill(0, 0, WINDOW_W, e, color)
            _fill(0, WINDOW_H - e, WINDOW_W, WINDOW_H, color)
            _fill(0, e, e, WINDOW_H - e, color)
            _fill(WINDOW_W - e, e, WINDOW_W, WINDOW_H - e, color)

    def waypoint_targets(self):
        """길잡이 화살표 목표 [(x, y, 색)]: 이 맵의 차량 부품(금색), 가장 가까운 탈출 지점(초록),
        기지에서는 달 부품이 있거나 수리가 끝났을 때 차량(금색)."""
        targets = []
        for part in self.escape.pending_on(self.map_key):
            spot = self.spot_at(part.col, part.row)
            if spot is not None:
                targets.append((spot.x, spot.y, 'gold'))
        if self.zones:
            px, py = self.player.x, self.player.sort_y
            z = min(self.zones, key=lambda z: (z.x - px) ** 2 + (z.y - py) ** 2)
            targets.append((z.x, z.y, 'green'))
        if self.car is not None and (self.escape.is_complete or
                                     any(self.player.inventory.count(i) for i in self.escape.missing())):
            targets.append((self.car.x, self.car.bottom + self.car.h, 'gold'))
        return targets

    def build_exit_rects(self):
        """지금 맵의 출구 칸 범위를 월드 좌표 사각형 (l, b, r, t) 목록으로 바꾼다."""
        rects = []
        for c0, r0, c1, r1 in MAP_EXITS.get(self.map_key, []):
            l, b, _, _ = self.tile_map.cell_rect(c0, r1)
            _, _, r, t = self.tile_map.cell_rect(c1, r0)
            rects.append((l, b, r, t))
        return rects

    def at_exit(self):
        """플레이어 발밑 충돌 박스가 출구 칸에 걸쳐 있으면 True."""
        hl, hb, hr, ht = self.player.get_hitbox()
        return any(hl < r and l < hr and hb < t and b < ht for l, b, r, t in self.exit_rects)

    def draw_exit_debug(self):
        """F1 디버그: 출구 칸 (초록)."""
        for l, b, r, t in self.exit_rects:
            draw_rectangle(l - camera.x + 2, b - camera.y + 2, r - camera.x - 3, t - camera.y - 3, 0, 255, 0)

    def open_map_select(self):
        """출구에 들어가면 지역 이동 창을 연다. 플레이어 입력을 멈추고 시스템 커서를 보여 준다."""
        if self.inventory_ui.is_open:
            self.inventory_ui.close()
        self.player.release_inputs()
        self.map_select.open()
        self.exit_armed = False
        show_cursor()

    def close_map_select(self):
        """취소: 창만 닫는다. 출구 칸에서 벗어났다가 다시 들어오면 또 열린다."""
        self.map_select.close()
        hide_cursor()

    def close_window(self):
        """열린 창(지역 이동 / 인벤토리)이 있으면 닫고 True, 없으면 False."""
        if self.map_select.is_open:
            self.close_map_select()
            return True
        if self.inventory_ui.is_open:
            self.close_inventory()
            return True
        return False

    def update_exit(self):
        """출구 칸에 들어가면 지역 이동 창을 연다 (나갔다 들어올 때마다 한 번)."""
        if self.player.dead or self.result is not None:
            if self.map_select.is_open:
                self.map_select.close()
            return
        inside = self.at_exit()
        if not inside:
            self.exit_armed = True
        elif self.exit_armed and not self.map_select.is_open:
            self.open_map_select()

    def toggle_inventory(self):
        """인벤토리 창을 열고 닫는다. 열 때는 플레이어 입력을 멈추고 시스템 커서를 보여 준다."""
        if self.inventory_ui.is_open:
            self.close_inventory()
        else:
            self.player.release_inputs()
            self.inventory_ui.open()
            show_cursor()

    def nearby_spot(self):
        """플레이어 발밑 근처의 파밍 지점 (없으면 None). 빈 지점도 반환한다 (창에 '비어 있음')."""
        return self.tile_map.farming_spot_near(self.player.x, self.player.sort_y, LOOT_DIST)

    def loot_message(self, text, warn=False, color=None):
        """파밍 알림: 인벤토리가 열려 있으면 창 아래 줄에, 아니면 화면 위쪽에."""
        if self.inventory_ui.is_open:
            self.inventory_ui.notify(text)
        else:
            self.farming_hud.show(text, warn, color)

    def try_loot(self):
        """E: 파밍 창에 보이는 지점의 내용물을 전부 인벤토리에 넣는다."""
        spot = self.loot_panel.spot
        if spot is None or spot.is_empty:
            return
        gained, left_over = loot_spot(spot, self.player.inventory)
        if gained:
            sound.play('pickup')
            self.loot_message('획득: ' + describe(gained))
        if left_over:
            self.loot_message('가방이 가득 차서 일부를 챙기지 못했습니다', warn=True)

    def take_loot(self, index):
        """파밍 창에서 우클릭한 칸의 아이템을 인벤토리로 가져오고 알림을 띄운다."""
        spot = self.loot_panel.spot
        if spot is None or not 0 <= index < len(spot.items):
            return
        item_id = spot.items[index][0]
        gained, left_over = take_from_spot(spot, index, self.player.inventory)
        if gained:
            sound.play('pickup')
            self.loot_message('획득: ' + describe([(item_id, gained)]))
        if left_over:
            self.loot_message('가방이 가득 차서 일부를 챙기지 못했습니다', warn=True)

    def close_inventory(self):
        self.inventory_ui.close()
        hide_cursor()   # 게임 중에는 시스템 커서 대신 Crosshair를 그린다

    def count_kills(self):
        for soldier in self.world.layers[World.LAYER_MONSTER]:
            if getattr(soldier, 'dead', False) and not getattr(soldier, 'counted', False):
                soldier.counted = True
                self.kills += 1

    # ---------------- 갱신 ----------------
    def update(self, dt):
        if self.skip_dt:
            dt, self.skip_dt = 0.0, False
        if self.pause.is_open:
            return      # 일시 정지: 시간(7일 시계 포함)이 흐르지 않는다
        self.fade = max(0.0, self.fade - dt)
        self.world.update(dt)
        self.count_kills()
        if self.player.dead and self.result is None:
            self.show_result('dead')
        if self.result is not None:
            self.game_over.survived = self.play_time
            self.game_over.update(dt, self.result_ready())
            if self.game_over.is_shown and not self.over_sound_played:
                sound.play('game_over')
                self.over_sound_played = True
            if self.game_over.is_ready and not self.cursor_shown:
                show_cursor()               # 버튼을 누를 수 있게 시스템 커서를 보여 준다
                self.cursor_shown = True
        else:
            self.play_time += dt
            if not self.ending:
                self.update_days(dt)
        if self.ending:
            self.update_ending()
            camera.follow(min(self.car.x, self.tile_map.width), self.car.y)   # 떠나는 차를 따라간다
        else:
            self.tile_map.update_occlusion(self.player.x, self.player.sort_y)  # 건물 안이면 플레이어를 건물 위에 그림
            camera.follow(*self.player.camera_target())   # 배율 조준 중이면 마우스 쪽으로 더 본다
        self.crosshair.update(dt)
        self.inventory_ui.update(dt)
        self.status_hud.update(dt)
        self.escape_hud.update(dt)
        self.sync_parts()
        self.update_loot_panel()
        self.farming_hud.update(dt)
        if self.result is None and not self.ending:
            self.update_exit()
            self.update_extraction(dt)

    def update_loot_panel(self):
        """가까운 파밍 지점이 있으면 내용물을 정하고(처음 한 번) 그 옆에 파밍 창을 띄운다."""
        spot = None if (self.player.dead or self.ending or self.result) else self.nearby_spot()
        if spot is not None:
            open_spot(spot)
        ui = self.inventory_ui
        beside = (ui.l, ui.b, ui.r, ui.t) if ui.is_open else None   # 인벤토리를 열면 그 오른쪽에 붙인다
        self.loot_panel.set_spot(spot, self.player.x, beside)

    def draw(self):
        # 맵 바깥은 pico2d 기본 배경(회색 격자) 대신 어두운 색으로 덮는다
        draw_rectangle(0, 0, WINDOW_W, WINDOW_H, *OUTSIDE_MAP_COLOR, 255, True)
        self.world.draw()
        self.laser.draw()
        light = self.car if self.ending else self.player     # 밤에 밝게 보이는 곳 (엔딩에서는 떠나는 차)
        self.escape_hud.draw_night(self.days.darkness(), light.x - camera.x, light.y - camera.y)
        if self.show_collision:
            self.tile_map.draw_debug()
            self.draw_exit_debug()
            self.player.draw_hitbox()
        playing = self.result is None and not self.ending
        if playing:
            self.escape_hud.draw_waypoints(self.waypoint_targets(), self.player.x, self.player.y)
            if self.car is not None and self.car.is_near(self.player.x, self.player.sort_y):
                self.escape_hud.draw_car_panel(self.car, self.escape, self.player.inventory)
            if self.extract_timer > 0:
                self.escape_hud.draw_extract_bar(self.extract_timer)
        self.ammo_hud.draw()
        self.status_hud.draw()
        self.parts_hud.draw()
        self.escape_hud.draw_panel(self.days, self.escape, self.player.inventory, self.map_key == BASE_MAP,
                                   self.ending)
        self.farming_hud.draw()
        if self.inventory_ui.is_open:
            self.inventory_ui.draw()
            self.loot_panel.draw()          # 인벤토리 창 옆 (어둡게 덮지 않게 창 다음에)
            self.inventory_ui.draw_overlay()    # 끌고 있는 아이템 / 툴팁은 파밍 창보다 위에
        else:
            self.loot_panel.draw()
            if playing and not self.player.dead and not self.map_select.is_open and not self.pause.is_open:
                self.crosshair.draw()       # 죽거나 창이 열리면 조준선을 숨긴다
        self.draw_hurt_flash()
        self.map_select.draw()
        if self.fade > 0:
            _fill(0, 0, WINDOW_W, WINDOW_H, (0, 0, 0, int(255 * self.fade / TRAVEL_FADE_TIME)))
        self.pause.draw(f'{self.days.day}일차 {self.days.clock_text()}   차량 부품 '
                        f'{len(self.escape.installed)} / {len(self.escape.part_ids)} 장착   처치 {self.kills}명')
        self.game_over.draw()


def main():
    """캔버스를 열고 메인 루프(이벤트 -> update -> draw)를 실행한다."""
    open_canvas(WINDOW_W, WINDOW_H)
    # 텍스트 입력(IME) 끄기: 달리기(Shift) 중 Space를 누르면 Shift+Space로 한/영이 전환되어
    # 한글 모드에서 WASD 키 입력을 IME가 가로채 캐릭터가 움직이지 않는 문제 방지
    SDL_StopTextInput()
    sound.init()

    title = TitleScreen(WINDOW_W, WINDOW_H)   # 처음에는 메인 화면에서 시작
    game = None                               # [게임 시작]을 누르면 Game을 만든다
    sound.play_music('bgm_ambient')

    def new_game():
        g = Game()
        hide_cursor()   # 게임 중에는 시스템 커서 대신 Crosshair를 직접 그린다
        return g

    running = True
    prev_time = get_time()
    while running:
        now = get_time()
        dt = min(now - prev_time, MAX_DT)
        prev_time = now

        for event in get_events():
            if event.type == SDL_QUIT:
                running = False
            elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
                if game is None:
                    running = False
                elif game.on_escape() == 'QUIT':
                    running = False
            elif game is None:
                if title.handle_event(event) == 'START':
                    sound.play('click')
                    game = new_game()
                    prev_time = get_time()   # 맵 로딩 시간이 다음 프레임 dt에 들어가지 않게
            else:
                result = game.handle_event(event)
                if result == 'RESTART':     # 결과 화면 -> 처음부터 다시
                    sound.stop_all()
                    game = new_game()
                    prev_time = get_time()
                elif result == 'TITLE':     # 결과 화면 / 일시 정지 -> 메인 화면
                    sound.stop_all()
                    game = None
                    show_cursor()
                    sound.play_music('bgm_ambient')
                elif result == 'QUIT':
                    running = False
                if game is None or result:
                    break   # 화면이 바뀌었으면 남은 이벤트는 버린다

        clear_canvas()
        if game is None:
            title.update(dt)
            title.draw()
        else:
            game.update(dt)
            game.draw()
        update_canvas()
        delay(0.01)

    close_canvas()


if __name__ == '__main__':
    main()
