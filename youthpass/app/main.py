"""청년문화예술패스 사용처 추천 서버 (Flask).

실행:  python run.py   →  http://127.0.0.1:8000
"""
import datetime as dt
from collections import defaultdict

from flask import Flask, jsonify, request, send_from_directory, g

from . import config, popularity
from .db import Database

app = Flask(__name__, static_folder=str(config.BASE_DIR / "static"), static_url_path="/static")
app.json.ensure_ascii = False


# ---------------- DB 연결 (요청마다 열고 닫기) ----------------
def db() -> Database:
    if "db" not in g:
        g.db = Database()
    return g.db


@app.teardown_appcontext
def _close_db(exc):
    d = g.pop("db", None)
    if d is not None:
        if exc is None:
            d.commit()
        d.close()


def today() -> str:
    return dt.date.today().isoformat()


# ---------------- 인기 통계 모으기 ----------------
def collect_stats(work_ids: list[int]) -> dict[int, dict]:
    """작품별 최근 순위, 일주일 전 순위, 평점, 패스 이용 수."""
    stats = {wid: {"latest_rank": None, "prev_rank": None, "latest_date": None,
                   "avg_rating": None, "rating_count": 0, "pass_use_count": 0}
             for wid in work_ids}
    if not work_ids:
        return stats
    marks = ",".join("?" for _ in work_ids)
    since = (dt.date.today() - dt.timedelta(days=30)).isoformat()

    # 순위 스냅샷: 출처가 여러 개면 같은 날짜의 가장 좋은 순위 사용
    snaps = db().query(
        f"""SELECT work_id, snap_date, MIN(rank_value) AS rank_value
              FROM popularity_snapshot
             WHERE work_id IN ({marks}) AND snap_date >= ?
             GROUP BY work_id, snap_date
             ORDER BY work_id, snap_date""",
        (*work_ids, since),
    )
    by_work = defaultdict(list)
    for s in snaps:
        by_work[s["work_id"]].append((s["snap_date"], s["rank_value"]))
    for wid, rows in by_work.items():
        latest_date, latest_rank = rows[-1]
        cutoff = (dt.date.fromisoformat(latest_date)
                  - dt.timedelta(days=popularity.TREND_WINDOW)).isoformat()
        older = [r for d, r in rows if d <= cutoff]
        stats[wid].update(latest_rank=latest_rank, latest_date=latest_date,
                          prev_rank=older[-1] if older else None)

    fb = db().query(
        f"""SELECT work_id,
                   AVG(rating) AS avg_rating,
                   COUNT(rating) AS rating_count,
                   SUM(CASE WHEN used_pass = 1 THEN 1 ELSE 0 END) AS pass_use_count
              FROM user_feedback
             WHERE work_id IN ({marks})
             GROUP BY work_id""",
        tuple(work_ids),
    )
    for f in fb:
        stats[f["work_id"]].update(
            avg_rating=float(f["avg_rating"]) if f["avg_rating"] is not None else None,
            rating_count=int(f["rating_count"] or 0),
            pass_use_count=int(f["pass_use_count"] or 0),
        )
    return stats


def platforms_by_work(work_ids: list[int]) -> dict[int, list[dict]]:
    if not work_ids:
        return {}
    marks = ",".join("?" for _ in work_ids)
    rows = db().query(
        f"""SELECT wp.work_id, p.code, p.name, wp.pass_applicable, wp.link_url
              FROM work_platform wp JOIN platform p ON p.id = wp.platform_id
             WHERE wp.work_id IN ({marks})
             ORDER BY p.id""",
        tuple(work_ids),
    )
    out = defaultdict(list)
    for r in rows:
        out[r["work_id"]].append({"code": r["code"], "name": r["name"],
                                  "pass": bool(r["pass_applicable"]), "link": r["link_url"]})
    return out


def attach_scores(works: list[dict]) -> list[dict]:
    ids = [w["id"] for w in works]
    stats = collect_stats(ids)
    plats = platforms_by_work(ids)
    # 정규화 기준은 필터와 무관하게 전체 작품 중 최댓값 (목록·상세 점수가 일치하도록)
    row = db().one("""SELECT MAX(cnt) AS m FROM (
                        SELECT COUNT(*) AS cnt FROM user_feedback
                         WHERE used_pass = 1 GROUP BY work_id) t""")
    max_pass = int(row["m"] or 0) if row else 0
    for w in works:
        s = stats[w["id"]]
        w["stats"] = s
        w["popularity"] = popularity.compute(s, max_pass)
        w["platforms"] = plats.get(w["id"], [])
    return works


# ---------------- 페이지 ----------------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/favicon.ico")
def favicon():
    return "", 204


