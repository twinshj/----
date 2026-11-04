-- 청년문화예술패스 사용처 추천 서비스 스키마 (MySQL / MariaDB)
-- DBeaver에서 youthpass 데이터베이스를 만든 뒤 이 파일을 실행하거나,
-- .env에서 DB_TYPE=mysql로 설정하고 python scripts/init_db.py 를 실행하세요.

CREATE TABLE IF NOT EXISTS platform (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(30)  NOT NULL UNIQUE,
    name        VARCHAR(50)  NOT NULL,
    category    VARCHAR(20)  NOT NULL,
    url         VARCHAR(255)
) DEFAULT CHARSET = utf8mb4;

CREATE TABLE IF NOT EXISTS venue (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    kopis_id    VARCHAR(20) UNIQUE,
    name        VARCHAR(200) NOT NULL,
    region      VARCHAR(20),
    address     VARCHAR(255),
    lat         DOUBLE,
    lng         DOUBLE
) DEFAULT CHARSET = utf8mb4;

CREATE TABLE IF NOT EXISTS work (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    kopis_id    VARCHAR(20) UNIQUE,
    title       VARCHAR(255) NOT NULL,
    genre       VARCHAR(30)  NOT NULL,
    start_date  DATE,
    end_date    DATE,
    venue_id    INT,
    region      VARCHAR(20),
    min_price   INT,
    poster_url  VARCHAR(500),
    source      VARCHAR(20) NOT NULL DEFAULT 'manual',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (venue_id) REFERENCES venue(id),
    INDEX idx_work_dates (end_date, start_date)
) DEFAULT CHARSET = utf8mb4;

CREATE TABLE IF NOT EXISTS work_platform (
    work_id         INT NOT NULL,
    platform_id     INT NOT NULL,
    pass_applicable TINYINT NOT NULL DEFAULT 0,
    link_url        VARCHAR(500),
    checked_at      DATE,
    PRIMARY KEY (work_id, platform_id),
    FOREIGN KEY (work_id) REFERENCES work(id) ON DELETE CASCADE,
    FOREIGN KEY (platform_id) REFERENCES platform(id)
) DEFAULT CHARSET = utf8mb4;

CREATE TABLE IF NOT EXISTS popularity_snapshot (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    work_id     INT NOT NULL,
    snap_date   DATE NOT NULL,
    rank_value  INT NOT NULL,
    source      VARCHAR(20) NOT NULL,
    UNIQUE KEY uq_snap (work_id, snap_date, source),
    INDEX idx_snap_work (work_id, snap_date),
    FOREIGN KEY (work_id) REFERENCES work(id) ON DELETE CASCADE
) DEFAULT CHARSET = utf8mb4;

CREATE TABLE IF NOT EXISTS user_feedback (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    work_id     INT NOT NULL,
    rating      TINYINT CHECK (rating BETWEEN 1 AND 5),
    used_pass   TINYINT NOT NULL DEFAULT 0,
    comment     VARCHAR(500),
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_feedback_wk (work_id),
    FOREIGN KEY (work_id) REFERENCES work(id) ON DELETE CASCADE
) DEFAULT CHARSET = utf8mb4;

CREATE OR REPLACE VIEW v_work_summary AS
SELECT w.id, w.title, w.genre, w.region, w.start_date, w.end_date, w.source,
       (SELECT rank_value FROM popularity_snapshot s
         WHERE s.work_id = w.id ORDER BY snap_date DESC LIMIT 1) AS latest_rank,
       (SELECT ROUND(AVG(rating), 2) FROM user_feedback f WHERE f.work_id = w.id) AS avg_rating,
       (SELECT COUNT(*) FROM user_feedback f WHERE f.work_id = w.id AND used_pass = 1) AS pass_use_count,
       (SELECT GROUP_CONCAT(p.name SEPARATOR ', ') FROM work_platform wp JOIN platform p ON p.id = wp.platform_id
         WHERE wp.work_id = w.id AND wp.pass_applicable = 1) AS pass_platforms
FROM work w;
