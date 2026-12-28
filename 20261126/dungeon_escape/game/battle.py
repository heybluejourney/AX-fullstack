"""
game/battle.py  -  턴제 전투 (④ 게임 진행·전투 담당)
=====================================================
전투 한 판의 흐름
  1) 전투 시작 : 플레이어 엘릭서를 시작값으로 되돌린다
  2) 플레이어 턴 : 엘릭서 +1 충전 -> [1] 공격  [2] 스킬  [3] 아이템 중 선택
  3) 쓰러진 몬스터가 있으면 골드 보상
  4) 몬스터 턴 : 살아있는 몬스터가 차례로 플레이어를 공격
  5) 몬스터 전멸 -> 승리 / 플레이어 쓰러짐 -> 패배

[OOP 요소 위치]
  다형성   : 플레이어가 전사/마법사/궁수 어느 쪽이든 player.attack(), player.use_skill() 로 호출
             몬스터가 무엇이든 monster.attack(player) 로 호출, 아이템도 item.use(player)
  예외처리 : 엘릭서 부족, 없는 아이템 번호 등은 GameError 로 잡아서 턴을 다시 선택하게 한다
             숫자가 아닌 입력은 ValueError 로 잡는다
"""

from core.exceptions import GameError


class Battle:
    def __init__(self, player, monsters, inventory, input_func=input):
        self.player = player
        self.monsters = monsters
        self.inventory = inventory
        self.input = input_func      # 테스트할 때 입력을 바꿔 끼울 수 있게 분리
        self.turn = 0

    # ------------------------------------------------------------------
    # 보조 메서드
    # ------------------------------------------------------------------
    def alive_monsters(self):
        return [m for m in self.monsters if m.is_alive()]

    def ask_number(self, prompt, low, high):
        """low~high 사이의 숫자를 받을 때까지 다시 묻는다."""
        while True:
            try:
                number = int(self.input(prompt))
            except ValueError:
                print("숫자를 입력하세요.")
                continue
            if low <= number <= high:
                return number
            print(f"{low}~{high} 사이로 입력하세요.")

    def choose_target(self):
        """공격할 몬스터를 고른다. 한 마리뿐이면 묻지 않는다."""
        alive = self.alive_monsters()
        if len(alive) == 1:
            return alive[0]
        for i, m in enumerate(alive, start=1):
            print(f"  {i}. {m.status()}")
        number = self.ask_number("공격할 대상 번호: ", 1, len(alive))
        return alive[number - 1]

    def show_status(self):
        print(f"\n===== {self.turn}턴 =====")
        print(self.player.status())
        for m in self.alive_monsters():
            print("  vs", m.status())

    # ------------------------------------------------------------------
    # 턴 진행
    # ------------------------------------------------------------------
    def player_turn(self):
        """플레이어 행동 1번. 행동이 실패하면(엘릭서 부족 등) 다시 고른다."""
        p = self.player
        while True:
            print(f"[1] 공격  [2] 스킬: {p.skill_name} (엘릭서 {p.skill_cost})  [3] 아이템")
            choice = self.ask_number("행동 선택: ", 1, 3)
            try:
                if choice == 1:
                    print(p.attack(self.choose_target()))
                elif choice == 2:
                    print(p.use_skill(self.alive_monsters()))
                else:
                    if self.inventory.is_empty():
                        print("인벤토리가 비어 있습니다.")
                        continue
                    print(self.inventory.show())
                    number = self.ask_number("사용할 아이템 번호 (0: 취소): ", 0, len(self.inventory))
                    if number == 0:
                        continue
                    print(self.inventory.use(number, p))
                return
            except GameError as e:          # 엘릭서 부족, 아이템 없음 등 -> 턴 소모 없이 다시 선택
                print(f"! {e}")

    def give_rewards(self, rewarded):
        """이번에 쓰러진 몬스터마다 골드 보상. rewarded : 이미 보상한 몬스터 모음"""
        for m in self.monsters:
            if not m.is_alive() and m not in rewarded:
                rewarded.append(m)
                self.player.earn_gold(m.gold)
                print(f"{m.name}을(를) 쓰러뜨렸다! +{m.gold}G")

    def monsters_turn(self):
        for m in self.alive_monsters():
            print(m.attack(self.player))
            if not self.player.is_alive():
                return

    # ------------------------------------------------------------------
    # 전투 실행
    # ------------------------------------------------------------------
    def run(self):
        """전투를 끝까지 진행한다. 승리하면 True, 패배하면 False."""
        self.player.reset_elixir()
        rewarded = []
        names = ", ".join(m.name for m in self.monsters)
        print(f"\n>>> {names} 이(가) 나타났다!")

        while True:
            self.turn += 1
            self.player.regen_elixir()
            self.show_status()

            self.player_turn()
            self.give_rewards(rewarded)
            if not self.alive_monsters():
                print("\n*** 전투 승리! ***")
                return True

            self.monsters_turn()
            if not self.player.is_alive():
                print(f"\n{self.player.name}이(가) 쓰러졌다...")
                return False
