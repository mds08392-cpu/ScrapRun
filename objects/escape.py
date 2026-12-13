# 차량 탈출 진행 (순수 데이터/로직, pico2d 없음 -> test_escape.py에서 테스트)
#
# - 하루가 시작될 때마다(1일차 포함) spawn_daily()가 아직 없는 차량 부품 하나를 파밍 지역(빅팜/공장/항구) 중
#   한 곳의 파밍 지점 한 칸에 '반드시' 놓는다 (PendingPart). 부품을 다 놓았으면 더 놓지 않는다.
# - 맵을 불러올 때 Game이 그 맵에 놓인 부품을 해당 파밍 지점 내용물에 넣는다 (지역을 다시 와도 사라지지 않는다).
# - 부품을 인벤토리에 넣으면 놓인 목록에서 빠진다 (sync).
# - 시작 맵 차량에서 E를 누르면 install_from()이 인벤토리의 부품을 차량에 단다. 다 달면 is_complete -> 시동 -> 엔딩.

import random

from objects.inventory import VEHICLE_PART_IDS


class PendingPart:
    """파밍 지점에 놓여 아직 줍지 않은 차량 부품."""

    def __init__(self, item_id, map_key, col, row, day):
        self.item_id = item_id
        self.map_key = map_key
        self.col, self.row = col, row
        self.day = day          # 놓인 날

    def __repr__(self):
        return f'PendingPart({self.item_id} @ {self.map_key} {self.col},{self.row})'


class EscapeProgress:
    def __init__(self, part_ids=VEHICLE_PART_IDS):
        self.part_ids = tuple(part_ids)
        self.installed = set()      # 차량에 단 부품
        self.pending = []           # 파밍 지점에 놓인 부품 [PendingPart]

    @property
    def is_complete(self):
        return len(self.installed) == len(self.part_ids)

    def missing(self):
        """아직 차량에 달지 않은 부품 id (부품 순서대로)."""
        return [i for i in self.part_ids if i not in self.installed]

    def unplaced(self, inventory):
        """맵에도, 가방에도, 차량에도 없는 부품 = 앞으로 놓아야 할 부품."""
        placed = {p.item_id for p in self.pending}
        return [i for i in self.missing() if i not in placed and inventory.count(i) == 0]

    def spawn_daily(self, inventory, map_cells, day, rand=random):
        """오늘의 부품 하나를 파밍 지점에 놓는다. map_cells: {맵 이름: [(열, 행)] 파밍 지점 칸}.
        놓을 부품이 없거나 파밍 지점이 없으면 None."""
        candidates = self.unplaced(inventory)
        if not candidates:
            return None
        used = {(p.map_key, p.col, p.row) for p in self.pending}
        maps = [k for k, cells in map_cells.items() if any((k, c, r) not in used for c, r in cells)]
        if not maps:
            return None
        # 이미 부품이 놓인 지역은 되도록 피한다 (여러 지역을 돌게)
        fresh = [k for k in maps if all(p.map_key != k for p in self.pending)]
        map_key = rand.choice(fresh or maps)
        col, row = rand.choice([(c, r) for c, r in map_cells[map_key] if (map_key, c, r) not in used])
        part = PendingPart(rand.choice(candidates), map_key, col, row, day)
        self.pending.append(part)
        return part

    def pending_on(self, map_key):
        return [p for p in self.pending if p.map_key == map_key]

    def sync(self, inventory):
        """가방에 들어온 부품은 놓인 목록에서 뺀다. 반환: 이번에 새로 주운 PendingPart 목록."""
        got = [p for p in self.pending if inventory.count(p.item_id) > 0]
        self.pending = [p for p in self.pending if p not in got]
        return got

    def install_from(self, inventory):
        """가방에 있는 부품을 전부 차량에 단다. 반환: 단 부품 id 목록."""
        done = []
        for item_id in self.missing():
            if inventory.count(item_id) > 0:
                inventory.remove(item_id, 1)
                self.installed.add(item_id)
                done.append(item_id)
        return done
