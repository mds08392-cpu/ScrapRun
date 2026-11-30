from pico2d import *

from core.camera import camera
from core.world import World
from objects.crosshair import Crosshair
from objects.farming_hud import FarmingHud
from objects.game_over import GameOverScreen
from objects.hud import AmmoHud, GunPartsHud, StatusHud
from objects.inventory_ui import InventoryUI
from objects.laser import LaserSight
from objects.loot import describe, loot_spot, open_spot, take_from_spot
from objects.loot_panel import LootPanel
from objects.map_select import MapChoice, MapSelectUI
from objects.player import HURT_FLASH_TIME, Player
from objects.soldier import FOOT_OFFSET as SOLDIER_FOOT_OFFSET, Soldier
from objects.tile_map import TileMap
from objects.title_screen import TitleScreen, _fill

WINDOW_W, WINDOW_H = 960, 720
OUTSIDE_MAP_COLOR = (12, 10, 9)   # 맵이 창보다 작을 때 맵 바깥(빈 곳)을 칠할 색

# 맵 목록 (F2로 순서대로 바꿔 가며 확인). 타일셋은 맵 JSON에 포함되어 있거나 tilesets/*.tsx를 참조한다
MAPS = [
    ('farm', 'resources/images/maps/farm_maps.json'),
    ('default', 'resources/images/maps/default_map.json'),
    ('farm_big', 'resources/images/maps/farm_big.json'),
    ('factory', 'resources/images/maps/factory.json'),
    ('harbor', 'resources/images/maps/harbor.json'),
]
START_MAP = 1  # 게임 시작 시 맵 (MAPS 인덱스, default_map)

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
}

