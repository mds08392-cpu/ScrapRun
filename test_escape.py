# 7일 시스템 / 차량 탈출 진행 테스트 (창 없이 실행): python test_escape.py
import random

from objects.day_cycle import DAY_COUNT, DayCycle
from objects.escape import EscapeProgress
from objects.inventory import ITEMS, KIND_VEHICLE, VEHICLE_PART_IDS, Inventory

MAP_CELLS = {'farm_big': [(1, 1), (2, 2), (3, 3)], 'factory': [(4, 4), (5, 5)], 'harbor': [(6, 6)]}


def test_vehicle_items():
    assert len(VEHICLE_PART_IDS) == 5
    for i in VEHICLE_PART_IDS:
        assert ITEMS[i].kind == KIND_VEHICLE and ITEMS[i].max_stack == 1


def test_day_cycle_events():
    d = DayCycle(day_length=10)
    assert d.day == 1 and d.clock_text() == '06:00'
    assert d.update(5) == []
    assert d.clock_text() == '18:00'
    assert d.update(5) == [('NEW_DAY', 2)]
    assert d.day == 2 and d.time == 0
    events = []
    for _ in range(DAY_COUNT * 10 * 4):
        events += d.update(0.25)
    names = [e[0] for e in events]
    assert names.count('NEW_DAY') == DAY_COUNT - 2       # 3 ~ 7일차
    assert names.count('LAST_NIGHT') == 1
    assert names[-1] == 'TIME_UP' and d.finished
    assert d.update(100) == []                          # 끝나면 더 흐르지 않는다


def test_day_cycle_big_dt():
    d = DayCycle(day_length=10)
    assert d.update(25) == [('NEW_DAY', 2), ('NEW_DAY', 3)]
    assert abs(d.time - 5) < 1e-9


def test_darkness():
    d = DayCycle(day_length=24)          # 1초 = 1시간
    d.time = 12 - 6                       # 12:00
    assert d.darkness() == 0
    d.time = 24 - 6                       # 00:00
    assert d.darkness() == 1
    d.time = 0                            # 06:00 새벽
    assert 0 < d.darkness() < 0.5


def test_daily_spawn_places_every_part_once():
    p, inv, rand = EscapeProgress(), Inventory(), random.Random(1)
    placed = [p.spawn_daily(inv, MAP_CELLS, day, rand) for day in range(1, 8)]
    got = [x for x in placed if x is not None]
    assert len(got) == 5 and placed[5] is None and placed[6] is None   # 5개를 다 놓으면 더 놓지 않는다
    assert sorted(x.item_id for x in got) == sorted(VEHICLE_PART_IDS)
    cells = {(x.map_key, x.col, x.row) for x in got}
    assert len(cells) == 5                                             # 같은 칸에 두 개 놓지 않는다
    assert len({x.map_key for x in got[:3]}) == 3                      # 처음 3개는 서로 다른 지역


def test_sync_and_install():
    p, inv, rand = EscapeProgress(), Inventory(), random.Random(2)
    first = p.spawn_daily(inv, MAP_CELLS, 1, rand)
    assert p.sync(inv) == []
    inv.add(first.item_id)
    assert p.sync(inv) == [first] and p.pending == []
    # 가방에 있는 부품은 다시 놓지 않는다
    second = p.spawn_daily(inv, MAP_CELLS, 2, rand)
    assert second.item_id != first.item_id
    assert p.install_from(inv) == [first.item_id]
    assert inv.count(first.item_id) == 0 and first.item_id in p.installed
    assert p.install_from(inv) == []
    for i in VEHICLE_PART_IDS:
        if i not in p.installed:
            inv.add(i)
    p.install_from(inv)
    assert p.is_complete and p.missing() == []


def test_sort_with_vehicle_parts():
    inv = Inventory()
    inv.add('scrap', 3)
    inv.add('fuel_can')
    inv.sort()
    assert inv.slots[0].item_id == 'fuel_can'


if __name__ == '__main__':
    tests = [v for k, v in sorted(globals().items()) if k.startswith('test_')]
    for t in tests:
        t()
        print('ok', t.__name__)
    print(f'{len(tests)} tests passed')
