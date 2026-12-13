# 인벤토리 (순수 데이터, pico2d 없음 -> test_inventory.py로 창 없이 테스트)
#
# 아이템 정의(ItemDef)는 ITEMS에 id로 등록한다. 총기 파츠는 objects/gun_parts.py의 PARTS에서 자동으로 아이템이 된다.
# 인벤토리는 칸(slot) 목록이고, 칸마다 None 또는 ItemStack(아이템 id + 개수)을 가진다.
# 같은 아이템은 max_stack까지 한 칸에 쌓인다 (파츠는 1개씩).

from objects.gun_parts import PARTS, RARITY_COMMON, RARITY_RARE, RARITY_EPIC, RARITY_QUEST

# 아이템 종류
KIND_AMMO, KIND_PART, KIND_MATERIAL, KIND_CONSUMABLE, KIND_FOOD = 'ammo', 'part', 'material', 'consumable', 'food'
KIND_VEHICLE = 'vehicle'    # 차량 탈출 부품 (시작 맵의 차량에 장착)
KIND_NAMES = {KIND_AMMO: '탄약', KIND_PART: '총기 파츠', KIND_MATERIAL: '재료', KIND_CONSUMABLE: '소모품',
              KIND_FOOD: '음식', KIND_VEHICLE: '차량 부품'}
USABLE_KINDS = (KIND_CONSUMABLE, KIND_FOOD)     # 우클릭으로 쓰는(먹는) 아이템 종류

FOOD_IMAGE_DIR = 'resources/images/items/food'

# 기본 인벤토리 크기 (가로 x 세로 칸)
INV_COLS, INV_ROWS = 6, 4

# 자주 쓰는 아이템 id
AMMO_ID = 'ammo_rifle'


class ItemDef:
    """아이템 한 종류의 정보.
    part: 총기 파츠 아이템일 때 GunPart / heal: 체력 회복 / food: 허기 회복 / stamina: 스태미너 회복
    image: 인벤토리 아이콘 이미지 경로 (None이면 inventory_ui의 글자 그림 아이콘)"""

    def __init__(self, item_id, name, kind, max_stack=1, rarity=RARITY_COMMON, desc='', part=None, heal=0,
                 food=0, stamina=0, image=None):
        assert max_stack >= 1, item_id
        self.id = item_id
        self.name = name
        self.kind = kind
        self.max_stack = max_stack
        self.rarity = rarity
        self.desc = desc
        self.part = part
        self.heal = heal
        self.food = food
        self.stamina = stamina
        self.image = image

    def effect_text(self):
        """먹거나 썼을 때 효과 글자 ('허기 +25, 체력 +5')."""
        effects = [('허기', self.food), ('체력', self.heal), ('스태미너', self.stamina)]
        return ', '.join(f'{name} +{v}' for name, v in effects if v > 0)

    def __repr__(self):
        return f'ItemDef({self.id})'


# id -> ItemDef
ITEMS = {}


def register(*items):
    """아이템을 ITEMS에 등록한다 (id 중복 불가)."""
    for item in items:
        assert item.id not in ITEMS, item.id
        ITEMS[item.id] = item


def get_item(item_id):
    """id로 아이템 정의를 찾는다."""
    return ITEMS[item_id]


register(
    ItemDef(AMMO_ID, '소총 탄약', KIND_AMMO, max_stack=120,
            desc='소총 탄약. 재장전할 때 인벤토리에서 꺼내 쓴다'),
    ItemDef('scrap', '고철', KIND_MATERIAL, max_stack=50,
            desc='쓸모 있어 보이는 고철 덩어리'),
    ItemDef('bandage', '붕대', KIND_CONSUMABLE, max_stack=5, heal=20,
            desc='체력 20 회복 (우클릭 사용)'),
    ItemDef('medkit', '구급상자', KIND_CONSUMABLE, max_stack=2, rarity=RARITY_RARE, heal=60,
            desc='체력 60 회복 (우클릭 사용)'),
)



