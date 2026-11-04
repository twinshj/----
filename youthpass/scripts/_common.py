"""스크립트 공용 도우미: 프로젝트 경로 설정, 작품/공연장 upsert."""
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import Database  # noqa: E402

# 협력 예매처 기본값 (2026년 2월 문체부 발표 기준 7곳)
# 예매처가 늘어나면 여기에 추가하거나 DBeaver에서 platform 테이블에 직접 행을 추가하세요.
PLATFORMS = [
    ("nol", "NOL티켓", "공연·전시", "https://nol.interpark.com/ticket"),
    ("yes24", "예스24", "공연·전시", "https://ticket.yes24.com"),
    ("ticketlink", "티켓링크", "공연·전시", "https://www.ticketlink.co.kr"),
    ("melon", "멜론티켓", "공연·전시", "https://ticket.melon.com"),
    ("cgv", "CGV", "영화", "https://www.cgv.co.kr"),
    ("megabox", "메가박스", "영화", "https://www.megabox.co.kr"),
    ("lotte", "롯데시네마", "영화", "https://www.lottecinema.co.kr"),
]

REGION_SHORT = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종",
    "경기도": "경기", "강원도": "강원", "강원특별자치도": "강원", "충청북도": "충북",
    "충청남도": "충남", "전라북도": "전북", "전북특별자치도": "전북", "전라남도": "전남",
    "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}


def short_region(name: str | None) -> str | None:
    if not name:
        return None
    name = name.strip()
    return REGION_SHORT.get(name, name[:2])


def today() -> str:
    return dt.date.today().isoformat()


def seed_platforms(db: Database) -> None:
    for code, name, cat, url in PLATFORMS:
        db.insert_ignore("platform", {"code": code, "name": name, "category": cat, "url": url})


def platform_id(db: Database, code: str) -> int | None:
    row = db.one("SELECT id FROM platform WHERE code = ?", (code,))
    return row["id"] if row else None


def get_or_create_venue(db: Database, name: str, region: str | None = None,
                        kopis_id: str | None = None, address: str | None = None) -> int:
    if kopis_id:
        row = db.one("SELECT id FROM venue WHERE kopis_id = ?", (kopis_id,))
        if row:
            return row["id"]
    row = db.one("SELECT id FROM venue WHERE name = ?", (name,))
    if row:
        return row["id"]
    return db.execute(
        "INSERT INTO venue (kopis_id, name, region, address) VALUES (?, ?, ?, ?)",
        (kopis_id, name, region, address))


def upsert_work(db: Database, data: dict) -> int:
    """kopis_id가 있으면 그것으로, 없으면 제목+시작일로 같은 작품을 찾아 갱신/추가."""
    row = None
    if data.get("kopis_id"):
        row = db.one("SELECT id FROM work WHERE kopis_id = ?", (data["kopis_id"],))
    if not row:
        row = db.one("SELECT id FROM work WHERE title = ? AND (start_date = ? OR start_date IS NULL)",
                     (data["title"], data.get("start_date")))
    if row:
        sets = ", ".join(f"{k} = ?" for k in data)
        db.execute(f"UPDATE work SET {sets} WHERE id = ?", (*data.values(), row["id"]))
        return row["id"]
    cols = ", ".join(data)
    marks = ", ".join("?" for _ in data)
    return db.execute(f"INSERT INTO work ({cols}) VALUES ({marks})", tuple(data.values()))
