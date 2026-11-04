"""KOPIS(공연예술통합전산망) 오픈API 수집.

사전 준비: https://www.kopis.or.kr 에서 오픈API 키 발급 → .env 에 KOPIS_API_KEY=발급키

    python scripts/collect_kopis.py works            # 현재 공연중/공연예정 작품 목록 수집
    python scripts/collect_kopis.py ranks            # 어제 날짜 예매상황판(순위) 수집
    python scripts/collect_kopis.py ranks --date 2026-11-03

※ 요청/응답 필드는 KOPIS 오픈API 명세서(발급 후 제공)와 다를 수 있으니 처음 실행 시
  --dump 옵션으로 원본 XML을 확인하고 필요하면 FIELD 매핑을 고치세요.
※ KOPIS에는 '청년문화예술패스 적용 여부'가 없습니다. 적용 여부는 import_pass_list.py로 넣습니다.
"""
import argparse
import datetime as dt
import sys
import time
import xml.etree.ElementTree as ET

import requests

from _common import Database, get_or_create_venue, short_region, upsert_work
from app import config

BASE = "http://www.kopis.or.kr/openApi/restful"

# KOPIS 장르명 → 서비스 장르
GENRE_MAP = {
    "연극": "연극", "뮤지컬": "뮤지컬", "서양음악(클래식)": "클래식", "한국음악(국악)": "국악",
    "대중음악": "콘서트", "무용(서양/한국무용)": "무용", "대중무용": "무용",
    "서커스/마술": "기타", "복합": "기타",
}


def call(endpoint: str, params: dict, dump: bool = False) -> ET.Element:
    if not config.KOPIS_API_KEY:
        sys.exit("KOPIS_API_KEY가 없습니다. .env 파일에 발급받은 키를 넣어 주세요.")
    res = requests.get(f"{BASE}/{endpoint}", params={"service": config.KOPIS_API_KEY, **params},
                       timeout=20)
    res.raise_for_status()
    if dump:
        print(res.text[:3000])
    root = ET.fromstring(res.content)
    err = root.findtext(".//returncode") or root.findtext(".//errmsg")
    if err and root.find(".//db") is None and root.find(".//boxof") is None:
        sys.exit(f"KOPIS 오류 응답: {ET.tostring(root, encoding='unicode')[:300]}")
    return root


def kdate(s: str | None) -> str | None:
    """'2026.11.01' → '2026-11-01'"""
    return s.strip().replace(".", "-") if s else None


def collect_works(db: Database, days: int, max_pages: int, dump: bool) -> int:
    start = dt.date.today()
    end = start + dt.timedelta(days=days)
    total = 0
    for page in range(1, max_pages + 1):
        root = call("pblprfr", {
            "stdate": start.strftime("%Y%m%d"), "eddate": end.strftime("%Y%m%d"),
            "cpage": page, "rows": 100,
        }, dump=dump and page == 1)
        items = root.findall("db")
        if not items:
            break
        for it in items:
            region = short_region(it.findtext("area"))
            venue_name = (it.findtext("fcltynm") or "장소 미정").strip()
            vid = get_or_create_venue(db, venue_name, region)
            upsert_work(db, {
                "kopis_id": it.findtext("mt20id"),
                "title": (it.findtext("prfnm") or "").strip(),
                "genre": GENRE_MAP.get((it.findtext("genrenm") or "").strip(), "기타"),
                "start_date": kdate(it.findtext("prfpdfrom")),
                "end_date": kdate(it.findtext("prfpdto")),
                "venue_id": vid, "region": region,
                "poster_url": it.findtext("poster"),
                "source": "kopis",
            })
            total += 1
        db.commit()
        print(f"  {page}페이지: {len(items)}건")
        time.sleep(0.5)   # 서버 부담을 줄이기 위한 간격
    return total


def collect_ranks(db: Database, day: dt.date, dump: bool) -> int:
    ymd = day.strftime("%Y%m%d")
    root = call("boxoffice", {"stdate": ymd, "eddate": ymd}, dump=dump)
    n = 0
    for it in root.findall("boxof"):
        kopis_id = it.findtext("mt20id")
        rank = it.findtext("rnum")
        if not kopis_id or not rank:
            continue
        row = db.one("SELECT id FROM work WHERE kopis_id = ?", (kopis_id,))
        if row:
            wid = row["id"]
        else:   # 목록 수집 전이면 최소 정보로 작품 생성
            period = (it.findtext("prfpd") or "").split("~")
            region = short_region(it.findtext("area"))
            vid = get_or_create_venue(db, (it.findtext("prfplcnm") or "장소 미정").strip(), region)
            wid = upsert_work(db, {
                "kopis_id": kopis_id, "title": (it.findtext("prfnm") or "").strip(),
                "genre": GENRE_MAP.get((it.findtext("cate") or "").strip(), "기타"),
                "start_date": kdate(period[0]) if period and period[0] else None,
                "end_date": kdate(period[1]) if len(period) > 1 else None,
                "venue_id": vid, "region": region, "poster_url": it.findtext("poster"),
                "source": "kopis",
            })
        db.insert_ignore("popularity_snapshot", {
            "work_id": wid, "snap_date": day.isoformat(),
            "rank_value": int(rank), "source": "kopis"})
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["works", "ranks"])
    ap.add_argument("--days", type=int, default=60, help="works: 오늘부터 며칠 뒤까지 (기본 60)")
    ap.add_argument("--pages", type=int, default=10, help="works: 최대 페이지 수 (페이지당 100건)")
    ap.add_argument("--date", help="ranks: 수집 날짜 YYYY-MM-DD (기본 어제)")
    ap.add_argument("--dump", action="store_true", help="원본 XML 일부 출력 (필드 확인용)")
    args = ap.parse_args()

    with Database() as db:
        if args.what == "works":
            n = collect_works(db, args.days, args.pages, args.dump)
            print(f"작품 {n}건 저장")
        else:
            day = dt.date.fromisoformat(args.date) if args.date else dt.date.today() - dt.timedelta(days=1)
            n = collect_ranks(db, day, args.dump)
            print(f"{day} 순위 {n}건 저장")


if __name__ == "__main__":
    main()
