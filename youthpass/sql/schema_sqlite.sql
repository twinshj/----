-- 청년문화예술패스 사용처 추천 서비스 스키마 (SQLite)
-- DBeaver: 새 연결 > SQLite > data/youthpass.db 파일 선택

-- 협력 예매처 (NOL티켓, 예스24, CGV ...)
CREATE TABLE IF NOT EXISTS platform (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,          -- 예: nol, yes24, cgv
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,                 -- '공연·전시' 또는 '영화'
    url         TEXT
);

-- 공연장/전시장/극장
CREATE TABLE IF NOT EXISTS venue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kopis_id    TEXT UNIQUE,                   -- KOPIS 공연시설 ID (없으면 NULL)
    name        TEXT NOT NULL,
    region      TEXT,                          -- 시도: 서울, 부산 ...
    address     TEXT,
    lat         REAL,
    lng         REAL
);

-- 작품 (공연, 전시, 영화)
CREATE TABLE IF NOT EXISTS work (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kopis_id    TEXT UNIQUE,                   -- KOPIS 공연 ID (mt20id)
    title       TEXT NOT NULL,
    genre       TEXT NOT NULL,                 -- 뮤지컬, 연극, 클래식, 전시, 영화 ...
    start_date  TEXT,                          -- YYYY-MM-DD
    end_date    TEXT,                          -- YYYY-MM-DD
    venue_id    INTEGER REFERENCES venue(id),
    region      TEXT,
    min_price   INTEGER,                       -- 최저가(원)
    poster_url  TEXT,
    source      TEXT NOT NULL DEFAULT 'manual',-- sample / kopis / manual
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- 작품별 예매처 판매 및 패스 적용 여부
CREATE TABLE IF NOT EXISTS work_platform (
    work_id         INTEGER NOT NULL REFERENCES work(id) ON DELETE CASCADE,
    platform_id     INTEGER NOT NULL REFERENCES platform(id),
    pass_applicable INTEGER NOT NULL DEFAULT 0, -- 1 = 청년문화예술패스 결제 가능
    link_url        TEXT,
    checked_at      TEXT,                       -- 마지막 확인일
    PRIMARY KEY (work_id, platform_id)
);

-- 일자별 인기 순위 스냅샷 (KOPIS 예매상황판, 예매처 랭킹 등)
CREATE TABLE IF NOT EXISTS popularity_snapshot (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    work_id     INTEGER NOT NULL REFERENCES work(id) ON DELETE CASCADE,
    snap_date   TEXT NOT NULL,                 -- YYYY-MM-DD
    rank_value  INTEGER NOT NULL,              -- 1위 = 1
    source      TEXT NOT NULL,                 -- kopis / nol / sample ...
    UNIQUE (work_id, snap_date, source)
);

-- 서비스 이용자 피드백 (자체 수집 데이터)
CREATE TABLE IF NOT EXISTS user_feedback (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    work_id     INTEGER NOT NULL REFERENCES work(id) ON DELETE CASCADE,
    rating      INTEGER CHECK (rating BETWEEN 1 AND 5),
    used_pass   INTEGER NOT NULL DEFAULT 0,    -- 1 = 패스로 관람함
    comment     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_work_dates   ON work(end_date, start_date);
CREATE INDEX IF NOT EXISTS idx_snap_work    ON popularity_snapshot(work_id, snap_date);
CREATE INDEX IF NOT EXISTS idx_feedback_wk  ON user_feedback(work_id);

-- DBeaver에서 보기 편한 뷰: 작품별 최근 순위와 피드백 요약
CREATE VIEW IF NOT EXISTS v_work_summary AS
SELECT w.id, w.title, w.genre, w.region, w.start_date, w.end_date, w.source,
       (SELECT rank_value FROM popularity_snapshot s
         WHERE s.work_id = w.id ORDER BY snap_date DESC LIMIT 1) AS latest_rank,
       (SELECT ROUND(AVG(rating), 2) FROM user_feedback f WHERE f.work_id = w.id) AS avg_rating,
       (SELECT COUNT(*) FROM user_feedback f WHERE f.work_id = w.id AND used_pass = 1) AS pass_use_count,
       (SELECT GROUP_CONCAT(p.name, ', ') FROM work_platform wp JOIN platform p ON p.id = wp.platform_id
         WHERE wp.work_id = w.id AND wp.pass_applicable = 1) AS pass_platforms
FROM work w;
