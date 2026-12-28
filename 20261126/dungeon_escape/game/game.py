"""
game/game.py  -  게임 진행 (④ 게임 진행·전투 담당)
===================================================
게임 전체 흐름
  1) 캐릭터 만들기 : 이름 입력 -> 직업 선택 (전사/마법사/궁수), 시작 아이템 지급
  2) 층 사이 메뉴   : [1] 다음 층으로  [2] 아이템 사용  [3] 상태 보기  [0] 포기
  3) 층 진입        : create_monsters(floor) 로 몬스터 생성 -> Battle 진행
  4) 승리하면 휴식(HP 40% 회복)·보상 후 다음 층, LAST_FLOOR 보스까지 이기면 탈출 성공 / 쓰러지면 게임 오버
  5) 결과는 self.result 에 저장 (⑤ 기록 담당이 랭킹 저장에 사용)

[통합 지점]
  ① characters.player : Warrior, Mage, Archer
  ② monsters.monster  : create_monsters, LAST_FLOOR
  ③ items             : Potion, ElixirPotion, Weapon, Inventory
  ⑤ shop (5인 팀)     : 층 사이 메뉴에 '상점' 항목을 추가하면 된다 (아래 floor_menu 참고)
"""

import random

from characters.player import Warrior, Mage, Archer
from monsters.monster import create_monsters, LAST_FLOOR
from items.item import Potion, ElixirPotion, Weapon
from items.inventory import Inventory
from core.exceptions import GameError
from game.battle import Battle


JOBS = [Warrior, Mage, Archer]      # 직업 선택 순서