# 출구에서 고를 수 있는 지역: (MAPS 이름, 화면 이름, 설명 줄 목록)
EXIT_DESTINATIONS = (
    ('farm_big', '빅팜', ('넓은 농장 지대.', '헛간과 창고가 흩어져 있다.')),
    ('factory', '공장', ('버려진 공장 단지.', '건물이 크고 통로가 좁다.')),
    ('harbor', '항구', ('바다를 낀 가장 넓은 지역.', '창고와 부두가 늘어서 있다.')),
)
LOOT_DIST = 40  # 플레이어 발밑에서 파밍 지점 칸까지 이 거리(px) 이내면 옆에 파밍 창이 뜬다
TRAVEL_FADE_TIME = 0.7     # 지역 이동 후 검은 화면에서 밝아지는 시간 (초)
HURT_EDGE = 70                 # 피격 시 붉게 칠하는 화면 가장자리 두께 (px)
HURT_ALPHA = 150               # 피격 직후 가장자리 붉은색 불투명도 (시간이 지나면 0까지)
DEBUG_DAMAGE = 25   # F4(테스트용)를 누르면 받는 피해 (사망/게임 오버 확인용, 적 구현 전 임시)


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
    """게임 플레이 화면: World/Player/맵/HUD를 만들고 이벤트·update·draw를 처리한다."""

    def __init__(self, map_index=START_MAP):
        self.world = World()

        self.player = Player()
        self.player.set_world(self.world)   # 총알 생성용
        self.world.add_object(self.player, World.LAYER_PLAYER)

        self.map_index = map_index
        self.tile_map = load_map(self.world, self.player, MAPS[map_index][1])
        self.exit_rects = self.build_exit_rects()
        self.spawn_soldiers()

        self.crosshair = Crosshair(self.player)   # UI라서 World(y축 정렬)에 넣지 않고 맨 마지막에 직접 그린다
        self.ammo_hud = AmmoHud(self.player)      # 왼쪽 아래 탄약 표시 (UI)
        self.status_hud = StatusHud(self.player)  # 왼쪽 위 체력/스태미너/허기 막대 (UI)
        self.parts_hud = GunPartsHud(self.player, WINDOW_W, WINDOW_H)   # 오른쪽 아래 총기 파츠/능력치 (F3 켜기/끄기)
        self.laser = LaserSight(self.player)      # 레이저 도트 파츠를 달았을 때만 보임 (y축 정렬 없이 월드 위에)
        self.inventory_ui = InventoryUI(self.player, WINDOW_W, WINDOW_H)   # I키 인벤토리 창 (맨 위에 그림)
        self.farming_hud = FarmingHud(WINDOW_W, WINDOW_H)   # 획득 알림
        self.loot_panel = LootPanel(WINDOW_W, WINDOW_H, self.inventory_ui)   # 가까운 파밍 지점 옆 내용물 창
        self.game_over = GameOverScreen(WINDOW_W, WINDOW_H)  # 사망 후 화면 (맨 위에 그림)
        map_paths = dict(MAPS)
        self.map_select = MapSelectUI(WINDOW_W, WINDOW_H, [MapChoice(key, map_paths[key], title, desc)
                                                           for key, title, desc in EXIT_DESTINATIONS])
        self.exit_armed = True      # 출구 밖으로 나갔다 다시 들어와야 지역 이동 창이 또 열린다
        self.fade = 0.0             # 지역 이동 후 남은 밝아지기 시간
        self.skip_dt = False        # 맵을 읽느라 걸린 시간을 다음 프레임 dt에 넣지 않기
        self.play_time = 0.0    # 살아 있던 시간 (게임 오버 화면의 생존 시간)
        self.cursor_shown = False   # 게임 오버 화면에서 시스템 커서를 켰는지

        self.show_collision = False  # F1: 벽 칸 / 덩어리 / 실내 영역 / 피벗 / 파밍 지점 / 충돌 박스 디버그 표시

    def handle_event(self, event):
        """이벤트를 처리한다. 게임 오버 화면에서 버튼을 누르면 'RESTART' / 'TITLE'을 반환한다."""
        if self.player.dead:
            # 사망 후에는 게임 입력(이동/인벤토리/파밍/맵 전환)을 받지 않고 게임 오버 화면만 입력을 받는다
            return self.game_over.handle_event(event)
        if self.map_select.is_open:
            # 지역 이동 창이 열린 동안에는 창만 입력을 받는다
            result = self.map_select.handle_event(event)
            if result == 'CANCEL':
                self.close_map_select()
            elif isinstance(result, MapChoice):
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
        elif event.type == SDL_KEYDOWN and event.key == SDLK_i:
            self.toggle_inventory()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_e:
            self.try_loot()     # 인벤토리를 연 채로도 E = 파밍 창 전부 가져가기
        elif self.inventory_ui.is_open:
            self.inventory_ui.handle_event(event)   # 창이 열린 동안에는 플레이어가 입력을 받지 않는다
        else:
            self.world.handle_event(event)

    def change_map(self, index):
        """MAPS[index] 맵을 불러와 플레이어를 그 맵에 세운다 (이전 맵/총알은 지운다)."""
        self.map_index = index
        self.tile_map = load_map(self.world, self.player, MAPS[index][1], self.tile_map)
        self.exit_rects = self.build_exit_rects()
        self.spawn_soldiers()
        self.exit_armed = True
        self.skip_dt = True

    def spawn_soldiers(self):
        """지금 맵의 SOLDIER_SPAWNS 칸마다 병사를 세운다 (발밑이 칸 중심)."""
        for col, row in SOLDIER_SPAWNS.get(MAPS[self.map_index][0], []):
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

    def build_exit_rects(self):
        """지금 맵의 출구 칸 범위를 월드 좌표 사각형 (l, b, r, t) 목록으로 바꾼다."""
        rects = []
        for c0, r0, c1, r1 in MAP_EXITS.get(MAPS[self.map_index][0], []):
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
        """ESC: 열린 창(지역 이동 / 인벤토리)이 있으면 닫고 True, 없으면 False."""
        if self.map_select.is_open:
            self.close_map_select()
            return True
        if self.inventory_ui.is_open:
            self.close_inventory()
            return True
        return False

    def update_exit(self):
        """출구 칸에 들어가면 지역 이동 창을 연다 (나갔다 들어올 때마다 한 번)."""
        if self.player.dead:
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

    def loot_message(self, text, warn=False):
        """파밍 알림: 인벤토리가 열려 있으면 창 아래 줄에, 아니면 화면 위쪽에."""
        if self.inventory_ui.is_open:
            self.inventory_ui.notify(text)
        else:
            self.farming_hud.show(text, warn)

    def try_loot(self):
        """E: 파밍 창에 보이는 지점의 내용물을 전부 인벤토리에 넣는다."""
        spot = self.loot_panel.spot
        if spot is None or spot.is_empty:
            return
        gained, left_over = loot_spot(spot, self.player.inventory)
        if gained:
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
            self.loot_message('획득: ' + describe([(item_id, gained)]))
        if left_over:
            self.loot_message('가방이 가득 차서 일부를 챙기지 못했습니다', warn=True)

    def close_inventory(self):
        self.inventory_ui.close()
        hide_cursor()   # 게임 중에는 시스템 커서 대신 Crosshair를 그린다

    def update(self, dt):
        if self.skip_dt:
            dt, self.skip_dt = 0.0, False
        self.fade = max(0.0, self.fade - dt)
        self.world.update(dt)
        if self.player.dead:
            if self.inventory_ui.is_open:
                self.close_inventory()      # 인벤토리를 연 채로 죽으면 창을 닫는다
            self.game_over.survived = self.play_time
            self.game_over.update(dt, self.player.death_finished)
            if self.game_over.is_ready and not self.cursor_shown:
                show_cursor()               # 버튼을 누를 수 있게 시스템 커서를 보여 준다
                self.cursor_shown = True
        else:
            self.play_time += dt
        self.tile_map.update_occlusion(self.player.x, self.player.sort_y)  # 건물 안이면 플레이어를 건물 위에 그림
        camera.follow(*self.player.camera_target())   # 배율 조준 중이면 마우스 쪽으로 더 본다
        self.crosshair.update(dt)
        self.inventory_ui.update(dt)
        self.status_hud.update(dt)
        self.update_loot_panel()
        self.farming_hud.update(dt)
        self.update_exit()

    def update_loot_panel(self):
        """가까운 파밍 지점이 있으면 내용물을 정하고(처음 한 번) 그 옆에 파밍 창을 띄운다."""
        spot = None if self.player.dead else self.nearby_spot()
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
        if self.show_collision:
            self.tile_map.draw_debug()
            self.draw_exit_debug()
            self.player.draw_hitbox()
        self.ammo_hud.draw()
        self.status_hud.draw()
        self.parts_hud.draw()
        self.farming_hud.draw()
        if self.inventory_ui.is_open:
            self.inventory_ui.draw()
            self.loot_panel.draw()          # 인벤토리 창 옆 (어둡게 덮지 않게 창 다음에)
            self.inventory_ui.draw_overlay()    # 끌고 있는 아이템 / 툴팁은 파밍 창보다 위에
        else:
            self.loot_panel.draw()
            if not self.player.dead and not self.map_select.is_open:
                self.crosshair.draw()       # 죽거나 지역 이동 창이 열리면 조준선을 숨긴다
        self.draw_hurt_flash()
        self.map_select.draw()
        if self.fade > 0:
            _fill(0, 0, WINDOW_W, WINDOW_H, (0, 0, 0, int(255 * self.fade / TRAVEL_FADE_TIME)))
        self.game_over.draw()


