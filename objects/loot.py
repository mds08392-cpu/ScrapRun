# 파밍 지점(상자) 전리품 (순수 데이터/로직, pico2d 없음 -> test_inventory.py에서 테스트)
#
# 파밍 지점을 처음 열 때 LOOT_CHANCE 확률로만 roll_loot()로 내용물을 정하고 spot.items에 넣어 둔다
# (나머지는 빈 상자: '아무것도 없습니다').
# loot_spot()은 내용물을 인벤토리에 옮기고, 가방이 가득 차서 못 넣은 것은 상자에 남긴다 (다시 E로 챙길 수 있다).

import random

from objects.gun_parts import PARTS, RARITY_COMMON, RARITY_RARE, RARITY_EPIC
from objects.inventory import AMMO_ID, FOOD_IDS, ITEMS

LOOT_CHANCE = 0.35         # 파밍 지점에 아이템이 들어 있을 확률 (나머지는 빈 상자)
LOOT_ROLLS = (1, 2)        # 상자 하나에서 나오는 아이템 묶음 수 (최소, 최대)

# (가중치, 아이템 id, 최소 개수, 최대 개수)
# 'part'는 희귀도 확률(PART_RARITY_WEIGHTS)로 파츠 하나, 'food'는 FOOD_RARITY_WEIGHT 가중치로 음식 한 종류
LOOT_TABLE = (
    (30, AMMO_ID, 5, 15),
    (30, 'food', 1, 1),
    (20, 'scrap', 1, 2),
    (10, 'bandage', 1, 1),
    (3, 'medkit', 1, 1),
    (8, 'part', 1, 1),
)
PART_RARITY_WEIGHTS = ((70, RARITY_COMMON), (25, RARITY_RARE), (5, RARITY_EPIC))
FOOD_RARITY_WEIGHT = {RARITY_COMMON: 10, RARITY_RARE: 4, RARITY_EPIC: 1}   # 음식 한 종류당 가중치


def _weighted(entries, rand):
    """[(가중치, 값...)] 중 하나를 가중치 확률로 고른다."""
    total = sum(e[0] for e in entries)
    pick = rand.random() * total
    for e in entries:
        pick -= e[0]
        if pick < 0:
            return e
    return entries[-1]


def roll_part(rand=random):
    """희귀도 확률로 파츠 아이템 id 하나를 고른다."""
    _, rarity = _weighted(PART_RARITY_WEIGHTS, rand)
    ids = sorted(p.id for p in PARTS.values() if p.rarity == rarity)
    return rand.choice(ids)


def roll_food(rand=random):
    """희귀도 가중치로 음식 아이템 id 하나를 고른다 (흔한 음식일수록 잘 나온다)."""
    entries = [(FOOD_RARITY_WEIGHT[ITEMS[i].rarity], i) for i in FOOD_IDS]
    return _weighted(entries, rand)[1]


def roll_loot(rand=random):
    """상자 내용물 [(아이템 id, 개수)]를 만든다. 같은 아이템은 한 묶음으로 합친다."""
    result = {}
    for _ in range(rand.randint(*LOOT_ROLLS)):
        _, item_id, lo, hi = _weighted(LOOT_TABLE, rand)
        if item_id == 'part':
            item_id = roll_part(rand)
        elif item_id == 'food':
            item_id = roll_food(rand)
        result[item_id] = result.get(item_id, 0) + rand.randint(lo, hi)
    return list(result.items())


def loot_spot(spot, inventory, rand=random):
    """파밍 지점의 내용물을 인벤토리로 옮긴다. 처음 열면 내용물을 만든다.
    반환: (얻은 [(id, 개수)], 가방이 가득 차서 남긴 것이 있으면 True)"""
    if spot.items is None:
        spot.items = roll_loot(rand) if rand.random() < LOOT_CHANCE else []
    gained, left_items = [], []
    for item_id, count in spot.items:
        left = inventory.add(item_id, count)
        if count - left > 0:
            gained.append((item_id, count - left))
        if left > 0:
            left_items.append((item_id, left))
    spot.items = left_items
    return gained, bool(left_items)


def describe(items):
    """[(id, 개수)] -> '소총 탄약 x20, 붕대' 형태 글자."""
    return ', '.join(ITEMS[i].name + (f' x{n}' if n > 1 else '') for i, n in items)
