"""
청년세대(15~19세 · 20대 · 30대) 문화예술행사 관람률 증감률 시각화
 - 위: 연도별 관람률 추이 (전체 평균을 회색 기준선으로)
 - 아래: 전년 대비 증감률(%) = (올해 관람률 - 전년 관람률) / 전년 관람률 × 100
입력: KOSIS 원본 엑셀 (데이터 시트)
"""
import sys
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

OUTPUT = sys.argv[2] if len(sys.argv) > 2 else "청년세대_관람률_증감률.png"

YOUTH = ["15~19세", "20대", "30대"]
COLORS = {"15~19세": "#2a78d6", "20대": "#eb6834", "30대": "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e0"

# ---------- 한글 폰트 설정 ----------
for name in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR"]:
    if any(name in f.name for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False

# ---------- 데이터 전처리 ----------
df = pd.read_excel('프로젝트\데이터파일\문화예술행사_관람률_2018~2025.xlsx''', sheet_name="데이터", header=[0, 1])
cols = list(df.columns)
cols[0], cols[1] = ("분류1", ""), ("분류2", "")
df.columns = pd.MultiIndex.from_tuples(cols)
df[("분류1", "")] = df[("분류1", "")].replace("", pd.NA).ffill()
df = df.set_index(("분류2", ""))

# 관람률(관람함) 열만 추출 → 행: 그룹, 열: 연도
rate = df.xs("관람함", axis=1, level=1)
rate = rate.replace("-", pd.NA).apply(pd.to_numeric, errors="coerce")
rate.columns = rate.columns.astype(int)

youth = rate.loc[YOUTH]          # 청년세대
total = rate.loc["소계"]         # 전체 평균

# 전년 대비 증감률(%)
change = youth.pct_change(axis=1).mul(100).round(1).drop(columns=youth.columns[0])
# 참고: %p 증감을 쓰려면 → youth.diff(axis=1)

print("[관람률(%)]\n", youth, "\n")
print("[전년 대비 증감률(%)]\n", change)

# ---------- 시각화 ----------
years = youth.columns.tolist()
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 9.5), gridspec_kw={"height_ratios": [1, 1.1]})
fig.patch.set_facecolor("white")

def style(ax):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.tick_params(colors=INK2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)

# (1) 관람률 추이
style(ax1)
ax1.plot(years, total.values, color="#9b9a95", lw=1.5, ls="--", label="전체 평균")
for g in YOUTH:
    ax1.plot(years, youth.loc[g], color=COLORS[g], lw=2, marker="o", ms=6,
             markeredgecolor="white", markeredgewidth=1.5, label=g)

# 끝점 라벨: 겹치지 않도록 최소 간격(4.5%p) 확보
ends = sorted(((youth.loc[g, years[-1]], g) for g in YOUTH), reverse=True)
label_y, prev = {}, None
for v, g in ends:
    y = v if prev is None else min(v, prev - 4.5)
    label_y[g], prev = y, y
for g in YOUTH:
    ax1.annotate(g, (years[-1], youth.loc[g, years[-1]]), xytext=(years[-1] + 0.12, label_y[g]),
                 textcoords="data", va="center", color=INK, fontsize=10)
ax1.annotate("전체", (years[-1], total[years[-1]]), xytext=(8, 0),
             textcoords="offset points", va="center", color=INK2, fontsize=10)
ax1.axvspan(2019.5, 2021.5, color="#f2f1ec", zorder=0)
ax1.text(2020.5, 101, "코로나19", ha="center", va="bottom", color=INK2, fontsize=9)
ax1.set_ylim(0, 105)
ax1.set_xlim(years[0] - 0.3, years[-1] + 0.7)
ax1.set_xticks(years)
ax1.set_ylabel("관람률 (%)", color=INK2)
ax1.set_title("청년세대 문화예술행사 관람률 추이", loc="left", fontsize=14,
              color=INK, fontweight="bold", pad=22)
ax1.legend(ncol=4, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0),
           fontsize=9.5, labelcolor=INK2)

# (2) 전년 대비 증감률 (그룹 막대)
style(ax2)
cyears = change.columns.tolist()
w = 0.26
for i, g in enumerate(YOUTH):
    x = [y + (i - 1) * (w + 0.02) for y in cyears]
    vals = change.loc[g].values
    ax2.bar(x, vals, width=w, color=COLORS[g], label=g, edgecolor="white", linewidth=0)
    # 극단값(코로나 하락·회복)만 직접 라벨
    for xi, v in zip(x, vals):
        if abs(v) >= 20:
            ax2.text(xi, v + (2 if v > 0 else -2), f"{v:+.0f}%", ha="center",
                     va="bottom" if v > 0 else "top", fontsize=8.5, color=INK)
ax2.axhline(0, color=INK2, lw=1)
ax2.set_xticks(cyears)
ax2.set_xticklabels([f"{y-1}→{y}" for y in cyears])
ax2.set_ylabel("전년 대비 증감률 (%)", color=INK2)
ax2.set_ylim(change.min().min() * 1.25, change.max().max() * 1.12)
ax2.set_title("전년 대비 관람률 증감률", loc="left", fontsize=14,
              color=INK, fontweight="bold", pad=22)
ax2.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0),
           fontsize=9.5, labelcolor=INK2)

fig.text(0.01, 0.005, "출처: 문화체육관광부 「국민문화예술활동조사」(KOSIS)  ·  증감률 = (당해 − 전년) ÷ 전년 × 100",
         fontsize=8.5, color=INK2)
plt.tight_layout(rect=(0, 0.02, 1, 1), h_pad=3)
plt.savefig(OUTPUT, dpi=200, bbox_inches="tight")
print(f"\n저장 완료: {OUTPUT}")