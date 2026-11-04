"""SQLite / MySQL 공통 DB 접근 계층.

SQL은 '?' 자리표시자로 작성하면 MySQL일 때 자동으로 '%s'로 바뀝니다.
결과는 항상 dict 리스트로 돌려주고, 날짜 값은 'YYYY-MM-DD' 문자열로 맞춥니다.
"""
import datetime as dt
import sqlite3
from pathlib import Path

from . import config


class Database:
    def __init__(self):
        self.kind = config.DB_TYPE
        if self.kind == "mysql":
            import pymysql  # pip install pymysql

            self.conn = pymysql.connect(
                **config.MYSQL,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,
            )
        else:
            Path(config.SQLITE_PATH).parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(config.SQLITE_PATH)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")

    # ---------- 내부 ----------
    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.kind == "mysql" else sql

    @staticmethod
    def _clean(row) -> dict:
        d = dict(row)
        for k, v in d.items():
            if isinstance(v, (dt.date, dt.datetime)):
                d[k] = v.isoformat(sep=" ") if isinstance(v, dt.datetime) else v.isoformat()
        return d

    # ---------- 공개 메서드 ----------
    def query(self, sql: str, params=()) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(self._sql(sql), params)
        rows = cur.fetchall()
        cur.close()
        return [self._clean(r) for r in rows]

    def one(self, sql: str, params=()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params=()) -> int:
        """INSERT/UPDATE/DELETE 실행 후 lastrowid 반환."""
        cur = self.conn.cursor()
        cur.execute(self._sql(sql), params)
        last_id = cur.lastrowid
        cur.close()
        return last_id

    def insert_ignore(self, table: str, data: dict) -> None:
        """중복 키면 무시하는 INSERT (SQLite/MySQL 문법 차이 흡수)."""
        cols = ", ".join(data)
        marks = ", ".join("?" for _ in data)
        verb = "INSERT IGNORE" if self.kind == "mysql" else "INSERT OR IGNORE"
        self.execute(f"{verb} INTO {table} ({cols}) VALUES ({marks})", tuple(data.values()))

    def run_script(self, script: str) -> None:
        """세미콜론으로 구분된 SQL 파일 실행 (스키마 생성용)."""
        if self.kind == "sqlite":
            self.conn.executescript(script)
            return
        cur = self.conn.cursor()
        for stmt in script.split(";"):
            lines = [l for l in stmt.splitlines() if not l.strip().startswith("--")]
            stmt = "\n".join(lines).strip()
            if stmt:
                cur.execute(stmt)
        cur.close()

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        if exc_type is None:
            self.commit()
        self.close()
