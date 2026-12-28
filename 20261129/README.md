# 🏰 던전 탈출 (Dungeon Escape) - DB 연동 버전

## ✅ 작업 완료 요약

### 새로 생성된 파일 - 1126 폴더내

**`database.py`** — SQLite 기반 데이터베이스 매니저
- `players` 테이블: 캐릭터 정보 (이름, 직업, HP, 공격력, 골드, 엘릭서, 무기, 현재 층)
- `inventory_items` 테이블: 인벤토리 아이템 (종류, 이름, 가격, 효과 수치 등)
- `game_history` 테이블: 플레이 기록/랭킹 (클리어 여부, 도달 층, 골드)
- 주요 메서드: `save_player()`, `load_player()`, `list_saved_players()`, `save_game_history()`, `get_ranking()`, `close()`

### 수정된 파일

**`main.py`** — 시작 메뉴에 DB 연동 추가
- `[1] 새 게임 시작`, `[2] 이어하기`, `[3] 랭킹 보기`, `[0] 종료`
- 이어하기 시 저장된 캐릭터 목록 표시 및 선택
- 랭킹 보기 (클리어 성공 기록, 층 내림차순 → 골드 내림차순)
- 게임 종료 후 자동으로 `game_history`에 기록 저장

**`game/game.py`** — 게임 클래스에 DB 저장/불러오기 연동
- `__init__`에 `db`, `load_name` 매개변수 추가
- `_load_saved_game()`: DB에서 캐릭터 상태와 인벤토리 복원 (직업별 클래스 재생성, 아이템 복원)
- 층 클리어 후 자동 저장 (`💾 게임 상태가 저장되었습니다 (X층)`)
- 게임 종료 시 최종 상태 저장

## 🎮 사용 방법

```bash
cd c:\Users\ICT01\Documents\test\git-test\20261126\dungeon_escape
python main.py
```

### 게임 흐름
1. **시작 메뉴**에서 새 게임 또는 이어하기 선택
2. **새 게임**: 캐릭터 이름 입력 → 직업 선택 → 게임 시작
3. **이어하기**: 저장된 캐릭터 목록에서 선택 → 이어진 층부터 진행
4. **층 클리어 시**: 자동으로 DB에 저장 (중간 종료해도 이어하기 가능)
5. **게임 종료 후**: 결과가 `game_history`에 기록되고 랭킹에 반영

## 📁 DB 파일
게임 실행 시 `dungeon_escape.db` 파일이 프로젝트 루트에 자동 생성됩니다. SQLite 파일이라 별도 DB 서버 설치 없이 바로 사용할 수 있습니다.

## ⚠️ 주의사항
- `core/unit.py`의 `hp`는 읽기 전용 프로퍼티이므로, `_load_saved_game`에서 `_Unit__hp` (이름 맹글링)로 직접 설정했습니다.
- 인벤토리 아이템은 `inventory.__items` (private 속성)에 직접 접근하여 저장/복원합니다.
- 동일한 이름의 캐릭터가 이미 있으면 업데이트, 없으면 새로 삽입합니다.

> 2026-11-29 강사 미션: 던전 탐험 코드를 데이터베이스에 저장하고, 기존 플레이 데이터를 DB에서 불러올 수 있게 구현

## 📂 프로젝트 구조

```
20261129/
└── README.md
```

DB 연동 소스 코드는 상위 폴더(`20261126\dungeon_escape`)에 적용되어 있습니다.

---

## 🗄️ DB 설계 (SQLite)

게임 실행 시 `dungeon_escape.db` 파일이 자동 생성됩니다. 별도 DB 서버 설치 없이 바로 사용할 수 있습니다.

### 테이블 구성

| 테이블 | 용도 | 주요 컬럼 |
|--------|------|----------|
| **players** | 캐릭터 정보 저장 | id, name, job, hp, max_hp, atk, gold, elixir, max_elixir, weapon_name, weapon_bonus, current_floor, created_at, updated_at |
| **inventory_items** | 인벤토리 아이템 | id, player_id, item_type, name, price, description, heal_amount, elixir_amount, bonus, quantity |
| **game_history** | 플레이 기록 / 랭킹 | id, player_id, name, job, floor_reached, gold, cleared, played_at |

### ERD 요약

```
players 1 ── N inventory_items (player_id FK, ON DELETE CASCADE)
players 1 ── N game_history   (player_id FK, ON DELETE SET NULL)
```

---

## 💾 구현된 DB 연동 기능

