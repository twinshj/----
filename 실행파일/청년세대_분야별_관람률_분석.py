"""
청년세대(15~19세 · 20대 · 30대) 분야별 관람횟수 - 연도별(전년 대비) 증감률
입력: KOSIS '문화예술행사별 관람횟수 - 전체' (2019~2025, 단위: 회/1인)

증감률(%) = (당해 - 전년) / 전년 × 100
※ 원자료가 0.1회 단위라 값이 작은 분야는 증감률이 크게 튐 → 해석 주의
※ 전년 값이 0이면 계산 불가(NaN)
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

INPUT = sys.argv[1] if len(sys.argv) > 1 else "프로젝트\데이터파일\문화예술행사별_관람횟수__전체_2019~2025.xlsx"
OUT_XLSX = sys.argv[2] if len(sys.argv) > 2 else "청년세대_분야별_연도별증감률.xlsx"
OUT_PNG = sys.argv[3] if len(sys.argv) > 3 else "청년세대_분야별_연도별증감률.png"

YOUTH = ["15~19세", "20대", "30대"]
PANELS = ["영화", "대중음악/연예", "연극", "뮤지컬", "미술전시회", "총관람횟수"]  # 차트에 그릴 분야
COLORS = {"15~19세": "#2a78d6", "20대": "#eb6834", "30대": "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e0"

# ---------- 한글 폰트 ----------
for name in ["Malgun Gothic", "AppleGothic", "NanumGothic", "Noto Sans CJK KR"]:
    if any(name in f.name for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False

# ---------- 1. 전처리 ----------
df = pd.read_excel(INPUT, sheet_name="데이터", header=[0, 1])
cols = list(df.columns)
cols[0], cols[1] = ("분류1", ""), ("분류2", "")
df.columns = pd.MultiIndex.from_tuples(cols)
df[("분류1", "")] = df[("분류1", "")].replace("", pd.NA).ffill()

age = df[df[("분류1", "")] == "연령별"].set_index(("분류2", ""))
age = age.drop(columns=[("분류1", "")])
age.index.name = "연령대"
age = age.replace("-", pd.NA).apply(pd.to_numeric, errors="coerce")
age.columns.names = ["연도", "분야"]

# Long format: 연령대 × 연도 × 분야
long_df = (age.stack(level=["연도", "분야"], future_stack=True)
              .rename("관람횟수").reset_index())
long_df["연도"] = long_df["연도"].astype(int)
long_df = long_df[(long_df["분야"] != "표본수") & long_df["연령대"].isin(YOUTH)]
genres = [g for g in age.columns.get_level_values("분야").unique() if g != "표본수"]

# 총 관람횟수(9개 분야 합계) 추가
total = (long_df.groupby(["연령대", "연도"], as_index=False)["관람횟수"].sum()
                .assign(분야="총관람횟수"))
long_df = pd.concat([long_df, total], ignore_index=True)
genres_all = genres + ["총관람횟수"]

# ---------- 2. 전년 대비 증감률 ----------
piv = long_df.pivot_table(index=["분야", "연령대"], columns="연도", values="관람횟수")
piv = piv.reindex(pd.MultiIndex.from_product([genres_all, YOUTH], names=["분야", "연령대"]))
prev = piv.shift(1, axis=1)
yoy = ((piv - prev) / prev.where(prev > 0) * 100).round(1).iloc[:, 1:]
yoy.columns = [f"{c-1}→{c}" for c in yoy.columns]
print(yoy)

# ---------- 3. 저장 ----------
with pd.ExcelWriter(OUT_XLSX) as w:
    long_df.to_excel(w, sheet_name="청년_분야별_관람횟수_long", index=False)
    piv.round(2).to_excel(w, sheet_name="분야별_관람횟수_wide")
    yoy.to_excel(w, sheet_name="분야별_전년대비증감률(%)")

# ---------- 4. 시각화: 분야별 작은 차트(2×3) ----------
fig, axes = plt.subplots(2, 3, figsize=(16, 9))
x = np.arange(len(yoy.columns))
wbar = 0.26

for ax, g in zip(axes.flat, PANELS):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.tick_params(colors=INK2, length=0, labelsize=8.5)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color=INK2, lw=1)

    for i, a in enumerate(YOUTH):
        v = yoy.loc[(g, a)].values.astype(float)
        xs = x + (i - 1) * (wbar + 0.02)
        ax.bar(xs, np.nan_to_num(v), width=wbar, color=COLORS[a], label=a)
        for xi, vi in zip(xs, v):           # 계산 불가 표시
            if np.isnan(vi):
                ax.plot(xi, 0, marker="x", color=INK2, ms=5, mew=1.2)

    ax.set_xticks(x)
    ax.set_xticklabels([c.replace("→", "→\n") for c in yoy.columns])
    title = "총 관람횟수 (9개 분야 합계)" if g == "총관람횟수" else g
    ax.set_title(title, loc="left", fontsize=12.5, fontweight="bold", color=INK)
    ax.set_ylabel("전년 대비 (%)", color=INK2, fontsize=9)

handles, labels = axes.flat[0].get_legend_handles_labels()
handles.append(plt.Line2D([], [], marker="x", color=INK2, ls="", ms=6, mew=1.2))
labels.append("전년 값 0 → 산출불가")
fig.legend(handles, labels, ncol=4, frameon=False, loc="upper left",
           bbox_to_anchor=(0.01, 0.945), fontsize=10, labelcolor=INK2)
fig.suptitle("청년세대 분야별 문화예술행사 관람횟수 전년 대비 증감률 (2019~2025)",
             x=0.01, ha="left", fontsize=15, fontweight="bold", color=INK)
fig.text(0.01, 0.005,
         "출처: 문화체육관광부 「국민문화예술활동조사」(KOSIS)  ·  분야마다 세로축 범위가 다름  ·  "
         "원자료가 0.1회 단위라 영화 외 분야의 ±100% 이상 값은 반올림 영향이 큼  ·  문학·서양음악·전통예술·무용은 엑셀에 수록",
         fontsize=8, color=INK2)
plt.tight_layout(rect=(0, 0.025, 1, 0.92), h_pad=2.5, w_pad=2)
plt.savefig(OUT_PNG, dpi=200, bbox_inches="tight")
print(f"\n저장 완료: {OUT_XLSX}, {OUT_PNG}")