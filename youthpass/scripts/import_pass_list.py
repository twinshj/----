"""청년문화예술패스 적용 작품 목록(CSV)을 DB에 반영.

공식 누리집이나 예매처에서 확인한 '패스 적용 작품'을 CSV로 정리해 넣습니다.

    python scripts/import_pass_list.py data/pass_list.csv

CSV 컬럼 (data/pass_list_template.csv 참고):
    platform_code  필수  nol / yes24 / ticketlink / melon / cgv / megabox / lotte
    title          필수  작품명
    kopis_id       선택  KOPIS 공연 ID가 있으면 정확히 매칭
    genre, start_date, end_date, region, venue, min_price  선택 (새 작품일 때 사용)
    link_url       선택  예매 페이지 주소
    pass_applicable 선택 1(기본) 또는 0
"""
import csv
import sys

from _common import Database, get_or_create_venue, platform_id, today, upsert_work


def to_int(v):
    try:
        return int(str(v).replace(",", "")) if v not in (None, "") else None
    except ValueError:
        return None


def main(path: str):
    added, skipped = 0, 0
    with Database() as db, open(path, encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
            pid = platform_id(db, r.get("platform_code", ""))
            if not pid or not r.get("title"):
                print(f"  {i}행 건너뜀: platform_code 또는 title 확인 필요")
                skipped += 1
                continue

            work = {"title": r["title"], "genre": r.get("genre") or "기타", "source": "manual"}
            if r.get("kopis_id"):
                work["kopis_id"] = r["kopis_id"]
                existing = db.one("SELECT id FROM work WHERE kopis_id = ?", (r["kopis_id"],))
            else:
                existing = db.one("SELECT id FROM work WHERE title = ?", (r["title"],))

            if existing:
                wid = existing["id"]
            else:
                for k in ("start_date", "end_date", "region"):
                    if r.get(k):
                        work[k] = r[k]
                if r.get("min_price"):
                    work["min_price"] = to_int(r["min_price"])
                if r.get("venue"):
                    work["venue_id"] = get_or_create_venue(db, r["venue"], r.get("region") or None)
                wid = upsert_work(db, work)

            applicable = 0 if r.get("pass_applicable") == "0" else 1
            link = r.get("link_url") or None
            if db.one("SELECT 1 AS x FROM work_platform WHERE work_id = ? AND platform_id = ?", (wid, pid)):
                db.execute("""UPDATE work_platform SET pass_applicable = ?, link_url = COALESCE(?, link_url),
                              checked_at = ? WHERE work_id = ? AND platform_id = ?""",
                           (applicable, link, today(), wid, pid))
            else:
                db.execute("""INSERT INTO work_platform (work_id, platform_id, pass_applicable, link_url, checked_at)
                              VALUES (?, ?, ?, ?, ?)""", (wid, pid, applicable, link, today()))
            added += 1
    print(f"반영 {added}건, 건너뜀 {skipped}건")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용법: python scripts/import_pass_list.py <CSV 파일>")
    main(sys.argv[1])
