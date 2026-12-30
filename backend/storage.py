import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .games.base import Settings, View


class Storage:
    """Локальный журнал без имён игроков, сетевых адресов и токенов."""

    def __init__(self, path: Path, sid: str):
        self.path = path
        self.sid = sid

    def open(self) -> Settings:
        """Создаёт первую ревизию и восстанавливает предпочтения."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            version = db.execute("pragma user_version").fetchone()[0]
            if version == 0:
                db.executescript("""
                BEGIN;
                CREATE TABLE preferences(key TEXT PRIMARY KEY,value_json TEXT,updated_at TEXT);
                CREATE TABLE sessions(id TEXT PRIMARY KEY,started_at TEXT,ended_at TEXT);
                CREATE TABLE game_results(id TEXT PRIMARY KEY,session_id TEXT,game_id TEXT,mode TEXT,player_count INTEGER,difficulty INTEGER,pace INTEGER,duration_seconds REAL,score INTEGER,target INTEGER,result_json TEXT,created_at TEXT);
                CREATE TABLE creations(id TEXT PRIMARY KEY,session_id TEXT,game_id TEXT,payload_json TEXT,created_at TEXT);
                PRAGMA user_version=1;
                COMMIT;""")
            elif version != 1:
                raise RuntimeError("Неизвестная версия SQLite")
            db.execute("INSERT INTO sessions VALUES (?,CURRENT_TIMESTAMP,NULL)", (self.sid,))
            row = db.execute("SELECT value_json FROM preferences WHERE key='room'").fetchone()
            return Settings.model_validate_json(row[0]) if row else Settings()

    def save(self, kind: str, d: View) -> None:
        """Исполняет одну транзакцию после освобождения блокировки комнаты."""
        with closing(sqlite3.connect(self.path)) as db, db:
            if kind == "clear":
                db.execute("DELETE FROM creations")
                db.execute("DELETE FROM game_results")
                db.execute("DELETE FROM sessions WHERE id<>?", (self.sid,))
            elif kind == "close":
                db.execute("UPDATE sessions SET ended_at=CURRENT_TIMESTAMP WHERE id=?", (self.sid,))
            elif kind == "settings":
                db.execute(
                    "INSERT OR REPLACE INTO preferences VALUES ('room',?,CURRENT_TIMESTAMP)",
                    (json.dumps(d),),
                )
            else:
                s = d["settings"]
                r = d["result"]
                db.execute(
                    "INSERT OR IGNORE INTO game_results VALUES (?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
                    (
                        d["id"],
                        self.sid,
                        d["game"],
                        "competitive" if s["competitive"] else "team",
                        d["n"],
                        s["level"],
                        s["pace"],
                        d["duration"],
                        r["score"],
                        r["target"],
                        json.dumps(d),
                    ),
                )
                if r["archive"]:
                    db.execute(
                        "INSERT OR IGNORE INTO creations VALUES (?,?,?,?,CURRENT_TIMESTAMP)",
                        (d["id"], self.sid, d["game"], json.dumps(r["archive"])),
                    )
