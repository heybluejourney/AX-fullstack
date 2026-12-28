# 2026-11-26 실습: 파이썬 기초문법과 OOP 구조

이 폴더는 2026년 11월 26일 수업에서 학습한 **파이썬 기초 문법**과 **객체지향 프로그래밍(OOP)** 설계를 연습한 내용을 담고 있습니다.

실습 프로젝트는 **던전 탈출 게임 (Dungeon Escape)** 으로, `dungeon_escape/` 하위 폴더에 구현되어 있습니다.

---

## 📁 폴더 구조

```
20261126/
├── README.md                      # 이 파일 (수업 요약 및 구조 설명)
└── dungeon_escape/                # OOP 실습 프로젝트: 던전 탈출 게임
    ├── main.py                    # 프로그램 실행 시작점
    ├── game/
    │   ├── game.py                # 게임 진행 및 전투 총괄 (Game 클래스)
    │   └── battle.py              # 턴제 전투 로직 (Battle 클래스)
    ├── characters/
    │   └── player.py              # 플레이어 캐릭터 (전사, 마법사, 궁수)
    ├── monsters/
    │   └── monster.py             # 몬스터 (슬라임, 고블린, 보스)
    ├── items/
    │   ├── item.py                # 아이템 (포션, 엘릭서, 무기)
    │   └── inventory.py           # 인벤토리 관리
    └── core/
        ├── unit.py                # Unit 부모 클래스 (강사 제공)
        └── exceptions.py          # 사용자 정의 예외 모음
```

---

## 🎯 학습 목표

| 개념 | 설명 | 적용 위치 |
|------|------|----------|
| **캡슐화 (Encapsulation)** | 데이터(`__elixir`, `__gold`, `__items` 등)를 외부에서 직접 접근하지 못하도록 숨기고, 메서드나 프로퍼티로만 제어 | `characters/player.py`, `items/inventory.py` |
| **상속 (Inheritance)** | 공통 기능을 부모 클래스에 정의하고 자식 클래스가 물려받아 재사용 | `Unit → Character → Warrior/Mage/Archer`, `Unit → Monster → Slime/Goblin/Boss` |
| **오버라이딩 (Overriding)** | 부모 클래스의 메서드를 자식 클래스에서 목적에 맞게 다시 정의 | `attack()`, `skill()`, `use()` 등 |
| **다형성 (Polymorphism)** | 서로 다른 클래스의 객체를 동일한 인터페이스로 다루기 | `monster.attack(player)`, `item.use(player)` |
| **예외 처리 (Exception Handling)** | 엘릭서 부족, 인벤토리 가득 참 등 예외 상황을 사용자 정의 예외로 처리 | `core/exceptions.py` |

---

## 🎮 게임 소개: 던전 탈출 (Dungeon Escape)

### 플레이 방법
```bash
cd dungeon_escape
python main.py
```

### 게임 흐름
1. **캐릭터 생성**: 이름 입력 → 직업 선택 (전사 / 마법사 / 궁수) → 시작 아이템 지급
2. **층 사이 메뉴**: 다음 층으로 이동 / 아이템 사용 / 상태 보기 / 포기
3. **층 진입**: 해당 층의 몬스터와 턴제 전투 진행
4. **승리 보상**: 휴식(HP 40% 회복) + 아이템 획득 → 다음 층으로
5. **최종 층(5층) 보스 클리어 시**: 던전 탈출 성공

### 직업 소개
| 직업 | HP | 특징 | 스킬 |
|------|----|------|------|
| **전사 (Warrior)** | 140 | 체력이 높고 단일 대상 강공격 | 돌진 (공격력 2.5배) |
| **마법사 (Mage)** | 90 | 전체 공격 가능, 마법 보정 | 파이어볼 (모든 적 2배) |
| **궁수 (Archer)** | 105 | 30% 확률 치명타, 다단 사격 | 화살비 (무작위 3회 공격) |

---

## 📂 모듈별 상세 설명

### `core/unit.py` — 공통 부모 클래스
모든 전투 유닛(플레이어, 몬스터)의 부모 클래스입니다. 체력(`__hp`), 공격(`attack`), 피해 입기(`take_damage`), 회복(`heal`) 등의 기본 기능을 제공합니다.

