"""인기 점수 계산.

score = w_rank·순위점수 + w_trend·상승세 + w_rating·평점점수 + w_pass·패스이용점수
각 항목은 0~1로 정규화하며, 화면과 논문에서 근거를 보여줄 수 있도록 항목별 값도 함께 반환합니다.
"""
import math

from . import config

RANK_DEPTH = 50          # 이 순위 밖은 순위점수 0
TREND_WINDOW = 7         # 며칠 전 순위와 비교할지
RATING_PRIOR_MEAN = 3.5  # 평가가 적을 때 끌어당길 기본 평점 (베이지안 평균)
RATING_PRIOR_N = 5       # 기본 평점의 가상 표본 수


def rank_score(rank: int | None) -> float:
    if rank is None or rank > RANK_DEPTH:
        return 0.0
    return (RANK_DEPTH + 1 - rank) / RANK_DEPTH


def trend_score(latest: int | None, before: int | None) -> float:
    """순위가 올랐으면 0.5보다 크고, 내려갔으면 작다. 비교 불가면 0.5(중립)."""
    if latest is None or before is None:
        return 0.5
    delta = (before - latest) / RANK_DEPTH          # 양수 = 상승
    return max(0.0, min(1.0, 0.5 + delta * 2))


def rating_score(avg: float | None, n: int) -> float:
    """평가 수가 적으면 기본값 쪽으로 보정한 평균을 0~1로 변환."""
    total = (avg or 0) * n + RATING_PRIOR_MEAN * RATING_PRIOR_N
    shrunk = total / (n + RATING_PRIOR_N)
    return (shrunk - 1) / 4


def pass_use_score(count: int, max_count: int) -> float:
    if max_count <= 0:
        return 0.0
    return math.log1p(count) / math.log1p(max_count)


def compute(stats: dict, max_pass_use: int) -> dict:
    """stats: latest_rank, prev_rank, avg_rating, rating_count, pass_use_count"""
    parts = {
        "rank": rank_score(stats.get("latest_rank")),
        "trend": trend_score(stats.get("latest_rank"), stats.get("prev_rank")),
        "rating": rating_score(stats.get("avg_rating"), stats.get("rating_count") or 0),
        "pass_use": pass_use_score(stats.get("pass_use_count") or 0, max_pass_use),
    }
    w = config.WEIGHTS
    total = sum(w[k] * v for k, v in parts.items()) / (sum(w.values()) or 1)
    return {
        "score": round(total * 100, 1),
        "breakdown": {k: round(v, 3) for k, v in parts.items()},
        "weights": w,
    }