def main():
    """캔버스를 열고 메인 루프(이벤트 -> update -> draw)를 실행한다."""
    open_canvas(WINDOW_W, WINDOW_H)
    # 텍스트 입력(IME) 끄기: 달리기(Shift) 중 Space를 누르면 Shift+Space로 한/영이 전환되어
    # 한글 모드에서 WASD 키 입력을 IME가 가로채 캐릭터가 움직이지 않는 문제 방지
    SDL_StopTextInput()

    title = TitleScreen(WINDOW_W, WINDOW_H)   # 처음에는 메인 화면에서 시작
    game = None                               # [게임 시작]을 누르면 Game을 만든다

    running = True
    prev_time = get_time()
    while running:
        now = get_time()
        dt = now - prev_time
        prev_time = now

        for event in get_events():
            if event.type == SDL_QUIT:
                running = False
            elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
                if game is None or not game.close_window():   # 창이 열려 있으면 ESC는 창만 닫는다
                    running = False
            elif game is None:
                if title.handle_event(event) == 'START':
                    game = Game()
                    hide_cursor()   # 게임 중에는 시스템 커서 대신 Crosshair를 직접 그린다
                    prev_time = get_time()   # 맵 로딩 시간이 다음 프레임 dt에 들어가지 않게
            else:
                result = game.handle_event(event)
                if result == 'RESTART':     # 게임 오버 -> 처음부터 다시
                    game = Game()
                    hide_cursor()
                    prev_time = get_time()
                elif result == 'TITLE':     # 게임 오버 -> 메인 화면
                    game = None
                    show_cursor()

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