class Game:
    def __init__(self, input_func=input, db=None, load_name=None):
        self.input = input_func
        self.db = db
        self.player = None
        self.inventory = Inventory()
        self.floor = 1
        self.result = None          # 게임이 끝나면 결과 dict 가 들어간다

        # 이어하기: 저장된 플레이어 데이터를 불러온다
        if load_name and self.db:
            self._load_saved_game(load_name)

    # ------------------------------------------------------------------
    # 이어하기: DB에서 플레이어 상태 복원
    # ------------------------------------------------------------------
    def _load_saved_game(self, name: str):
        data = self.db.load_player(name)
        if not data:
            print(f"'{name}' 저장 데이터를 찾을 수 없습니다. 새 게임을 시작합니다.")
            self.create_player()
            return

        from characters.player import Warrior, Mage, Archer
        job_map = {"전사": Warrior, "마법사": Mage, "궁수": Archer}
        job_cls = job_map.get(data["job"], Warrior)

        # 캐릭터 객체 재생성
        self.player = job_cls(data["name"])
        # hp는 Unit 클래스에서 읽기 전용 프로퍼티이므로 이름 맹글링으로 직접 설정
        self.player._Unit__hp = data["hp"]
        self.player.max_hp = data["max_hp"]
        self.player.atk = data["atk"]
        # 골드, 엘릭서는 private이므로 프로퍼티/메서드로 설정
        self.player._Character__gold = data["gold"]
        self.player._Character__elixir = data["elixir"]
        self.player.MAX_ELIXIR = data["max_elixir"]
        if data["weapon_name"]:
            self.player.equip_weapon(data["weapon_name"], data["weapon_bonus"])

        # 인벤토리 복원
        for item_data in data.get("inventory_items", []):
            from items.item import Potion, ElixirPotion, Weapon
            if item_data["item_type"] == "weapon":
                item = Weapon(item_data["name"], item_data["bonus"], item_data["price"])
            elif item_data["item_type"] == "elixir_potion":
                item = ElixirPotion(item_data["name"], item_data["elixir_amount"], item_data["price"])
            else:
                item = Potion(item_data["name"], item_data["heal_amount"], item_data["price"])
            self.inventory.add(item)

        self.floor = data["current_floor"]
        print(f"\n💾 저장 게임 불러오기 완료: {self.player.name}({self.player.job}) | {self.floor}층")
        print(self.player.status())
        print(self.inventory.show())

    # ------------------------------------------------------------------
    # 보조 메서드
    # ------------------------------------------------------------------
    def ask_number(self, prompt, low, high):
        while True:
            try:
                number = int(self.input(prompt))
            except ValueError:
                print("숫자를 입력하세요.")
                continue
            if low <= number <= high:
                return number
            print(f"{low}~{high} 사이로 입력하세요.")

    # ------------------------------------------------------------------
    # 1) 캐릭터 만들기
    # ------------------------------------------------------------------
    def create_player(self):
        print("=" * 40)
        print("       던전 탈출 (Dungeon Escape)")
        print("=" * 40)
        name = ""
        while not name:
            name = self.input("캐릭터 이름: ").strip()

        for i, job in enumerate(JOBS, start=1):
            print(f"  {i}. {job.job} - 스킬: {job.skill_name} (엘릭서 {job.skill_cost})")
        number = self.ask_number("직업 선택: ", 1, len(JOBS))
        self.player = JOBS[number - 1](name)

        # 시작 아이템
        self.inventory.add(Potion())
        self.inventory.add(Potion())
        self.inventory.add(ElixirPotion())
        print(f"\n{self.player.name}({self.player.job}) 생성! 시작 아이템: 체력 포션 2, 엘릭서 포션 1")

    # ------------------------------------------------------------------
    # 2) 층 사이 메뉴
    # ------------------------------------------------------------------
    def use_item_menu(self):
        if self.inventory.is_empty():
            print("인벤토리가 비어 있습니다.")
            return
        print(self.inventory.show())
        number = self.ask_number("사용할 아이템 번호 (0: 취소): ", 0, len(self.inventory))
        if number == 0:
            return
        try:
            print(self.inventory.use(number, self.player))
        except GameError as e:
            print(f"! {e}")

    def floor_menu(self):
        """다음 층으로 갈 때까지 메뉴를 반복한다. 다음 층이면 True, 포기하면 False."""
        while True:
            label = "보스 층!" if self.floor == LAST_FLOOR else f"{self.floor}층"
            print(f"\n--- 다음: {label} ---")
            print("[1] 다음 층으로  [2] 아이템 사용  [3] 상태 보기  [0] 포기")
            # ⑤ 상점을 붙일 때 : 여기에 [4] 상점 을 추가하고 Shop(self.player, self.inventory) 를 연결
            choice = self.ask_number("선택: ", 0, 3)
            if choice == 1:
                return True
            if choice == 2:
                self.use_item_menu()
            elif choice == 3:
                print(self.player.status())
                print(self.inventory.show())
            else:
                return False

    # ------------------------------------------------------------------
    # 3) 층 클리어 : 휴식 + 보상
    # ------------------------------------------------------------------
    REST_RATE = 0.4     # 층을 깰 때마다 최대 체력의 40% 회복

    def rest(self):
        before = self.player.hp
        self.player.heal(int(self.player.max_hp * self.REST_RATE))
        print(f"잠시 휴식... HP {before} -> {self.player.hp}")

    # ------------------------------------------------------------------
    # 층 클리어 보상
    # ------------------------------------------------------------------
    def floor_reward(self):
        """층을 깨면 40% 확률로 아이템 획득 (보스 직전 층은 무기 확정)."""
        if self.floor == LAST_FLOOR - 1:
            item = Weapon("강철 검", 8, 80)
        elif random.random() < 0.4:
            item = random.choice([Potion(), ElixirPotion()])
        else:
            return
        try:
            self.inventory.add(item)
            print(f"보물 상자 발견! {item.name} 획득")
        except GameError as e:
            print(f"보물 상자를 발견했지만... {e}")

    # ------------------------------------------------------------------
    # 게임 실행
    # ------------------------------------------------------------------
    def run(self):
        # 이어하기 중이면 이미 player가 설정되어 있으므로 create_player() 건너뜀
        if self.player is None:
            self.create_player()
        cleared = False

        while self.floor <= LAST_FLOOR:
            if not self.floor_menu():
                print("던전 탈출을 포기했습니다.")
                break

            battle = Battle(self.player, create_monsters(self.floor), self.inventory, self.input)
            if not battle.run():
                print("\n===== GAME OVER =====")
                break

            if self.floor == LAST_FLOOR:
                cleared = True
                print("\n===== 던전 탈출 성공! =====")
                break
            self.rest()
            self.floor_reward()
            self.floor += 1

            # 층 클리어 후 게임 상태 자동 저장
            if self.db:
                self.db.save_player(self.player, self.inventory, self.floor)
                print(f"\n💾 게임 상태가 저장되었습니다 ({self.floor}층).")

        self.result = {
            "name": self.player.name,
            "job": self.player.job,
            "floor": self.floor,        # 도달한 층
            "gold": self.player.gold,
            "cleared": cleared,
        }
        print(f"결과: {self.player.name}({self.player.job}) | {self.floor}층 도달 | "
              f"{self.player.gold}G | {'탈출 성공' if cleared else '실패'}")

        # 최종 결과도 DB에 저장 (플레이어 테이블 업데이트)
        if self.db:
            self.db.save_player(self.player, self.inventory, self.floor)

        return self.result
