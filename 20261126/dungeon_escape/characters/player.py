"""
characters/player.py  -  플레이어 캐릭터 (① 캐릭터 담당)
=========================================================
상속 구조
  Unit (core/unit.py)
   └─ Character            <- 플레이어 공통 기능 (엘릭서, 골드, 무기 보너스, 스킬 틀)
        ├─ Warrior         <- 단일 대상 강타 스킬 (돌진)
        ├─ Mage            <- 전체 공격 스킬 (파이어볼)
        └─ Archer          <- 연속 사격 스킬 (화살비), 일반 공격 치명타

[클래시로얄에서 가져온 요소]
  - 엘릭서 : 턴이 지날 때마다 충전되고, 스킬(카드)을 쓸 때 소모된다.
  - 스킬   : 캐릭터마다 비용(skill_cost)이 다른 '카드' 같은 존재.

[OOP 요소 위치]
  캡슐화    : __elixir, __gold 는 private. 읽기는 프로퍼티, 쓰기는 전용 메서드로만 가능.
  상속      : Unit -> Character -> Warrior / Mage / Archer
  오버라이딩: attack() (Character -> Mage, Archer), skill() (Character -> 각 직업)
  예외처리  : 엘릭서/골드 부족 시 NotEnoughElixirError, NotEnoughGoldError 발생
"""

import random

from core.unit import Unit
from core.exceptions import NotEnoughElixirError, NotEnoughGoldError


class Character(Unit):
    # ----- 클래스 변수 : 모든 캐릭터가 공유하는 설정값. 자식 클래스가 덮어쓴다. -----
    job = "모험가"          # 직업 이름
    skill_name = "없음"     # 스킬 이름
    skill_cost = 0          # 스킬에 필요한 엘릭서
    MAX_ELIXIR = 10         # 엘릭서 최대 보유량
    START_ELIXIR = 3        # 전투 시작 시 엘릭서

    def __init__(self, name, hp, atk, gold=50):
        super().__init__(name, hp, atk)        # 부모(Unit)가 name, hp, atk 를 설정
        self.__elixir = self.START_ELIXIR      # [캡슐화] 엘릭서는 private
        self.__gold = gold                     # [캡슐화] 골드도 private
        self._weapon_name = None               # 장착한 무기 이름 (없으면 None)
        self._weapon_bonus = 0                 # 무기가 올려주는 공격력

    # ------------------------------------------------------------------
    # 엘릭서 : 읽기는 프로퍼티, 변경은 아래 메서드들로만 가능
    # ------------------------------------------------------------------
    @property
    def elixir(self):
        return self.__elixir

    def gain_elixir(self, amount):
        """엘릭서 충전. 최대치(MAX_ELIXIR)를 넘지 않는다."""
        if amount < 0:
            raise ValueError("충전량은 음수일 수 없습니다.")
        self.__elixir = min(self.MAX_ELIXIR, self.__elixir + amount)

    def regen_elixir(self):
        """턴이 시작될 때마다 자동으로 엘릭서 1 충전 (클래시로얄의 엘릭서 충전)."""
        self.gain_elixir(1)

    def spend_elixir(self, cost):
        """엘릭서 소모. 부족하면 예외를 발생시키고, 이때는 엘릭서가 깎이지 않는다."""
        if cost > self.__elixir:
            raise NotEnoughElixirError(cost, self.__elixir)
        self.__elixir -= cost

    def reset_elixir(self):
        """새 전투를 시작할 때 엘릭서를 시작값으로 되돌린다."""
        self.__elixir = self.START_ELIXIR

    # ------------------------------------------------------------------
    # 골드 : 읽기는 프로퍼티, 변경은 earn_gold / spend_gold 로만 가능
    # ------------------------------------------------------------------
    @property
    def gold(self):
        return self.__gold

    def earn_gold(self, amount):
        if amount < 0:
            raise ValueError("획득 골드는 음수일 수 없습니다.")
        self.__gold += amount

    def spend_gold(self, amount):
        """골드 사용. 부족하면 NotEnoughGoldError."""
        if amount > self.__gold:
            raise NotEnoughGoldError(amount, self.__gold)
        self.__gold -= amount

    # ------------------------------------------------------------------
    # 무기 : 아이템(Weapon)이 호출한다. 기본 공격력(atk)은 그대로 두고 보너스만 따로 관리
    # ------------------------------------------------------------------
    @property
    def attack_power(self):
        """실제 공격력 = 기본 공격력 + 무기 보너스."""
        return self.atk + self._weapon_bonus

    def equip_weapon(self, weapon_name, bonus):
        """무기를 장착한다. 이미 무기가 있으면 새 무기로 교체된다."""
        self._weapon_name = weapon_name
        self._weapon_bonus = bonus

    # ------------------------------------------------------------------
    # 전투 행동
    # ------------------------------------------------------------------
    def attack(self, target):
        """[오버라이딩] Unit.attack 구현 : 기본 공격. 공격력만큼 피해를 주고 결과 문장을 반환."""
        damage = self.attack_power
        target.take_damage(damage)
        return f"{self.name}의 공격! {target.name}에게 {damage} 피해"

    def use_skill(self, targets):
        """스킬 사용의 '공통 절차'. (엘릭서 소모 -> 직업별 skill() 실행)
        절차는 여기서 고정하고, 실제 효과만 자식의 skill()이 달라진다."""
        self.spend_elixir(self.skill_cost)   # 부족하면 예외 -> 아래 줄은 실행되지 않음
        return self.skill(targets)

    def skill(self, targets):
        """직업별 스킬 효과. 자식 클래스에서 반드시 오버라이딩한다.
        targets : 살아있는 몬스터 리스트"""
        raise NotImplementedError("skill()은 자식 클래스에서 구현해야 합니다.")

    def status(self):
        """캐릭터 상태를 한 줄로 요약."""
        weapon = self._weapon_name if self._weapon_name else "없음"
        return (f"{self.name} [{self.job}] HP {self.hp}/{self.max_hp} | "
                f"엘릭서 {self.elixir}/{self.MAX_ELIXIR} | 공격력 {self.attack_power} | "
                f"무기 {weapon} | {self.gold}G")


