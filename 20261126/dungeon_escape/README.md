# Dungeon Escape

## 팀원 / 역할

| 담당 | 이름 | 폴더 |
|---|---|---|
| ① 캐릭터 | | `characters/` |
| ② 몬스터 | | `monsters/` |
| ③ 아이템·인벤토리 | | `items/` |
| ④ 게임 진행·전투 | | `game/`, `main.py` |
| ⑤ 상점·기록 | | `shop/`, `data/` |

## 실행 방법

```
python main.py
```

코드 분석이 완료되었습니다. 전체 파일 구조와 각 모듈의 역할을 정리해 드립니다.

---

## 📂 프로젝트 구조

```
dungeon_escape/
├── main.py                    # ④ 실행 시작점
├── game/
│   ├── __init__.py            # (빈 파일)
│   ├── game.py                # ④ 게임 진행·전투 담당 (Game 클래스)
│   └── battle.py              # ④ 턴제 전투 (Battle 클래스)
├── characters/
│   ├── __init__.py            # (빈 파일)
│   └── player.py              # ① 플레이어 캐릭터 (Character, Warrior, Mage, Archer)
├── monsters/
│   ├── __init__.py            # (빈 파일)
│   └── monster.py             # ② 몬스터 (Monster, Slime, Goblin, Boss + create_monsters)
├── items/
│   ├── __init__.py            # (빈 파일)
│   ├── item.py                # ③ 아이템 (Item, Potion, ElixirPotion, Weapon)
│   └── inventory.py           # ③ 인벤토리 (Inventory)
└── core/
    ├── __init__.py            # (빈 파일)
    ├── unit.py                # 공통 Unit 부모 클래스 (강사 제공 코드)
    └── exceptions.py          # 사용자 정의 예외 모음
```

---

## 🎮 게임 플레이 흐론

1. **캐릭터 생성**: 이름 입력 → 직업 선택 (전사/마법사/궁수) → 시작 아이템 지급 (체력 포션 2, 엘릭서 포션 1)
2. **층 사이 메뉴**: [1] 다음 층으로, [2] 아이템 사용, [3] 상태 보기, [0] 포기
3. **층 진입**: `create_monsters(floor)`로 몬스터 생성 → 전투 진행
4. **승리 시**: 휴식(HP 40% 회복) → 보상(40% 확률 아이템, 보스 직전 층은 무기 확정) → 다음 층
5. **최종 층(5층) 보스 클리어 시**: 던전 탈출 성공

---
---

###  OOP?

**OOP = 객체지향 프로그래밍 (Object-Oriented Programming)**

쉽게 말하면, 프로그램을 "객체"라는 단위로 나누어 만드는 방식이에요.

예를 들어 이 던전 게임에서는:
- **플레이어 객체** (이름, 체력, 공격력, 직업 등)
- **몬스터 객체** (슬라임, 고블린, 보스 등)
- **아이템 객체** (포션, 무기 등)
- **인벤토리 객체** (아이템을 담는 가방)

이런 것들을 각각 만들어 놓고, 서로 주고받게 해서 게임을 만드는 거죠.

---

### OOP 설계 연습

```python
[OOP 요소 위치]
  캡슐화    : __elixir, __gold 는 private ...
  상속      : Unit -> Character -> Warrior / Mage / Archer
  오버라이딩: attack() ...
  다형성    : ...
```

교육내용 "이 파일들에는 이런 OOP 개념이 들어있으니 확인해보세요" 라고 함
**캡슐화, 상속, 오버라이딩, 다형성이 모두 OOP의 핵심 개념** 연습용으로 만든 코드. 

---


## 🏗️ OOP 설계 요소

| 요소 | 위치 | 설명 |
|------|------|------|
| **캡슐화** | `characters/player.py` | `__elixir`, `__gold`는 private, 프로퍼티로 읽기 전용 제공 |
| **캡슐화** | `items/inventory.py` | `__items`는 private, 메서드로만 조회/추가/사용 가능 |
| **상속** | `core/unit.py` → `characters/player.py` | `Unit` → `Character` → `Warrior`/`Mage`/`Archer` |
| **상속** | `core/unit.py` → `monsters/monster.py` | `Unit` → `Monster` → `Slime`/`Goblin`/`Boss` |
| **상속** | `items/item.py` | `Item` → `Potion` → `ElixirPotion`, `Item` → `Weapon` |
| **오버라이딩** | 여러 모듈 | `attack()`, `skill()`, `use()` 메서드 재정의 |
| **다형성** | `game/battle.py` | 직업/몬스터/아이템 종류와 상관없이 동일한 인터페이스로 호출 |
| **예외 처리** | `core/exceptions.py` | `GameError`, `NotEnoughElixirError`, `NotEnoughGoldError`, `InventoryFullError`, `ItemNotFoundError` |

---

## 📋 주요 클래스 요약

### 직업별 캐릭터 (`characters/player.py`)
| 클래스 | HP | 공격력 | 스킬 | 엘릭서 비용 | 설명 |
|--------|----|--------|------|-------------|------|
| **Warrior (전사)** | 140 | 18 | 돌진(Charge) - 단일 대상 2.5배 피해 | 3 | 체력 높음 |
| **Mage (마법사)** | 90 | 14 | 파이어볼(Fireball) - 전체 대상 2배 피해 | 4 | 일반 공격에 0~4 마법 보정 |
| **Archer (궁수)** | 105 | 16 | 화살비(Arrows) - 무작위 적 3회 1배 피해 | 3 | 30% 확률 치명타(2배) |

### 몬스터 (`monsters/monster.py`)
| 클래스 | 설명 |
|--------|------|
| **Slime (슬라임)** | 약함, 20% 확률 공격 빗나감 |
| **Goblin (고블린)** | 25% 확률 2연속 공격 |
| **Boss (던전의 군주)** | HP 200, 3턴마다 강공격(2배), HP 절반 이하로 분노(공격력 +6) |

`LAST_FLOOR = 5` (5층이 보스 층)

### 아이템 (`items/item.py`)
| 아이템 | 효과 | 가격 |
|--------|------|------|
| **Potion (체력 포션)** | HP 40 회복 | 20G |
| **ElixirPotion (엘릭서 포션)** | 엘릭서 3 충전 | 30G |
| **Weapon (강철 검)** | 공격력 +8 장착 | 80G |

---

## ▶️ 실행 방법

```bash
cd c:\Users\ICT01\Documents\test\git-test\20261126\dungeon_escape
python main.py
```

테스트하려면 `Battle` 생성자의 `input_func` 파라미터에 더미 입력 함수를 주입할 수 있도록 설계되어 있어 단위 테스트도 용이합니다.

코드에 대해 추가로 궁금한 점이나 수정·확장하고 싶은 부분이 있으시면 말씀해 주세요!