def food(item_id, name, food_value, max_stack, rarity=RARITY_COMMON, heal=0, stamina=0, flavor=''):
    """음식 아이템. 설명은 효과 + 한 줄 소개, 이미지는 FOOD_IMAGE_DIR/<id>.png"""
    item = ItemDef(item_id, name, KIND_FOOD, max_stack=max_stack, rarity=rarity, heal=heal,
                   food=food_value, stamina=stamina, image=f'{FOOD_IMAGE_DIR}/{item_id}.png')
    item.desc = f'{item.effect_text()}. {flavor}' if flavor else item.effect_text()
    return item


# 음식 10종 (파밍에서 나옴, objects/loot.py). 허기 회복이 클수록 묶음 수가 작다
register(
    food('apple', '사과', 15, 5, flavor='아직 먹을 만하다'),
    food('bread', '빵', 25, 3, flavor='조금 딱딱하다'),
    food('hardtack', '건빵', 20, 5, flavor='오래 두어도 상하지 않는다'),
    food('chocolate', '초코바', 12, 5, stamina=30, flavor='당이 돌아 힘이 난다'),
    food('canned_beans', '콩 통조림', 35, 3, flavor='든든한 한 끼'),
    food('jerky', '육포', 30, 5, flavor='짭짤하고 질기다'),
    food('canned_tuna', '참치 통조림', 40, 3, RARITY_RARE, heal=5, flavor='기름진 참치'),
    food('cup_ramen', '컵라면', 45, 2, RARITY_RARE, flavor='물은 어디서 구했을까'),
    food('energy_drink', '에너지 드링크', 5, 3, RARITY_RARE, stamina=100, flavor='스태미너가 가득 찬다'),
    food('military_ration', '전투식량', 70, 2, RARITY_EPIC, heal=15, stamina=30, flavor='군용 비상 식량'),
)

FOOD_IDS = tuple(i for i, it in ITEMS.items() if it.kind == KIND_FOOD)

# 차량 탈출 부품 5종: 하루에 하나씩 파밍 지점에 놓이고(objects/escape.py), 다 모아 시작 맵 차량에 달면 탈출 엔딩
register(
    ItemDef('car_battery', '자동차 배터리', KIND_VEHICLE, rarity=RARITY_QUEST,
            desc='방전되지 않은 배터리. 시동을 걸려면 꼭 필요하다'),
    ItemDef('car_tire', '예비 타이어', KIND_VEHICLE, rarity=RARITY_QUEST,
            desc='바람이 빠지지 않은 타이어. 터진 바퀴를 갈아 끼운다'),
    ItemDef('spark_plug', '점화 플러그', KIND_VEHICLE, rarity=RARITY_QUEST,
            desc='엔진에 불꽃을 튀겨 준다'),
    ItemDef('fuel_can', '연료통', KIND_VEHICLE, rarity=RARITY_QUEST,
            desc='휘발유가 가득 든 통. 마을을 벗어날 만큼은 된다'),
    ItemDef('engine_part', '엔진 부품', KIND_VEHICLE, rarity=RARITY_QUEST,
            desc='고장 난 엔진을 고칠 톱니바퀴 뭉치'),
)
VEHICLE_PART_IDS = tuple(i for i, it in ITEMS.items() if it.kind == KIND_VEHICLE)

# 총기 파츠 -> 아이템 (id는 파츠 id와 같다)
for _part in PARTS.values():
    register(ItemDef(_part.id, _part.name, KIND_PART, max_stack=1, rarity=_part.rarity,
                     desc=_part.desc, part=_part))


def part_item_id(part):
    """GunPart에 해당하는 아이템 id."""
    return part.id


class ItemStack:
    """한 칸에 들어 있는 아이템 묶음."""

    def __init__(self, item_id, count=1):
        assert item_id in ITEMS, item_id
        self.item_id = item_id
        self.count = count

    @property
    def item(self):
        return ITEMS[self.item_id]

    def space(self):
        """이 칸에 더 쌓을 수 있는 개수."""
        return self.item.max_stack - self.count

    def __repr__(self):
        return f'ItemStack({self.item_id} x{self.count})'