### `characters/player.py` — 플레이어 캐릭터
`Unit`을 상속받은 `Character` 클래스와, 이를 다시 상속받은 `Warrior`, `Mage`, `Archer`가 정의되어 있습니다. 엘릭서와 골드는 캡슐화(private)되어 있어 프로퍼티와 전용 메서드로만 접근할 수 있습니다.

### `monsters/monster.py` — 몬스터
`Unit`을 상속받은 `Monster` 클래스와 `Slime`, `Goblin`, `Boss`가 정의되어 있습니다. `create_monsters(floor)` 함수로 층에 맞는 몬스터 리스트를 생성합니다. 마지막 층(5층)은 보스 1마리가 등장합니다.

### `items/item.py` — 아이템
`Item`을 상속받은 `Potion`, `ElixirPotion`, `Weapon`이 정의되어 있습니다. 각각 `use()` 메서드를 오버라이딩하여 체력 회복, 엘릭서 충전, 무기 장착 등의 효과를 냅니다.

### `items/inventory.py` — 인벤토리
아이템을 최대 10개까지 보관할 수 있는 인벤토리 클래스입니다. `__items`를 캡슐화하여 외부 직접 접근을 막고, `add`, `remove`, `use`, `show` 메서드로만 조작할 수 있습니다.

### `core/exceptions.py` — 사용자 정의 예외
게임 상황에서 발생할 수 있는 예외 클래스들을 모아둔 파일입니다:
- `GameError`: 모든 예외의 부모
- `NotEnoughElixirError`: 엘릭서 부족
- `NotEnoughGoldError`: 골드 부족
- `InventoryFullError`: 인벤토리 가득 참
- `ItemNotFoundError`: 아이템 번호 없음

### `game/game.py` — 게임 진행
`Game` 클래스로 캐릭터 생성, 층 사이 메뉴, 전투 연동, 휴식 및 보상, 결과 출력을 총괄합니다.

### `game/battle.py` — 턴제 전투
`Battle` 클래스로 플레이어 턴과 몬스터 턴을 번갈아 처리합니다. 플레이어는 공격 / 스킬 / 아이템 중 선택할 수 있고, 모든 몬스터가 쓰러지면 승리, 플레이어 체력이 0이 되면 패배입니다.

### `main.py` — 실행 시작점
`Game().run()`을 호출하여 게임을 시작합니다. `Ctrl+C` 등으로 강제 종료 시 친절한 메시지를 출력합니다.

---

## 💡 OOP 설계 포인트 (수업 요약)

이 코드는 OOP의 4대 요소를 실제로 코드로 구현해보는 연습용 프로젝트입니다.

1. **캡슐화**: `__elixir`, `__gold`, `__hp`, `__items` 등 중요한 데이터는 private로 감추고, 외부에서는 getter 프로퍼티나 전용 메서드(`spend_elixir`, `earn_gold`, `heal`, `add` 등)를 통해서만 변경하게 만듭니다.

2. **상속**: `Unit` → `Character` → 각 직업, `Unit` → `Monster` → 각 몬스터, `Item` → `Potion` → `ElixirPotion` 등으로 계층 구조를 만들어 중복을 줄입니다.

3. **오버라이딩**: 같은 이름의 메서드라도 클래스마다 다르게 동작하게 만듭니다. 예를 들어 `attack()`은 전사, 마법사, 궁수, 몬스터마다 구현 방식이 다릅니다.

4. **다형성**: `player.attack(target)`, `monster.attack(player)`, `item.use(player)`처럼 객체의 종류에 관계없이 동일한 인터페이스로 호출할 수 있습니다.

---

## ✅ 수업 완료 확인

- [ ] 파이썬 클래스와 객체 생성 이해
- [ ] 상속 관계 설계 및 구현
- [ ] 오버라이딩을 통한 다형적 동작 이해
- [ ] 캡슐화(private 변수와 프로퍼티) 이해
- [ ] 사용자 정의 예외 클래스 구현 및 처리
- [ ] 던전 탈출 게임 실행 및 시연 완료
