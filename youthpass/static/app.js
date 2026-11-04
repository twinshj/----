// 청년문화예술패스 사용처 추천 - 프론트엔드
const state = { platform: "", region: "", genre: "", q: "", sort: "popular", passOnly: true };
const $ = (sel) => document.querySelector(sel);
const PART_LABEL = { rank: "예매 순위", trend: "최근 상승세", rating: "이용자 평점", pass_use: "패스 이용 응답" };
const GENRE_COLOR = {
  뮤지컬: "#c2410c", 연극: "#7c3aed", 클래식: "#0f766e", 전시: "#2563eb",
  영화: "#334155", 무용: "#be185d", 국악: "#a16207", 콘서트: "#dc2626",
};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts) {
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `요청 실패 (${res.status})`);
  return data;
}

function dday(end) {
  if (!end) return null;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const diff = Math.round((new Date(end + "T00:00:00") - today) / 86400000);
  return diff;
}

function fmtDate(s) { return s ? s.slice(5).replace("-", ".") : ""; }
function fmtPrice(n) { return n == null ? "가격 정보 없음" : n === 0 ? "무료" : `${n.toLocaleString()}원~`; }

function thumb(w) {
  if (w.poster_url) return `<img class="thumb" src="${esc(w.poster_url)}" alt="" loading="lazy">`;
  const c = GENRE_COLOR[w.genre] || "#57534e";
  return `<div class="thumb" style="background:${c}">${esc(w.genre)}</div>`;
}

function trendMark(s) {
  if (s.latest_rank == null || s.prev_rank == null) return "";
  const d = s.prev_rank - s.latest_rank;
  if (d > 0) return `<span class="up">▲${d}</span>`;
  if (d < 0) return `<span class="down">▼${-d}</span>`;
  return "–";
}

// ---------- 목록 ----------
async function loadList() {
  const p = new URLSearchParams({
    sort: state.sort, pass_only: state.passOnly ? "1" : "0",
    ...(state.platform && { platform: state.platform }),
    ...(state.region && { region: state.region }),
    ...(state.genre && { genre: state.genre }),
    ...(state.q && { q: state.q }),
  });
  const data = await api(`/api/works?${p}`);
  $("#result-count").textContent = `${data.count}개 작품`;
  $("#empty").hidden = data.count > 0;
  $("#list").innerHTML = data.items.map((w) => {
    const d = dday(w.end_date);
    const pass = w.platforms.filter((x) => x.pass);
    const s = w.stats;
    return `
      <li class="item" tabindex="0" data-id="${w.id}">
        <div class="pos">${w.position}</div>
        ${thumb(w)}
        <div>
          <p class="title">${esc(w.title)}</p>
          <p class="meta">${esc(w.genre)} · ${esc(w.venue || "장소 미정")} · ${esc(w.region || "")}
            · ${fmtDate(w.start_date)}–${fmtDate(w.end_date)}</p>
          <div class="badges">
            ${d != null && d <= 7 ? `<span class="badge dday">${d === 0 ? "오늘 마감" : `D-${d}`}</span>` : ""}
            ${pass.map((x) => `<span class="badge pass">${esc(x.name)}</span>`).join("")}
            <span class="badge">${fmtPrice(w.min_price)}</span>
          </div>
        </div>
        <div class="score">
          <b>${w.popularity.score}</b>
          <small>${s.latest_rank ? `예매 ${s.latest_rank}위 ${trendMark(s)}` : "순위 없음"}</small>
          <div class="bar"><i style="width:${w.popularity.score}%"></i></div>
        </div>
      </li>`;
  }).join("");
}