class Inventory:
    """cols x rows 칸짜리 인벤토리. 칸 번호는 왼쪽 위부터 오른쪽으로 0, 1, 2 ..."""

    def __init__(self, cols=INV_COLS, rows=INV_ROWS):
        self.cols, self.rows = cols, rows
        self.slots = [None] * (cols * rows)

    def __len__(self):
        return len(self.slots)

    # ---------------- 조회 ----------------
    def count(self, item_id):
        """item_id 아이템의 전체 개수."""
        return sum(s.count for s in self.slots if s is not None and s.item_id == item_id)

    def first_empty(self):
        """첫 빈 칸 번호. 없으면 None."""
        for i, s in enumerate(self.slots):
            if s is None:
                return i
        return None

    def is_full(self):
        return self.first_empty() is None

    def can_add(self, item_id, count=1):
        """count개를 전부 넣을 수 있으면 True."""
        item = ITEMS[item_id]
        room = 0
        for s in self.slots:
            if s is None:
                room += item.max_stack
            elif s.item_id == item_id:
                room += s.space()
            if room >= count:
                return True
        return room >= count

    # ---------------- 넣기 / 빼기 ----------------
    def add(self, item_id, count=1):
        """아이템을 넣는다. 같은 아이템이 있는 칸부터 채우고 남으면 빈 칸에 넣는다.
        넣지 못하고 남은 개수를 반환한다 (0이면 전부 들어감)."""
        item = ITEMS[item_id]
        left = count
        for s in self.slots:
            if left <= 0:
                break
            if s is not None and s.item_id == item_id and s.space() > 0:
                n = min(left, s.space())
                s.count += n
                left -= n
        for i, s in enumerate(self.slots):
            if left <= 0:
                break
            if s is None:
                n = min(left, item.max_stack)
                self.slots[i] = ItemStack(item_id, n)
                left -= n
        return left

    def remove(self, item_id, count=1):
        """아이템을 count개까지 뺀다 (뒤쪽 칸부터). 실제로 뺀 개수를 반환한다."""
        left = count
        for i in range(len(self.slots) - 1, -1, -1):
            s = self.slots[i]
            if left <= 0:
                break
            if s is not None and s.item_id == item_id:
                n = min(left, s.count)
                s.count -= n
                left -= n
                if s.count == 0:
                    self.slots[i] = None
        return count - left

    def remove_at(self, index, count=1):
        """index 칸에서 count개까지 뺀다. 뺀 개수를 반환한다."""
        s = self.slots[index]
        if s is None:
            return 0
        n = min(count, s.count)
        s.count -= n
        if s.count == 0:
            self.slots[index] = None
        return n

    def take(self, index):
        """index 칸의 묶음을 통째로 꺼낸다 (칸은 비워진다)."""
        s = self.slots[index]
        self.slots[index] = None
        return s

    def put(self, index, stack):
        """빈 칸에 묶음을 넣는다. 칸이 비어 있지 않으면 False."""
        if self.slots[index] is not None:
            return False
        self.slots[index] = stack
        return True

    # ---------------- 칸 이동 ----------------
    def move(self, src, dst):
        """src 칸의 묶음을 dst 칸으로 옮긴다.
        dst가 비었으면 이동, 같은 아이템이면 쌓을 수 있는 만큼 합치기, 다른 아이템이면 서로 바꾼다."""
        if src == dst:
            return
        a, b = self.slots[src], self.slots[dst]
        if a is None:
            return
        if b is None:
            self.slots[dst], self.slots[src] = a, None
        elif b.item_id == a.item_id and b.space() > 0:
            n = min(a.count, b.space())
            b.count += n
            a.count -= n
            if a.count == 0:
                self.slots[src] = None
        else:
            self.slots[src], self.slots[dst] = b, a

    def sort(self):
        """종류 -> 희귀도 -> 이름 순으로 정렬하고 같은 아이템은 합친다."""
        totals = {}
        for s in self.slots:
            if s is not None:
                totals[s.item_id] = totals.get(s.item_id, 0) + s.count
        kind_order = [KIND_VEHICLE, KIND_AMMO, KIND_CONSUMABLE, KIND_FOOD, KIND_PART, KIND_MATERIAL]
        rarity_order = [RARITY_QUEST, RARITY_EPIC, RARITY_RARE, RARITY_COMMON]

        def key(item_id):
            it = ITEMS[item_id]
            return kind_order.index(it.kind), rarity_order.index(it.rarity), it.id

        self.slots = [None] * len(self.slots)
        for item_id in sorted(totals, key=key):
            self.add(item_id, totals[item_id])
