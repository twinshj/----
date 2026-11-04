# 패스로 뭐 보지 — 청년문화예술패스 사용처 추천 웹

청년문화예술패스로 결제 가능한 공연·전시·영화를 **인기순**으로 추천하는 웹 서비스입니다.

- 서버: Python (Flask)
- DB: SQLite(기본) 또는 MySQL — 둘 다 **DBeaver**로 열어 관리
- 데이터: KOPIS 오픈API(작품·예매 순위) + 패스 적용 목록 CSV + 이용자 피드백

## 1. 실행

```bash
pip install -r requirements.txt
cp .env.example .env                       # Windows: copy .env.example .env
python scripts/init_db.py --sample         # 테이블 + 개발용 샘플 데이터
python run.py                              # http://127.0.0.1:8000
```

샘플 데이터는 실제 작품이 아니며 `source='sample'`로 저장됩니다. 화면 상단에 안내 문구가 뜹니다.
실데이터로 바꿀 때는 `python scripts/init_db.py --reset` 후 아래 3번 순서로 넣으세요.

## 2. DBeaver로 DB 관리

### SQLite (기본)
1. DBeaver → **새 데이터베이스 연결** → **SQLite** 선택
2. Path에 `data/youthpass.db` 파일 지정 → 드라이버 다운로드 안내가 뜨면 확인
3. 테이블 목록에서 `work`, `platform` 등을 열어 바로 수정 가능
4. 한눈에 보려면 **뷰 `v_work_summary`** (작품별 최근 순위·평점·패스 가능 예매처)

> 서버가 켜져 있어도 DBeaver에서 수정할 수 있습니다. 수정 후 DBeaver에서 **커밋(Save)** 해야 반영됩니다.

### MySQL로 바꾸기
1. DBeaver에서 MySQL 연결 → `CREATE DATABASE youthpass DEFAULT CHARACTER SET utf8mb4;`
2. `.env` 수정
   ```
   DB_TYPE=mysql
   MYSQL_HOST=127.0.0.1
   MYSQL_USER=root
   MYSQL_PASSWORD=비밀번호
   MYSQL_DATABASE=youthpass
   ```
3. `python scripts/init_db.py --sample` (스키마는 `sql/schema_mysql.sql`)

## 3. 실제 데이터 넣기

| 단계 | 명령 | 하는 일 |
|---|---|---|
| ① 작품 목록 | `python scripts/collect_kopis.py works` | KOPIS에서 공연중/예정 작품 수집 |
| ② 인기 순위 | `python scripts/collect_kopis.py ranks` | 어제 예매상황판 순위를 스냅샷으로 저장 (매일 실행) |
| ③ 패스 적용 여부 | `python scripts/import_pass_list.py data/pass_list.csv` | 공식 누리집·예매처에서 확인한 적용 작품 반영 |

- KOPIS 키: kopis.or.kr에서 오픈API 신청 → `.env`의 `KOPIS_API_KEY`
- 처음엔 `--dump`로 원본 XML을 확인하세요. 응답 필드가 명세서와 다르면 `collect_kopis.py`의 필드명을 맞춰 주면 됩니다.
- KOPIS에는 패스 적용 여부가 없으므로 ③은 꼭 필요합니다. 양식: `data/pass_list_template.csv`
- ②를 매일 돌려야 '최근 상승세'가 계산됩니다 (Windows 작업 스케줄러 / cron).
- 영화 순위는 KOBIS(영화진흥위원회) API를 같은 방식으로 붙이면 됩니다 (확장 과제).

## 4. 인기 점수

```
점수 = 0.50·예매순위 + 0.15·최근 상승세 + 0.20·이용자 평점 + 0.15·패스 이용 응답   (0~100)
```

| 항목 | 계산 |
|---|---|
| 예매 순위 | 최근 순위 r → (51 − r) / 50, 50위 밖은 0 |
| 최근 상승세 | 7일 전 대비 순위 변화, 0.5 = 변화 없음 |
| 이용자 평점 | 베이지안 평균 (평가 수가 적으면 3.5점 쪽으로 보정) |
| 패스 이용 응답 | "패스로 봤어요" 수, 로그 정규화 |

가중치는 `.env`의 `W_RANK`, `W_TREND`, `W_RATING`, `W_PASS_USE`로 바꿀 수 있어 논문에서 가중치별 추천 결과를 비교하기 좋습니다.
상세 화면에 항목별 점수가 표시되어 "왜 이 작품이 위에 있는지" 설명할 수 있습니다.

## 5. API

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/meta` | 예매처·장르·지역 목록 |
| GET | `/api/works?platform=nol&genre=뮤지컬&region=서울&q=&sort=popular\|ending\|price&pass_only=1` | 추천 목록 |
| GET | `/api/works/<id>` | 상세 (점수 근거, 30일 순위, 후기) |
| POST | `/api/works/<id>/feedback` | `{"rating":1~5, "used_pass":true, "comment":"..."}` |

## 6. 폴더 구조

```
app/        config.py(설정)  db.py(SQLite/MySQL 공통)  popularity.py(점수)  main.py(API)
scripts/    init_db.py  collect_kopis.py  import_pass_list.py
sql/        schema_sqlite.sql  schema_mysql.sql
static/     index.html  style.css  app.js
data/       youthpass.db(생성됨)  pass_list_template.csv
```

## 참고
- 협력 예매처 기본값은 2026년 2월 발표 기준 7곳입니다. 늘어나면 DBeaver에서 `platform` 테이블에 행을 추가하세요.
- 예매처 랭킹을 크롤링해 순위를 보강할 경우 각 사이트의 robots.txt와 이용약관을 먼저 확인하세요.
- 전체 관객 기준 순위는 패스 이용자의 선호와 다를 수 있습니다. 서비스 내 피드백 데이터가 이 차이를 보완합니다.

## 6. 가까운 장소 지도 (카카오맵)

작품 상세 화면에서 **내 위치** 또는 **동네·역 이름**을 기준으로 볼 수 있는 곳을 지도에 표시합니다.

- 영화: 패스 결제 가능한 체인(CGV·메가박스·롯데시네마)의 가까운 지점 최대 5곳 (반경 20km)
- 공연·전시: 공연장 위치와 거리 (`venue.lat/lng` → 공연장 이름 검색 → 주소 검색 순)

설정
1. developers.kakao.com → 애플리케이션 추가 → **JavaScript 키** 복사 → `.env`의 `KAKAO_JS_KEY`
2. 앱 설정 → 플랫폼 → **Web 사이트 도메인**에 접속 주소 등록 (예: `http://localhost:8000`, `http://192.168.0.12:8000`)
3. 카카오맵 사용 설정(제품 설정 → 카카오맵)이 꺼져 있으면 켭니다.

> 브라우저는 https 또는 localhost에서만 위치 권한을 줍니다. 같은 와이파이 주소(http://192.168...)로 접속하면 "내 위치" 대신 동네·역 이름으로 찾아야 합니다.