class Warrior(Character):
    """전사 : 체력이 높다. 스킬은 맨 앞의 적을 강하게 때리는 '돌진'."""
    job = "전사"
    skill_name = "돌진(Charge)"
    skill_cost = 3

    def __init__(self, name):
        super().__init__(name, hp=140, atk=18)

    def skill(self, targets):
        """[오버라이딩] 맨 앞의 적 한 명에게 공격력 2.5배 피해."""
        target = targets[0]
        damage = int(self.attack_power * 2.5)
        target.take_damage(damage)
        return f"{self.name}의 {self.skill_name}! {target.name}에게 {damage} 큰 피해"


class Mage(Character):
    """마법사 : 체력은 낮지만 전체 공격이 가능하다. 스킬은 클래시로얄의 '파이어볼'."""
    job = "마법사"
    skill_name = "파이어볼(Fireball)"
    skill_cost = 4

    def __init__(self, name):
        super().__init__(name, hp=90, atk=14)

    def attack(self, target):
        """[오버라이딩] 마법 공격 : 공격력에 0~4의 마법 보정이 붙는다."""
        damage = self.attack_power + random.randint(0, 4)
        target.take_damage(damage)
        return f"{self.name}의 마법 화살! {target.name}에게 {damage} 피해"

    def skill(self, targets):
        """[오버라이딩] 모든 적에게 공격력 2배 피해."""
        damage = int(self.attack_power * 2)
        lines = [f"{self.name}의 {self.skill_name}! 모든 적에게 {damage} 피해"]
        for target in targets:
            target.take_damage(damage)
        return "\n".join(lines)


class Archer(Character):
    """궁수 : 일반 공격에 치명타가 있다. 스킬은 무작위 적에게 3연속 사격하는 '화살비'."""
    job = "궁수"
    skill_name = "화살비(Arrows)"
    skill_cost = 3

    def __init__(self, name):
        super().__init__(name, hp=105, atk=16)

    def attack(self, target):
        """[오버라이딩] 30% 확률로 치명타(피해 2배)."""
        damage = self.attack_power
        critical = random.random() < 0.3
        if critical:
            damage *= 2
        target.take_damage(damage)
        tail = " (치명타!)" if critical else ""
        return f"{self.name}의 사격! {target.name}에게 {damage} 피해{tail}"

    def skill(self, targets):
        """[오버라이딩] 살아있는 적 중 무작위로 3번 사격 (각 1배 피해)."""
        lines = [f"{self.name}의 {self.skill_name}!"]
        for _ in range(3):
            alive = [t for t in targets if t.is_alive()]
            if not alive:                      # 이미 다 쓰러졌으면 중단
                break
            target = random.choice(alive)
            damage = self.attack_power
            target.take_damage(damage)
            lines.append(f"  - {target.name}에게 {damage} 피해")
        return "\n".join(lines)
