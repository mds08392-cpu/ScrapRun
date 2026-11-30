# 인벤토리 데이터 테스트 (pico2d/창 없이 실행)
# 실행: ScrapRun 폴더에서 python test_inventory.py   (pytest가 있으면 pytest test_inventory.py 도 가능)
from objects.gun_parts import PARTS
from objects.inventory import AMMO_ID, ITEMS, KIND_PART, Inventory, ItemStack


def test_parts_are_items():
    for part_id, part in PARTS.items():
        item = ITEMS[part_id]
        assert item.kind == KIND_PART and item.part is part and item.max_stack == 1


def test_add_stacks_then_new_slot():
    inv = Inventory(3, 1)
    assert inv.add(AMMO_ID, 100) == 0
    assert inv.add(AMMO_ID, 50) == 0               # 120 꽉 채우고 남은 30은 다음 칸
    assert [s.count if s else None for s in inv.slots] == [120, 30, None]
    assert inv.count(AMMO_ID) == 150


def test_add_returns_leftover_when_full():
    inv = Inventory(2, 1)
    assert inv.add('bandage', 12) == 2              # 5 + 5 들어가고 2개 남음
    assert inv.is_full()
    assert not inv.can_add('scrap')
    assert inv.can_add('bandage', 0)


def test_parts_do_not_stack():
    inv = Inventory(3, 1)
    inv.add('grip_vertical', 2)
    assert inv.slots[0].count == 1 and inv.slots[1].count == 1


def test_remove_from_back():
    inv = Inventory(3, 1)
    inv.add(AMMO_ID, 150)
    assert inv.remove(AMMO_ID, 40) == 40
    assert inv.slots[0].count == 110 and inv.slots[1] is None
    assert inv.remove(AMMO_ID, 999) == 110
    assert inv.count(AMMO_ID) == 0 and inv.slots[0] is None


def test_move_empty_merge_swap():
    inv = Inventory(4, 1)
    inv.slots[0] = ItemStack('bandage', 4)
    inv.slots[1] = ItemStack('bandage', 3)
    inv.slots[2] = ItemStack('scrap', 7)
    inv.move(0, 3)                                  # 빈 칸으로 이동
    assert inv.slots[0] is None and inv.slots[3].count == 4
    inv.move(1, 3)                                  # 합치기: 5가 최대라 1개만 넘어감
    assert inv.slots[3].count == 5 and inv.slots[1].count == 2
    inv.move(2, 3)                                  # 다른 아이템이면 맞바꿈
    assert inv.slots[3].item_id == 'scrap' and inv.slots[2].item_id == 'bandage'


def test_take_put_remove_at():
    inv = Inventory(2, 1)
    inv.add('scrap', 10)
    assert inv.remove_at(0, 4) == 4 and inv.slots[0].count == 6
    s = inv.take(0)
    assert s.count == 6 and inv.slots[0] is None
    assert inv.put(1, s) and not inv.put(1, ItemStack('scrap'))


def test_sort_merges():
    inv = Inventory(6, 1)
    inv.slots[5] = ItemStack(AMMO_ID, 10)
    inv.slots[0] = ItemStack('scrap', 3)
    inv.slots[2] = ItemStack(AMMO_ID, 20)
    inv.slots[3] = ItemStack('mag_drum')
    inv.sort()
    assert inv.slots[0].item_id == AMMO_ID and inv.slots[0].count == 30
    assert inv.slots[1].item_id == 'mag_drum'
    assert inv.slots[2].item_id == 'scrap'
    assert inv.slots[3] is None


class _Spot:
    items = None


def test_roll_loot_valid():
    import random
    from objects.loot import roll_loot
    rng = random.Random(1)
    for _ in range(200):
        loot = roll_loot(rng)
        assert 1 <= len(loot) <= 2
        assert all(item_id in ITEMS and n >= 1 for item_id, n in loot)


def test_loot_spot_keeps_leftover():
    import random
    from objects.loot import loot_spot
    spot = _Spot()
    spot.items = [(AMMO_ID, 10), ('scrap', 3)]
    inv = Inventory(1, 1)
    gained, left = loot_spot(spot, inv, random.Random(0))
    assert gained == [(AMMO_ID, 10)] and left
    assert spot.items == [('scrap', 3)]          # 못 넣은 건 상자에 남는다
    inv.take(0)
    gained, left = loot_spot(spot, inv)
    assert gained == [('scrap', 3)] and not left and spot.items == []


def test_open_spot_rolls_once():
    import random
    from objects.loot import open_spot
    spot = _Spot()
    rng = random.Random(2)
    first = list(open_spot(spot, rng))
    for _ in range(5):
        assert open_spot(spot, rng) == first      # 한 번 정한 내용물은 바뀌지 않는다


def test_take_from_spot_one_entry():
    from objects.loot import take_from_spot
    spot = _Spot()
    spot.items = [('scrap', 2), (AMMO_ID, 10)]
    inv = Inventory(2, 1)
    assert take_from_spot(spot, 1, inv) == (10, False)
    assert spot.items == [('scrap', 2)] and inv.count(AMMO_ID) == 10
    assert take_from_spot(spot, 5, inv) == (0, False)        # 없는 칸
    assert take_from_spot(spot, 0, inv) == (2, False) and spot.items == []


def test_take_from_spot_bag_full_keeps_rest():
    from objects.loot import take_from_spot
    spot = _Spot()
    spot.items = [('scrap', 3)]
    inv = Inventory(1, 1)
    inv.add('bandage', 1)                                    # 가방 꽉 참
    assert take_from_spot(spot, 0, inv) == (0, True)
    assert spot.items == [('scrap', 3)]                      # 상자에 그대로 남는다


def test_loot_spot_sometimes_empty():
    import random
    from objects.loot import LOOT_CHANCE, loot_spot
    rng = random.Random(7)
    filled = 0
    for _ in range(1000):
        spot = _Spot()
        gained, _left = loot_spot(spot, Inventory(6, 4), rng)
        filled += bool(gained)
        assert spot.items == []                    # 비었든 다 챙겼든 상자는 빈다
    assert abs(filled / 1000 - LOOT_CHANCE) < 0.05   # 일부 지점에만 아이템이 있다


def test_foods_valid():
    import os
    from objects.inventory import FOOD_IDS, KIND_FOOD
    assert len(FOOD_IDS) == 10
    for food_id in FOOD_IDS:
        item = ITEMS[food_id]
        assert item.kind == KIND_FOOD and item.food > 0 and item.desc
        assert os.path.exists(item.image), item.image


def test_sort_puts_food_after_consumables():
    inv = Inventory(4, 1)
    inv.slots[0] = ItemStack('scrap', 1)
    inv.slots[1] = ItemStack('apple', 2)
    inv.slots[2] = ItemStack('bandage', 1)
    inv.sort()
    assert [s.item_id for s in inv.slots[:3]] == ['bandage', 'apple', 'scrap']


def test_loot_drops_food():
    import random
    from objects.inventory import FOOD_IDS
    from objects.loot import roll_food, roll_loot
    rng = random.Random(3)
    seen = {roll_food(rng) for _ in range(500)}
    assert seen == set(FOOD_IDS)                  # 10종 모두 나온다
    assert any(i in FOOD_IDS for _ in range(50) for i, _n in roll_loot(rng))


if __name__ == '__main__':
    tests = [v for k, v in dict(globals()).items() if k.startswith('test_') and callable(v)]
    for t in tests:
        t()
    print(f'{len(tests)} tests OK')
