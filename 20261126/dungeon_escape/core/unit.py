"""
core/unit.py  -  Unit 부모 클래스 (공통 - 강사 제공, 수정 시 팀 합의)
=====================================================================
강사 제공 코드 + 팀 추가 사항
  [추가] max_hp : 최대 체력 (캐릭터 status() 출력용)
  [추가] heal() : 체력 회복 (포션용). __hp 는 자식 클래스에서 바꿀 수 없어 부모에 둔다.
"""


class Unit:
    def __init__(self, name, hp, atk):
        self.name = name
        self.__hp = hp
        self.max_hp = hp                 # [추가] 최대 체력
        self.atk = atk

    @property
    def hp(self):
        return self.__hp

    def take_damage(self, amount):   # HP는 이 메서드로만 변경
        self.__hp = max(0, self.__hp - amount)

    def heal(self, amount):          # [추가] 체력 회복 (최대 체력을 넘지 않음)
        self.__hp = min(self.max_hp, self.__hp + amount)

    def is_alive(self):
        return self.__hp > 0

    def attack(self, target):        # 자식 클래스에서 오버라이딩
        raise NotImplementedError