# ---------------- API ----------------
@app.get("/api/meta")
def meta():
    """필터용 목록: 예매처, 장르, 지역, 데이터 출처."""
    return jsonify({
        "platforms": db().query("SELECT code, name, category, url FROM platform ORDER BY id"),
        "genres": [r["genre"] for r in db().query(
            "SELECT DISTINCT genre FROM work ORDER BY genre")],
        "regions": [r["region"] for r in db().query(
            "SELECT DISTINCT region FROM work WHERE region IS NOT NULL ORDER BY region")],
        "sources": [r["source"] for r in db().query("SELECT DISTINCT source FROM work")],
        "weights": config.WEIGHTS,
        "kakao_js_key": config.KAKAO_JS_KEY,
        "today": today(),
    })


@app.get("/api/works")
def list_works():
    """추천 목록.
    쿼리 파라미터: platform(예매처 code), genre, region, q(제목 검색),
                  sort(popular|ending|price), pass_only(1/0), limit
    """
    platform = request.args.get("platform") or None
    genre = request.args.get("genre") or None
    region = request.args.get("region") or None
    q = (request.args.get("q") or "").strip()
    sort = request.args.get("sort", "popular")
    pass_only = request.args.get("pass_only", "1") == "1"
    limit = min(int(request.args.get("limit", 60)), 200)

    where = ["(w.end_date IS NULL OR w.end_date >= ?)"]
    params: list = [today()]
    if genre:
        where.append("w.genre = ?"); params.append(genre)
    if region:
        where.append("w.region = ?"); params.append(region)
    if q:
        where.append("w.title LIKE ?"); params.append(f"%{q}%")
    if platform or pass_only:
        sub = ["wp.work_id = w.id"]
        if pass_only:
            sub.append("wp.pass_applicable = 1")
        if platform:
            sub.append("p.code = ?"); params.append(platform)
        where.append(
            "EXISTS (SELECT 1 FROM work_platform wp JOIN platform p ON p.id = wp.platform_id "
            "WHERE " + " AND ".join(sub) + ")")

    works = db().query(
        f"""SELECT w.id, w.title, w.genre, w.region, w.start_date, w.end_date,
                   w.min_price, w.poster_url, w.source, v.name AS venue
              FROM work w LEFT JOIN venue v ON v.id = w.venue_id
             WHERE {' AND '.join(where)}""",
        tuple(params),
    )
    works = attach_scores(works)

    if sort == "ending":
        works.sort(key=lambda w: (w["end_date"] or "9999-12-31", -w["popularity"]["score"]))
    elif sort == "price":
        works.sort(key=lambda w: (w["min_price"] is None, w["min_price"] or 0,
                                  -w["popularity"]["score"]))
    else:
        works.sort(key=lambda w: -w["popularity"]["score"])

    for i, w in enumerate(works, 1):
        w["position"] = i
    return jsonify({"count": len(works), "items": works[:limit]})


@app.get("/api/works/<int:work_id>")
def work_detail(work_id: int):
    w = db().one(
        """SELECT w.*, v.name AS venue, v.address AS venue_address,
                  v.lat AS venue_lat, v.lng AS venue_lng
             FROM work w LEFT JOIN venue v ON v.id = w.venue_id WHERE w.id = ?""",
        (work_id,))
    if not w:
        return jsonify({"error": "작품을 찾을 수 없습니다."}), 404
    attach_scores([w])
    since = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    w["rank_history"] = db().query(
        """SELECT snap_date, MIN(rank_value) AS rank_value FROM popularity_snapshot
            WHERE work_id = ? AND snap_date >= ? GROUP BY snap_date ORDER BY snap_date""",
        (work_id, since))
    w["recent_comments"] = db().query(
        """SELECT rating, used_pass, comment, created_at FROM user_feedback
            WHERE work_id = ? AND comment IS NOT NULL AND comment <> ''
            ORDER BY id DESC LIMIT 5""",
        (work_id,))
    return jsonify(w)


@app.post("/api/works/<int:work_id>/feedback")
def add_feedback(work_id: int):
    body = request.get_json(silent=True) or {}
    rating = body.get("rating")
    if rating is not None:
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            return jsonify({"error": "평점은 1~5 사이 숫자여야 합니다."}), 400
        if not 1 <= rating <= 5:
            return jsonify({"error": "평점은 1~5 사이 숫자여야 합니다."}), 400
    used_pass = 1 if body.get("used_pass") else 0
    comment = (body.get("comment") or "").strip()[:500] or None
    if rating is None and not used_pass and not comment:
        return jsonify({"error": "평점, 패스 이용 여부, 후기 중 하나는 입력해 주세요."}), 400
    if not db().one("SELECT id FROM work WHERE id = ?", (work_id,)):
        return jsonify({"error": "작품을 찾을 수 없습니다."}), 404

    db().execute(
        "INSERT INTO user_feedback (work_id, rating, used_pass, comment) VALUES (?, ?, ?, ?)",
        (work_id, rating, used_pass, comment))
    return jsonify({"ok": True}), 201
