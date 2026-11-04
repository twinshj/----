"""환경설정. 프로젝트 루트의 .env 파일 값을 읽어 환경변수로 사용합니다."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """python-dotenv 없이 간단히 .env를 읽는다 (KEY=VALUE 형식)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

# ---- DB ----
DB_TYPE = os.getenv("DB_TYPE", "sqlite").lower()          # sqlite | mysql
SQLITE_PATH = os.getenv("SQLITE_PATH", str(BASE_DIR / "data" / "youthpass.db"))
MYSQL = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "youthpass"),
}

# ---- 외부 API ----
KOPIS_API_KEY = os.getenv("KOPIS_API_KEY", "")
# 카카오맵 JavaScript 키 (developers.kakao.com → 내 애플리케이션 → 앱 키)
KAKAO_JS_KEY = os.getenv("KAKAO_JS_KEY", "")

# ---- 인기 점수 가중치 (합 = 1.0 권장, 논문 실험 시 조정) ----
WEIGHTS = {
    "rank": float(os.getenv("W_RANK", "0.50")),        # 최근 예매 순위
    "trend": float(os.getenv("W_TREND", "0.15")),      # 최근 순위 상승폭
    "rating": float(os.getenv("W_RATING", "0.20")),    # 이용자 평점
    "pass_use": float(os.getenv("W_PASS_USE", "0.15")),# 패스로 관람했다는 응답 수
}
