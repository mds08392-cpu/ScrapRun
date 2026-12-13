import math

from pico2d import load_image

from core.camera import camera

# 시작 맵(default)의 탈출 차량. World 정렬 레이어(LAYER_ITEM)에 넣어 캐릭터와 y축 정렬한다.
# 차체 아래쪽 칸은 맵 충돌 칸으로 막는다 (block_cells). 부품 장착 상태는 Game의 EscapeProgress가 갖는다.
# 엔딩: start_engine() -> 잠깐 떨리다가 drive -> 오른쪽으로 점점 빨라지며 달려 나간다.

CAR_IMAGE = 'resources/images/objects/escape_car.png'   # tools/make_assets.py가 만든다
CAR_SCALE = 2
BLOCK_HEIGHT = 0.55     # 차 높이 중 아래쪽 이 비율만큼을 벽 칸으로 막는다 (위쪽은 플레이어가 뒤로 지나가며 가려짐)
USE_DIST = 56           # 플레이어 발밑이 차 사각형에서 이 거리 안이면 상호작용 가능
ENGINE_TIME = 2.2       # 시동 거는 동안 (떨림)
DRIVE_ACCEL = 420       # 출발 가속 (px/s²)


class EscapeCar:
    def __init__(self, x, bottom, progress):
        self.image = load_image(CAR_IMAGE)
        self.w, self.h = self.image.w * CAR_SCALE, self.image.h * CAR_SCALE
        self.x, self.bottom = x, bottom
        self.progress = progress    # EscapeProgress (is_complete면 반짝임)
        self.time = 0.0
        self.state = 'parked'       # parked / engine / drive
        self.state_time = 0.0
        self.speed = 0.0

    @property
    def sort_y(self):
        return self.bottom

    @property
    def y(self):
        return self.bottom + self.h / 2

    def rect(self):
        return self.x - self.w / 2, self.bottom, self.x + self.w / 2, self.bottom + self.h

    def block_cells(self, tile_map):
        """차체 아래쪽이 걸치는 칸을 충돌 칸으로 만든다 (플레이어/병사/총알이 막힌다)."""
        l, b, r, _ = self.rect()
        t = b + self.h * BLOCK_HEIGHT
        tw, th = tile_map.tile_w, tile_map.tile_h
        for col in range(int(l // tw), int((r - 1) // tw) + 1):
            for row in range(int((tile_map.height - t) // th), int((tile_map.height - b - 1) // th) + 1):
                if 0 <= col < tile_map.cols and 0 <= row < tile_map.rows:
                    tile_map.blocked[row * tile_map.cols + col] = True

    def distance_to(self, x, y):
        l, b, r, t = self.rect()
        dx = max(l - x, 0, x - r)
        dy = max(b - y, 0, y - t)
        return math.hypot(dx, dy)

    def is_near(self, x, y):
        return self.state == 'parked' and self.distance_to(x, y) <= USE_DIST

    def start_engine(self):
        self.state, self.state_time = 'engine', 0.0

    @property
    def gone_time(self):
        """출발한 뒤 지난 시간 (아직 출발 전이면 0)."""
        return self.state_time if self.state == 'drive' else 0.0

    def update(self, dt):
        self.time += dt
        self.state_time += dt
        if self.state == 'engine' and self.state_time >= ENGINE_TIME:
            self.state, self.state_time = 'drive', 0.0
        elif self.state == 'drive':
            self.speed += DRIVE_ACCEL * dt
            self.x += self.speed * dt

    def draw(self):
        x, y = self.x - camera.x, self.y - camera.y
        if self.state == 'engine':
            x += math.sin(self.time * 70) * 1.5       # 시동 떨림
            y += abs(math.sin(self.time * 45)) * 1.5
        if self.state == 'parked' and self.progress.is_complete:
            self.image.opacify(0.85 + 0.15 * math.sin(self.time * 6))   # 수리 완료: 깜빡이며 시동 대기
        self.image.draw(x, y, self.w, self.h)
        self.image.opacify(1.0)
