"""
monsters/monster.py  -  몬스터 (② 몬스터 담당)
================================================
상속 구조
  Unit (core/unit.py)
   └─ Monster              <- 몬스터 공통 기능 (처치 보상 골드, 기본 공격)
        ├─ Slime           <- 약하지만 수가 많다. 가끔 공격이 빗나감
        ├─ Goblin          <- 빠르다. 일정 확률로 2연속 공격
        └─ Boss            <- 마지막 층. 3턴마다 강공격, 체력 절반 이하면 분노

[OOP 요소 위치]
  상속      : Unit -> Monster -> Slime / Goblin / Boss
  오버라이딩: attack() (Unit -> Monster -> 각 몬스터)
  다형성    : 전투에서는 몬스터 종류와 상관없이 monster.attack(player) 한 줄로 호출

[다른 담당자가 쓰는 것]
  create_monsters(floor) : ④ 게임/전투 담당이 층마다 호출 -> 몬스터 리스트를 받는다
  monster.gold           : 처치 보상. player.earn_gold(monster.gold) 로 지급
  monster.attack(player) : 결과 문장(str)을 반환 (캐릭터의 attack()과 같은 규칙)
"""

import random

from core.unit import Unit


LAST_FLOOR = 5      # 마지막 층 (보스 층)


class Monster(Unit):
    # ----- 클래스 변수 : 자식 클래스가 덮어쓴다 -----
    kind = "몬스터"      # 몬스터 종류 이름

    def __init__(self, name, hp, atk, gold):
        super().__init__(name, hp, atk)    # 부모(Unit)가 name, hp, max_hp, atk 를 설정
        self.gold = gold                   # 처치 시 플레이어가 얻는 골드

    def attack(self, target):
        """[오버라이딩] Unit.attack 구현 : 기본 공격. 결과 문장을 반환."""
        damage = self.atk
        target.take_damage(damage)
        return f"{self.name}의 공격! {target.name}에게 {damage} 피해"

    def status(self):
        """몬스터 상태를 한 줄로 요약."""
        return f"{self.name} [{self.kind}] HP {self.hp}/{self.max_hp}"


class Slime(Monster):
    """슬라임 : 약하다. 20% 확률로 공격이 빗나간다."""
    kind = "슬라임"

    def __init__(self, name, floor=1):
        super().__init__(name, hp=25 + floor * 5, atk=3 + floor, gold=8 + floor * 2)

    def attack(self, target):
        """[오버라이딩] 20% 확률로 빗나감."""
        if random.random() < 0.2:
            return f"{self.name}의 몸통 박치기! ...하지만 빗나갔다"
        damage = self.atk
        target.take_damage(damage)
        return f"{self.name}의 몸통 박치기! {target.name}에게 {damage} 피해"


class Goblin(Monster):
    """고블린 : 슬라임보다 강하다. 25% 확률로 2연속 공격."""
    kind = "고블린"

    def __init__(self, name, floor=1):
        super().__init__(name, hp=35 + floor * 7, atk=5 + floor, gold=15 + floor * 3)

    def attack(self, target):
        """[오버라이딩] 25% 확률로 두 번 공격."""
        hits = 2 if random.random() < 0.25 else 1
        damage = self.atk * hits
        target.take_damage(damage)
        tail = " (2연속 공격!)" if hits == 2 else ""
        return f"{self.name}의 단검 공격! {target.name}에게 {damage} 피해{tail}"


class Boss(Monster):
    """보스 : 마지막 층에 등장. 3턴마다 강공격, 체력이 절반 이하면 분노해 공격력 증가."""
    kind = "보스"

    def __init__(self, name="던전의 군주"):
        super().__init__(name, hp=200, atk=12, gold=200)
        self._turn = 0             # 보스가 공격한 횟수 (3턴마다 강공격)
        self._enraged = False      # 분노 상태인지

    def attack(self, target):
        """[오버라이딩] 3턴마다 공격력 2배 강공격. 체력 절반 이하가 되면 한 번 분노(공격력 +6)."""
        lines = []
        if not self._enraged and self.hp <= self.max_hp // 2:
            self._enraged = True
            self.atk += 6
            lines.append(f"{self.name}이(가) 분노했다! (공격력 +6)")

        self._turn += 1
        if self._turn % 3 == 0:
            damage = self.atk * 2
            lines.append(f"{self.name}의 대지 강타! {target.name}에게 {damage} 큰 피해")
        else:
            damage = self.atk
            lines.append(f"{self.name}의 공격! {target.name}에게 {damage} 피해")
        target.take_damage(damage)
        return "\n".join(lines)


def create_monsters(floor):
    """층(floor)에 맞는 몬스터 리스트를 만들어 반환한다.
    - 1~(LAST_FLOOR-1)층 : 슬라임/고블린 2~3마리 (4층부터 3마리). 층이 올라갈수록 강해지고 고블린이 많아진다.
    - LAST_FLOOR층      : 보스 1마리
    """
    if floor < 1:
        raise ValueError("층은 1 이상이어야 합니다.")
    if floor >= LAST_FLOOR:
        return [Boss()]

    count = 2 if floor <= 3 else 3
    goblin_chance = 0.2 * floor            # 1층 20%, 2층 40%, 3층 60% ...
    monsters = []
    for i in range(count):
        label = chr(ord("A") + i)          # 같은 종류끼리 구분: 슬라임 A, 슬라임 B ...
        if random.random() < goblin_chance:
            monsters.append(Goblin(f"고블린 {label}", floor))
        else:
            monsters.append(Slime(f"슬라임 {label}", floor))
    return monsters
