"""④ 실행 시작점 (python main.py)"""

from game.game import Game
from db.database import DatabaseManager


def show_start_menu(db: DatabaseManager):
    """게임 시작 메뉴를 표시하고 사용자 선택을 반환한다."""
    while True:
        print("\n" + "=" * 40)
        print("       던전 탈출 (Dungeon Escape)")
        print("=" * 40)
        print("[1] 새 게임 시작")
        print("[2] 이어하기 (저장된 게임 불러오기)")
        print("[3] 랭킹 보기")
        print("[0] 종료")
        choice = input("선택: ").strip()

        if choice == "1":
            return "new", None
        elif choice == "2":
            players = db.list_saved_players()
            if not players:
                print("저장된 게임이 없습니다.")
                continue
            print("\n--- 저장된 게임 목록 ---")
            for i, p in enumerate(players, start=1):
                print(f"  {i}. {p['name']} [{p['job']}] {p['current_floor']}층 | {p['gold']}G")
                print(f"      마지막 저장: {p['updated_at']}")
            print("  0. 취소")
            sel = input("불러올 번호 선택: ").strip()
            try:
                sel_num = int(sel)
            except ValueError:
                continue
            if sel_num == 0:
                continue
            if 1 <= sel_num <= len(players):
                return "load", players[sel_num - 1]["name"]
            print("잘못된 번호입니다.")
        elif choice == "3":
            show_ranking(db)
        elif choice == "0":
            return "exit", None
        else:
            print("잘못된 입력입니다.")


def show_ranking(db: DatabaseManager):
    """랭킹을 표시한다."""
    ranking = db.get_ranking()
    if not ranking:
        print("\n아직 클리어 기록이 없습니다.")
        return
    print("\n" + "=" * 50)
    print("              🏆 랭킹 (클리어 순)")
    print("=" * 50)
    print(f"  순위 | 이름      | 직업    | 도달 층 | 골드  ")
    print("  " + "-" * 48)
    for i, r in enumerate(ranking, start=1):
        print(f"  {i:4} | {r['name']:<9} | {r['job']:<7} | {r['floor_reached']:6} | {r['gold']:5}")
    print("=" * 50)
    input("\n계속하려면 Enter를 누르세요...")


def main():
    db = DatabaseManager()
    try:
        while True:
            action, player_name = show_start_menu(db)

            if action == "exit":
                print("게임을 종료합니다.")
                break

            if action == "load" and player_name:
                game = Game(input_func=input, db=db, load_name=player_name)
            else:
                game = Game(input_func=input, db=db)

            result = game.run()

            # 게임 종료 후 기록 저장
            if result:
                db.save_game_history(
                    player_id=None,
                    name=result["name"],
                    job=result["job"],
                    floor_reached=result["floor"],
                    gold=result["gold"],
                    cleared=result["cleared"],
                )
                print(f"\n📋 게임 기록이 저장되었습니다: {result['name']} | {result['floor']}층 | "
                      f"{'탈출 성공' if result['cleared'] else '실패'}")

    except (KeyboardInterrupt, EOFError):
        print("\n게임을 종료합니다.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
