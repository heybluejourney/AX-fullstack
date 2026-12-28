"""
items/inventory.py  -  인벤토리 (③ 아이템·인벤토리 담당)
=========================================================
[OOP 요소 위치]
  캡슐화   : __items 는 private. 추가/사용/조회는 메서드로만 가능.
  예외처리 : 가득 차면 InventoryFullError, 없는 번호면 ItemNotFoundError

[번호 규칙]
  화면에 보이는 번호와 메서드에 넘기는 번호는 모두 1번부터 시작한다.
  (사용자가 입력한 숫자를 그대로 넘기면 된다)
"""

from core.exceptions import InventoryFullError, ItemNotFoundError


class Inventory:
    def __init__(self, capacity=10):
        self.capacity = capacity    # 최대 보관 개수
        self.__items = []           # [캡슐화] 아이템 목록은 private

    def add(self, item):
        """아이템 추가. 가득 차 있으면 InventoryFullError."""
        if len(self.__items) >= self.capacity:
            raise InventoryFullError(self.capacity)
        self.__items.append(item)

    def get(self, number):
        """number번 아이템을 꺼내지 않고 확인만 한다. 없으면 ItemNotFoundError."""
        if not 1 <= number <= len(self.__items):
            raise ItemNotFoundError(number)
        return self.__items[number - 1]

    def remove(self, number):
        """number번 아이템을 꺼내서 반환한다. 없으면 ItemNotFoundError."""
        item = self.get(number)
        self.__items.pop(number - 1)
        return item

    def use(self, number, player):
        """number번 아이템을 player에게 사용한다. 사용한 아이템은 인벤토리에서 사라진다.
        (무기는 장착되면서 인벤토리에서 빠진다)  결과 문장(str)을 반환."""
        item = self.remove(number)
        return item.use(player)

    def is_empty(self):
        return len(self.__items) == 0

    def __len__(self):
        return len(self.__items)

    def show(self):
        """인벤토리 목록을 번호와 함께 문자열로 반환."""
        if self.is_empty():
            return "인벤토리가 비어 있습니다."
        lines = [f"[인벤토리 {len(self.__items)}/{self.capacity}]"]
        for i, item in enumerate(self.__items, start=1):
            lines.append(f"  {i}. {item}")
        return "\n".join(lines)