// ---------- 상세 ----------
function sparkline(hist) {
  if (hist.length < 2) return `<p class="msg">순위 기록이 부족합니다.</p>`;
  const W = 500, H = 70, pad = 14;
  const ranks = hist.map((h) => h.rank_value);
  const lo = Math.min(...ranks), hi = Math.max(...ranks);
  const x = (i) => pad + (i * (W - pad * 2)) / (hist.length - 1);
  const y = (r) => hi === lo ? H / 2 : pad + ((r - lo) * (H - pad * 2)) / (hi - lo); // 1위가 위
  const d = hist.map((h, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(h.rank_value).toFixed(1)}`).join("");
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"
            aria-label="최근 순위 변화: ${ranks[0]}위에서 ${ranks.at(-1)}위">
    <line class="axis" x1="${pad}" x2="${W - pad}" y1="${H - 1}" y2="${H - 1}"/>
    <path d="${d}"/>
    <text x="${pad}" y="10">${lo}위</text><text x="${pad}" y="${H - 4}">${hi}위</text>
  </svg>`;
}

async function openDetail(id) {
  const w = await api(`/api/works/${id}`);
  const pop = w.popularity;
  const body = $("#detail-body");
  body.innerHTML = `
    <h2>${esc(w.title)}</h2>
    <p class="meta">${esc(w.genre)} · ${esc(w.venue || "")} ${w.venue_address ? `(${esc(w.venue_address)})` : ""}<br>
      ${esc(w.start_date || "")} ~ ${esc(w.end_date || "")} · ${fmtPrice(w.min_price)}</p>

    <h3>예매처</h3>
    <div class="links">${w.platforms.map((p) =>
      `<a class="${p.pass ? "pass" : ""}" href="${esc(p.link || "#")}" target="_blank" rel="noopener">
        ${esc(p.name)}${p.pass ? " · 패스 가능" : ""}</a>`).join("") || `<p class="msg">등록된 예매처가 없습니다.</p>`}
    </div>

    <h3>인기 점수 ${pop.score}점 — 이렇게 계산했어요</h3>
    <div class="parts">${Object.entries(pop.breakdown).map(([k, v]) => `
      <div class="part"><span>${PART_LABEL[k]} ×${pop.weights[k]}</span>
        <div class="bar"><i style="width:${v * 100}%"></i></div><span>${Math.round(v * 100)}</span></div>`).join("")}
    </div>

    <h3>최근 30일 예매 순위</h3>
    ${sparkline(w.rank_history)}

    <h3>관람했나요?</h3>
    <form class="fb" id="fb">
      <div class="stars" role="radiogroup" aria-label="평점">
        ${[1, 2, 3, 4, 5].map((n) => `<button type="button" data-star="${n}" aria-label="${n}점">★</button>`).join("")}
      </div>
      <label class="toggle"><input type="checkbox" name="used_pass"> 청년문화예술패스로 봤어요</label>
      <textarea name="comment" maxlength="500" placeholder="짧은 후기 (선택)"></textarea>
      <button class="primary" type="submit">남기기</button>
      <p class="msg" id="fb-msg"></p>
    </form>

    ${w.recent_comments.length ? `<h3>최근 후기</h3><ul class="comments">${w.recent_comments.map((c) =>
      `<li>${c.rating ? "★".repeat(c.rating) + " " : ""}${c.used_pass ? "<b>패스 이용</b> · " : ""}${esc(c.comment)}</li>`).join("")}</ul>` : ""}
  `;

  let rating = null;
  body.querySelectorAll("[data-star]").forEach((b) => b.addEventListener("click", () => {
    rating = Number(b.dataset.star);
    body.querySelectorAll("[data-star]").forEach((s) => s.classList.toggle("on", Number(s.dataset.star) <= rating));
  }));
  $("#fb").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target, btn = f.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      await api(`/api/works/${id}/feedback`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rating, used_pass: f.used_pass.checked, comment: f.comment.value }),
      });
      $("#fb-msg").textContent = "고마워요! 인기 점수에 반영됩니다.";
      loadList();
    } catch (err) {
      $("#fb-msg").textContent = err.message;
    } finally { btn.disabled = false; }
  });

  $("#detail").showModal();
}

// ---------- 초기화 ----------
async function init() {
  const meta = await api("/api/meta");
  $("#sample-banner").hidden = !meta.sources.includes("sample");

  const groups = {};
  meta.platforms.forEach((p) => (groups[p.category] ||= []).push(p));
  $("#f-platform").innerHTML += Object.entries(groups).map(([cat, ps]) =>
    `<optgroup label="${esc(cat)}">${ps.map((p) => `<option value="${esc(p.code)}">${esc(p.name)}</option>`).join("")}</optgroup>`).join("");
  $("#f-region").innerHTML += meta.regions.map((r) => `<option>${esc(r)}</option>`).join("");
  $("#f-genre").innerHTML = ["", ...meta.genres].map((g) =>
    `<button class="chip ${g === "" ? "on" : ""}" data-genre="${esc(g)}">${g ? esc(g) : "전체"}</button>`).join("");

  $("#f-platform").addEventListener("change", (e) => { state.platform = e.target.value; loadList(); });
  $("#f-region").addEventListener("change", (e) => { state.region = e.target.value; loadList(); });
  $("#f-pass").addEventListener("change", (e) => { state.passOnly = e.target.checked; loadList(); });
  let t;
  $("#f-q").addEventListener("input", (e) => {
    clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.trim(); loadList(); }, 250);
  });
  $("#f-genre").addEventListener("click", (e) => {
    const b = e.target.closest("[data-genre]"); if (!b) return;
    state.genre = b.dataset.genre;
    document.querySelectorAll(".chip").forEach((c) => c.classList.toggle("on", c === b));
    loadList();
  });
  document.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => {
    state.sort = b.dataset.sort;
    document.querySelectorAll(".seg button").forEach((x) => x.classList.toggle("on", x === b));
    loadList();
  }));
  $("#list").addEventListener("click", (e) => {
    const li = e.target.closest(".item"); if (li) openDetail(li.dataset.id);
  });
  $("#list").addEventListener("keydown", (e) => {
    const li = e.target.closest(".item"); if (li && e.key === "Enter") openDetail(li.dataset.id);
  });
  $("[data-close]").addEventListener("click", () => $("#detail").close());
  $("#detail").addEventListener("click", (e) => { if (e.target.id === "detail") $("#detail").close(); });

  await loadList();
}

init().catch((err) => {
  $("#result-count").textContent = `불러오기 실패: ${err.message}`;
});
