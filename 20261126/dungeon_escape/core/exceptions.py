"""
core/exceptions.py  -  사용자 정의 예외 모음 (공통)
===================================================
[임시 버전] 강사 제공 코드를 받으면 이 파일을 덮어쓰세요.
"""


class GameError(Exception):
    """게임에서 쓰는 모든 사용자 정의 예외의 부모."""


class NotEnoughElixirError(GameError):
    """스킬에 필요한 엘릭서가 부족할 때."""

    def __init__(self, need, have):
        self.need = need
        self.have = have
        super().__init__(f"엘릭서가 부족합니다. (필요 {need}, 보유 {have})")


class NotEnoughGoldError(GameError):
    """구매에 필요한 골드가 부족할 때."""

    def __init__(self, need, have):
        self.need = need
        self.have = have
        super().__init__(f"골드가 부족합니다. (필요 {need}G, 보유 {have}G)")


class InventoryFullError(GameError):
    """인벤토리가 가득 차서 아이템을 더 넣을 수 없을 때."""

    def __init__(self, capacity):
        self.capacity = capacity
        super().__init__(f"인벤토리가 가득 찼습니다. (최대 {capacity}개)")


class ItemNotFoundError(GameError):
    """선택한 번호의 아이템이 인벤토리에 없을 때."""

    def __init__(self, number):
        self.number = number
        super().__init__(f"{number}번 아이템이 없습니다.")
