"""
items/item.py  -  아이템 (③ 아이템·인벤토리 담당)
==================================================
상속 구조
  Item                     <- 아이템 공통 (이름, 가격, 설명, use() 틀)
   ├─ Potion               <- 체력 회복 (소모품)
   │    └─ ElixirPotion    <- 엘릭서 충전 (소모품, 클래시로얄 요소)
   └─ Weapon               <- 공격력 보너스 (장착)

[OOP 요소 위치]
  상속      : Item -> Potion -> ElixirPotion, Item -> Weapon
  오버라이딩: use() (Item -> 각 아이템)
  다형성    : 인벤토리는 아이템 종류와 상관없이 item.use(player) 한 줄로 사용

[캐릭터(player.py)에서 쓰는 메서드]
  Potion       -> player.heal(양)
  ElixirPotion -> player.gain_elixir(양)
  Weapon       -> player.equip_weapon(이름, 보너스)
"""


class Item:
    def __init__(self, name, price, description):
        self.name = name                 # 아이템 이름
        self.price = price               # 상점 가격 (⑤ 상점 담당이 사용)
        self.description = description   # 설명

    def use(self, player):
        """아이템 효과. 자식 클래스에서 반드시 오버라이딩한다. 결과 문장(str)을 반환."""
        raise NotImplementedError("use()는 자식 클래스에서 구현해야 합니다.")

    def __str__(self):
        return f"{self.name} ({self.description}) - {self.price}G"


class Potion(Item):
    """체력 회복 포션 (사용하면 사라짐)."""

    def __init__(self, name="체력 포션", heal_amount=40, price=20):
        super().__init__(name, price, f"HP {heal_amount} 회복")
        self.heal_amount = heal_amount

    def use(self, player):
        """[오버라이딩] 체력 회복. 최대 체력은 넘지 않는다."""
        before = player.hp
        player.heal(self.heal_amount)
        return f"{player.name}이(가) {self.name} 사용! HP {before} -> {player.hp}"


class ElixirPotion(Potion):
    """엘릭서 포션 : 체력 대신 엘릭서를 충전한다 (사용하면 사라짐)."""

    def __init__(self, name="엘릭서 포션", elixir_amount=3, price=30):
        Item.__init__(self, name, price, f"엘릭서 {elixir_amount} 충전")
        self.elixir_amount = elixir_amount

    def use(self, player):
        """[오버라이딩] 엘릭서 충전. 최대치(MAX_ELIXIR)는 넘지 않는다."""
        before = player.elixir
        player.gain_elixir(self.elixir_amount)
        return f"{player.name}이(가) {self.name} 사용! 엘릭서 {before} -> {player.elixir}"


class Weapon(Item):
    """무기 : 장착하면 공격력 보너스. 이미 무기가 있으면 교체된다."""

    def __init__(self, name, bonus, price):
        super().__init__(name, price, f"공격력 +{bonus}")
        self.bonus = bonus

    def use(self, player):
        """[오버라이딩] 무기 장착."""
        player.equip_weapon(self.name, self.bonus)
        return f"{player.name}이(가) {self.name} 장착! 공격력 {player.attack_power}"
