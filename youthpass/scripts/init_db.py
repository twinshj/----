"""DB 초기화.

    python scripts/init_db.py            # 테이블 + 예매처 기본값 생성
    python scripts/init_db.py --sample   # + 개발용 샘플 데이터
    python scripts/init_db.py --reset --sample   # 기존 데이터 모두 지우고 다시 생성

샘플 데이터는 source='sample'로 저장되며 실제 작품이 아닙니다.
실데이터를 넣기 전에 DELETE FROM work WHERE source = 'sample'; 로 지울 수 있습니다.
"""
import argparse
import datetime as dt
import random

from _common import (PLATFORMS, ROOT, Database, get_or_create_venue, platform_id,
                     seed_platforms, upsert_work)
from app import config

PLATFORM_URL = {code: url for code, _, _, url in PLATFORMS}

TABLES = ["user_feedback", "popularity_snapshot", "work_platform", "work", "venue", "platform"]

SAMPLE_VENUES = [
    ("한빛아트센터 대극장", "서울"), ("한빛아트센터 소극장", "서울"), ("모래내 아트홀", "서울"),
    ("파랑갤러리", "서울"), ("해운 문화회관", "부산"), ("동래 소극장 바다", "부산"),
    ("달구벌 오페라홀", "대구"), ("빛고을 예술의전당", "광주"), ("한밭 아트홀", "대전"),
    ("수원 시민극장", "경기"), ("판교 미디어갤러리", "경기"), ("인천 아트플랫폼홀", "인천"),
]
SAMPLE_WORKS = [
    ("달빛 정거장", "뮤지컬", 39000, 60), ("마지막 편지", "연극", 25000, 45),
    ("겨울 교향곡의 밤", "클래식", 20000, 2), ("빛의 정원: 미디어아트", "전시", 15000, 90),
    ("소리꾼 이야기", "국악", 15000, 10), ("유리 구두", "무용", 30000, 14),
    ("고양이 탐정 사무소", "뮤지컬", 44000, 75), ("옥상 위 라디오", "연극", 22000, 120),
    ("청춘 실내악", "클래식", 10000, 5), ("사진으로 본 바다", "전시", 8000, 40),
    ("붉은 여우의 노래", "뮤지컬", 55000, 30), ("작은 방의 사계절", "연극", 20000, 18),
    ("현대미술 첫걸음", "전시", 12000, 70), ("밴드 뉴웨이브 라이브", "콘서트", 66000, 1),
    ("스윙 재즈 나잇", "콘서트", 33000, 3), ("발레 갈라: 새벽", "무용", 40000, 6),
    ("판소리 다섯 바탕", "국악", 10000, 25), ("우주 정거장 탈출기", "영화", 14000, 20),
    ("여름의 끝 다큐멘터리", "영화", 12000, 15), ("기억의 서랍", "영화", 14000, 28),
    ("오케스트라 영화음악회", "클래식", 25000, 9), ("시간을 걷는 미술관", "전시", 18000, 55),
    ("두 도시 이야기 (재연)", "연극", 30000, 4), ("하늘 공방", "뮤지컬", 35000, 35),
]


def create_schema(db: Database) -> None:
    sql_file = ROOT / "sql" / f"schema_{'mysql' if db.kind == 'mysql' else 'sqlite'}.sql"
    db.run_script(sql_file.read_text(encoding="utf-8"))


def reset(db: Database) -> None:
    db.execute("DROP VIEW IF EXISTS v_work_summary")
    for t in TABLES:
        db.execute(f"DROP TABLE IF EXISTS {t}")


def load_sample(db: Database) -> None:
    rnd = random.Random(42)
    today = dt.date.today()
    perf_platforms = ["nol", "yes24", "ticketlink", "melon"]
    movie_platforms = ["cgv", "megabox", "lotte"]

    latent = {}
    for i, (title, genre, price, days_left) in enumerate(SAMPLE_WORKS):
        if genre == "영화":
            venue_name, region = rnd.choice(["멀티플렉스 강남", "멀티플렉스 서면", "멀티플렉스 둔산"]), \
                rnd.choice(["서울", "부산", "대전"])
        else:
            venue_name, region = SAMPLE_VENUES[i % len(SAMPLE_VENUES)]
        vid = get_or_create_venue(db, venue_name, region)
        start = today - dt.timedelta(days=rnd.randint(10, 60))
        wid = upsert_work(db, {
            "title": title, "genre": genre, "start_date": start.isoformat(),
            "end_date": (today + dt.timedelta(days=days_left)).isoformat(),
            "venue_id": vid, "region": region, "min_price": price, "source": "sample",
        })

        pool = movie_platforms if genre == "영화" else perf_platforms
        for code in rnd.sample(pool, k=rnd.randint(1, len(pool))):
            db.insert_ignore("work_platform", {
                "work_id": wid, "platform_id": platform_id(db, code),
                "pass_applicable": 1 if rnd.random() < 0.8 else 0,
                "link_url": PLATFORM_URL[code],
                "checked_at": today.isoformat(),
            })
        # 잠재 인기도와 추세 (순위 생성용)
        latent[wid] = (rnd.uniform(0, 10), rnd.uniform(-0.3, 0.3))

        for _ in range(rnd.randint(0, 12)):
            db.execute(
                "INSERT INTO user_feedback (work_id, rating, used_pass, comment) VALUES (?, ?, ?, ?)",
                (wid, max(1, min(5, round(rnd.gauss(3.8, 0.9)))), int(rnd.random() < 0.6), None))

    # 최근 14일 순위 스냅샷
    for d in range(14, -1, -1):
        day = today - dt.timedelta(days=d)
        scores = {wid: base + trend * (14 - d) + rnd.gauss(0, 0.6)
                  for wid, (base, trend) in latent.items()}
        for rank, wid in enumerate(sorted(scores, key=scores.get, reverse=True), 1):
            db.insert_ignore("popularity_snapshot", {
                "work_id": wid, "snap_date": day.isoformat(), "rank_value": rank, "source": "sample"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="개발용 샘플 데이터 추가")
    ap.add_argument("--reset", action="store_true", help="기존 테이블 삭제 후 재생성")
    args = ap.parse_args()

    with Database() as db:
        if args.reset:
            reset(db)
        create_schema(db)
        seed_platforms(db)
        if args.sample:
            load_sample(db)
        n = db.one("SELECT COUNT(*) AS n FROM work")["n"]

    where = config.SQLITE_PATH if config.DB_TYPE == "sqlite" else f"MySQL {config.MYSQL['database']}"
    print(f"DB 준비 완료 ({where}) — 작품 {n}개")


if __name__ == "__main__":
    main()
