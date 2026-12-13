# 7일 시스템 (순수 데이터/로직, pico2d 없음 -> test_escape.py에서 테스트)
#
# 게임은 1일차 06:00에 시작하고, 하루는 DAY_LENGTH초(실제 시간)다. 7일차가 끝나면(8일차 06:00) 시간 초과로 게임 오버.
# update(dt)는 그 프레임에 일어난 일을 목록으로 돌려준다:
#   ('NEW_DAY', 날짜)  새 날이 밝음 (Game이 차량 부품을 파밍 지점에 하나 놓는다)
#   ('LAST_NIGHT', 7)  마지막 날 저녁 (경고 알림)
#   ('TIME_UP', 7)     7일이 다 지남
# 밤에는 화면이 어두워진다 (darkness: 0 = 낮 ~ 1 = 한밤).

DAY_COUNT = 7
DAY_LENGTH = 300.0      # 하루 길이 (초). 7일 = 35분
START_HOUR = 6.0        # 하루가 시작되는 시각 (06:00)
LAST_NIGHT_HOUR = 18.0  # 마지막 날 이 시각이 되면 경고

# (시각, 어두움) 사이를 선형으로 잇는다. 시각은 START_HOUR부터 24시간 (6 ~ 30)
DARKNESS_CURVE = ((6.0, 0.25), (8.0, 0.0), (17.0, 0.0), (20.0, 0.75), (22.0, 1.0), (28.0, 1.0), (30.0, 0.25))


class DayCycle:
    def __init__(self, day_length=DAY_LENGTH, day_count=DAY_COUNT):
        self.day_length = day_length
        self.day_count = day_count
        self.day = 1            # 지금 날짜 (1 ~ day_count)
        self.time = 0.0         # 오늘 지난 시간 (초)
        self.finished = False   # 7일이 다 지나면 True (더 이상 흐르지 않는다)
        self.warned = False     # 마지막 날 저녁 경고를 했는지

    @property
    def hour(self):
        """지금 시각 (START_HOUR ~ START_HOUR + 24, 소수)."""
        return START_HOUR + 24.0 * self.time / self.day_length

    def clock_text(self):
        """'HH:MM' (24시 이후는 00시부터)."""
        minutes = int(self.hour * 60) % (24 * 60)
        return f'{minutes // 60:02d}:{minutes % 60:02d}'

    @property
    def days_left(self):
        """오늘을 포함해 남은 날 수."""
        return self.day_count - self.day + 1

    @property
    def total_progress(self):
        """0(1일차 시작) ~ 1(7일 끝)."""
        return min(1.0, ((self.day - 1) * self.day_length + self.time) / (self.day_count * self.day_length))

    def darkness(self):
        """0(낮) ~ 1(한밤)."""
        h = self.hour
        for (h0, d0), (h1, d1) in zip(DARKNESS_CURVE, DARKNESS_CURVE[1:]):
            if h0 <= h <= h1:
                return d0 + (d1 - d0) * (h - h0) / (h1 - h0)
        return 0.0

    def update(self, dt):
        """시간을 흘리고 이번 프레임에 일어난 일 [(이름, 날짜)]을 반환한다."""
        events = []
        if self.finished:
            return events
        self.time += dt
        while self.time >= self.day_length:
            if self.day >= self.day_count:
                self.time = self.day_length
                self.finished = True
                events.append(('TIME_UP', self.day))
                return events
            self.time -= self.day_length
            self.day += 1
            events.append(('NEW_DAY', self.day))
        if self.day == self.day_count and not self.warned and self.hour >= LAST_NIGHT_HOUR:
            self.warned = True
            events.append(('LAST_NIGHT', self.day))
        return events
