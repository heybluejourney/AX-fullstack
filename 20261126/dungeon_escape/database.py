"""
db/database.py  -  던전 탈출 게임 데이터베이스 관리 (SQLite)

담당 역할:
  - players        : 캐릭터 정보 저장/불러오기
  - inventory_items: 인벤토리 아이템 저장/불러오기
  - game_history   : 플레이 기록(랭킹) 저장/조회
"""

import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any


class DatabaseManager:
    """SQLite 기반 게임 데이터베이스 매니저."""

    def __init__(self, db_path: str = "dungeon_escape.db"):
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        self.connect()
        self.create_tables()

    def connect(self) -> None:
        """DB 연결을 맺고 Row 팩토리를 설정해 컬럼 이름으로 접근할 수 있게 한다."""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def create_tables(self) -> None:
        """필요한 테이블을 생성한다 (없으면 생성)."""
        cursor = self.conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS players (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                name           TEXT NOT NULL UNIQUE,
                job            TEXT NOT NULL,
                hp             INTEGER NOT NULL,
                max_hp         INTEGER NOT NULL,
                atk            INTEGER NOT NULL,
                gold           INTEGER DEFAULT 0,
                elixir         INTEGER DEFAULT 3,
                max_elixir     INTEGER DEFAULT 10,
                weapon_name    TEXT,
                weapon_bonus   INTEGER DEFAULT 0,
                current_floor  INTEGER DEFAULT 1,
                created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventory_items (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id     INTEGER NOT NULL,
                item_type     TEXT NOT NULL,
                name          TEXT NOT NULL,
                price         INTEGER DEFAULT 0,
                description   TEXT,
                heal_amount   INTEGER DEFAULT 0,
                elixir_amount INTEGER DEFAULT 0,
                bonus         INTEGER DEFAULT 0,
                quantity      INTEGER DEFAULT 1,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_history (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id    INTEGER,
                name         TEXT NOT NULL,
                job          TEXT NOT NULL,
                floor_reached INTEGER NOT NULL,
                gold         INTEGER NOT NULL,
                cleared      INTEGER NOT NULL DEFAULT 0,
                played_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL
            )
        """)

        self.conn.commit()

    # ------------------------------------------------------------------
    # 플레이어 저장 / 불러오기
    # ------------------------------------------------------------------
    def save_player(self, player, inventory, floor: int) -> int:
        """
        현재 플레이 상태를 DB에 저장(또는 업데이트)한다.
        반환값: players 테이블의 id
        """
        cursor = self.conn.cursor()

        cursor.execute("SELECT id FROM players WHERE name = ?", (player.name,))
        row = cursor.fetchone()

        if row:
            player_id = row["id"]
            cursor.execute("""
                UPDATE players
                   SET job = ?, hp = ?, max_hp = ?, atk = ?,
                       gold = ?, elixir = ?, max_elixir = ?,
                       weapon_name = ?, weapon_bonus = ?,
                       current_floor = ?, updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
            """, (
                player.job, player.hp, player.max_hp, player.atk,
                player.gold, player.elixir, player.MAX_ELIXIR,
                getattr(player, "_weapon_name", None),
                getattr(player, "_weapon_bonus", 0),
                floor, player_id,
            ))
            cursor.execute("DELETE FROM inventory_items WHERE player_id = ?", (player_id,))
        else:
            cursor.execute("""
                INSERT INTO players
                    (name, job, hp, max_hp, atk, gold, elixir, max_elixir,
                     weapon_name, weapon_bonus, current_floor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                player.name, player.job, player.hp, player.max_hp, player.atk,
                player.gold, player.elixir, player.MAX_ELIXIR,
                getattr(player, "_weapon_name", None),
                getattr(player, "_weapon_bonus", 0),
                floor,
            ))
            player_id = cursor.lastrowid

        for item in inventory.__items:
            item_type = self._item_type_name(item)
            cursor.execute("""
                INSERT INTO inventory_items
                    (player_id, item_type, name, price, description,
                     heal_amount, elixir_amount, bonus, quantity)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                player_id,
                item_type,
                item.name,
                getattr(item, "price", 0),
                getattr(item, "description", ""),
                getattr(item, "heal_amount", 0),
                getattr(item, "elixir_amount", 0),
                getattr(item, "bonus", 0),
                1,
            ))

        self.conn.commit()
        return player_id

    @staticmethod
    def _item_type_name(item) -> str:
        class_name = item.__class__.__name__.lower()
        if "elixir" in class_name:
            return "elixir_potion"
        if "potion" in class_name:
            return "potion"
        if "weapon" in class_name:
            return "weapon"
        return "item"

    def load_player(self, name: str) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM players WHERE name = ?", (name,))
        row = cursor.fetchone()
        if not row:
            return None
        player_data = dict(row)
        cursor.execute(
            "SELECT * FROM inventory_items WHERE player_id = ?",
            (player_data["id"],)
        )
        items = [dict(r) for r in cursor.fetchall()]
        player_data["inventory_items"] = items
        return player_data

    def list_saved_players(self) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT id, name, job, current_floor, gold, updated_at
            FROM players
            ORDER BY updated_at DESC
        """)
        return [dict(r) for r in cursor.fetchall()]

    def delete_player(self, name: str) -> bool:
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM players WHERE name = ?", (name,))
        self.conn.commit()
        return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # 게임 기록 (랭킹)
    # ------------------------------------------------------------------
    def save_game_history(self, player_id: Optional[int], name: str, job: str,
                          floor_reached: int, gold: int, cleared: bool) -> None:
        """게임 종료 결과를 game_history에 기록한다."""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO game_history
                (player_id, name, job, floor_reached, gold, cleared)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            player_id, name, job, floor_reached, gold,
            1 if cleared else 0,
        ))
        self.conn.commit()

    def get_ranking(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        클리어 성공 기록 중 층이 높고 골드가 많은 순으로 상위 N개를 반환한다.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT name, job, floor_reached, gold, cleared, played_at
            FROM game_history
            WHERE cleared = 1
            ORDER BY floor_reached DESC, gold DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cursor.fetchall()]

    def get_all_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """최근 게임 기록 전체를 반환한다."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT name, job, floor_reached, gold, cleared, played_at
            FROM game_history
            ORDER BY played_at DESC
            LIMIT ?
        """, (limit,))
        return [dict(r) for r in cursor.fetchall()]

    # ------------------------------------------------------------------
    def close(self) -> None:
        """DB 연결을 닫는다."""
        if self.conn:
            self.conn.close()
            self.conn = None