### 1. 게임 상태 자동 저장
- 층을 클리어할 때마다 `players` 테이블과 `inventory_items` 테이블에 자동 저장
- `💾 게임 상태가 저장되었습니다 (X층)` 메시지 출력
- 게임 종료 시(성공/실패/포기) 최종 상태도 다시 저장

### 2. 이어하기 (Load Game)
- 시작 메뉴에서 `[2] 이어하기` 선택 시 저장된 캐릭터 목록 표시
- 선택한 캐릭터의 HP, 공격력, 골드, 엘릭서, 무기, 인벤토리, 현재 층을 모두 복원
- 해당 층부터 게임 이어서 진행 가능

### 3. 게임 기록 및 랭킹
- 게임 종료 시 `game_history`에 결과 저장 (클리어 여부, 도달 층, 골드)
- 시작 메뉴에서 `[3] 랭킹 보기`로 클리어 성공 기록 조회 가능
- 랭킹 정렬: 도달 층 내림차순 → 골드 내림차순

---

## 🚀 실행 방법

```bash
cd c:\Users\ICT01\Documents\test\git-test\20261126\dungeon_escape
python main.py
```

### 시작 메뉴

```
========================================
       던전 탈출 (Dungeon Escape)
========================================
[1] 새 게임 시작
[2] 이어하기 (저장된 게임 불러오기)
[3] 랭킹 보기
[0] 종료
선택: 
```

---

## 📋 강사 미션 이행 현황

| 미션 | 내용 | 상태 | 비고 |
|------|------|------|------|
| 1 | 자신의 브랜치를 최신으로 업데이트 | ⏳ 대기 | `git pull origin <브랜치명>` 필요 |
| 2 | 해당 브랜치에서 로컬 컴퓨터 DB에 더미 데이터 넣어서 테스트 | ⏳ 대기 | 아래 더미 데이터 예시 참고 |
| 3 | DB 테이블 구성이 되어있지 않다면 자동 생성하고, 초기 플레이어면 새롭게 입력 | ✅ 완료 | `CREATE TABLE IF NOT EXISTS`로 자동 생성 구현됨 |
| 4 | ISSUE 내용 참고해서 수정 업데이트 | ⏳ 대기 | ISSUE 전달 시 추가 작업 |

### 미션 2: 더미 데이터 테스트 예시

`database.py`의 `DatabaseManager`를 직접 호출하여 더미 데이터를 넣고 테스트할 수 있습니다.

```python
from db.database import DatabaseManager
from characters.player import Warrior
from items.item import Potion, Weapon
from items.inventory import Inventory

db = DatabaseManager("test_dungeon.db")

# 더미 플레이어 생성
player = Warrior("테스트전사")
player._Character__gold = 500
player.equip_weapon("강철 검", 8)

inventory = Inventory()
inventory.add(Potion())
inventory.add(Potion())
inventory.add(Weapon("강철 검", 8, 80))

# DB 저장
db.save_player(player, inventory, floor=3)

# 저장된 데이터 불러오기
data = db.load_player("테스트전사")
print(data)

# 랭킹 더미 데이터
db.save_game_history(None, "테스트전사", "전사", 5, 1000, True)
ranking = db.get_ranking()
print(ranking)

db.close()
```

### 미션 3: DB 자동 구성 로직 (이미 구현됨)

`database.py`의 `create_tables()` 메서드에서 `CREATE TABLE IF NOT EXISTS`를 사용하므로, DB 파일이 없거나 테이블이 없어도 게임 실행 시 자동으로 생성됩니다. 새로운 컴퓨터에서 바로 플레이 가능합니다.

---

## 📝 주요 수정된 파일 (상위 폴더)

| 파일 | 변경 내용 |
|------|----------|
| `database.py` (신규) | SQLite DB 매니저: 테이블 생성, 저장/불러오기, 랭킹 조회 |
| `main.py` | 시작 메뉴에 새 게임/이어하기/랭킹 추가, 게임 기록 자동 저장 |
| `game/game.py` | `db` 매개변수 추가, 이어하기용 `_load_saved_game()` 구현, 층 클리어 후 자동 저장 |

---

## ⚠️ 주의사항

- `core/unit.py`의 `hp`는 읽기 전용 프로퍼티이므로, 이어하기 시 `_Unit__hp` (이름 맹글링)로 직접 설정합니다.
- 인벤토리 아이템은 `inventory.__items` (private 속성)에 직접 접근하여 저장/복원합니다.
- 동일한 이름의 캐릭터가 이미 있으면 업데이트, 없으면 새로 삽입됩니다.
- DB 파일(`dungeon_escape.db`)은 게임 실행 디렉토리에 생성됩니다.