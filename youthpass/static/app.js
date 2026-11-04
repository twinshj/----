// 청년문화예술패스 사용처 추천 - 프론트엔드
const state = { platform: "", region: "", genre: "", q: "", sort: "popular", passOnly: true };
const $ = (sel) => document.querySelector(sel);
let META = {};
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

// ---------- 가까운 곳에서 보기 (카카오맵) ----------
// 영화는 체인 극장 중 가장 가까운 지점을 찾고, 공연·전시는 공연장까지의 거리를 보여준다.
const THEATER_BRAND = { cgv: "CGV", megabox: "메가박스", lotte: "롯데시네마" };
const SEARCH_RADIUS = 20000; // m, 카카오 장소검색 최대값

let kakaoReady = null;
function loadKakao(key) {
  kakaoReady ||= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${encodeURIComponent(key)}&autoload=false&libraries=services`;
    s.onload = () => (window.kakao?.maps ? kakao.maps.load(resolve) : reject(new Error("sdk")));
    s.onerror = () => reject(new Error("sdk"));
    document.head.appendChild(s);
  }).catch((e) => { kakaoReady = null; throw e; });
  return kakaoReady;
}

function fmtDist(m) { return m < 1000 ? `${Math.round(m)}m` : `${(m / 1000).toFixed(1)}km`; }

function haversine(a, b) {
  const R = 6371000, rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad, dLng = (b.lng - a.lng) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function keywordSearch(query, opts = {}) {
  const places = new kakao.maps.services.Places();
  return new Promise((resolve) => places.keywordSearch(query, (data, status) =>
    resolve(status === kakao.maps.services.Status.OK ? data : []), opts));
}

function addressSearch(addr) {
  const geocoder = new kakao.maps.services.Geocoder();
  return new Promise((resolve) => geocoder.addressSearch(addr, (data, status) =>
    resolve(status === kakao.maps.services.Status.OK ? data : [])));
}

function myPosition() {
  return new Promise((resolve, reject) => {
    if (!window.isSecureContext || !navigator.geolocation) {
      return reject(new Error("이 주소(http)에서는 브라우저가 위치 정보를 막아요. 동네나 역 이름을 입력해 주세요."));
    }
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude, name: "내 위치" }),
      () => reject(new Error("위치 권한이 거부됐어요. 동네나 역 이름을 입력해 주세요.")),
      { enableHighAccuracy: true, timeout: 10000 });
  });
}

async function placeFromText(text) {
  const [hit] = await keywordSearch(text);
  if (!hit) throw new Error(`'${text}' 위치를 찾지 못했어요.`);
  return { lat: Number(hit.y), lng: Number(hit.x), name: hit.place_name };
}

// 작품을 볼 수 있는 장소 후보를 origin에서 가까운 순으로 반환
async function findPlaces(w, origin) {
  const loc = new kakao.maps.LatLng(origin.lat, origin.lng);
  const toPlace = (d) => ({
    name: d.place_name, address: d.road_address_name || d.address_name,
    lat: Number(d.y), lng: Number(d.x), url: d.place_url,
  });

  // 영화: 패스 결제 가능한 체인(없으면 판매 체인 전체, 그것도 없으면 3사)의 가까운 지점
  const passCodes = w.platforms.filter((p) => p.pass).map((p) => p.code);
  const codes = (passCodes.length ? passCodes : w.platforms.map((p) => p.code))
    .filter((c) => THEATER_BRAND[c]);
  if (w.genre === "영화" || codes.length) {
    const brands = (codes.length ? codes : Object.keys(THEATER_BRAND)).map((c) => THEATER_BRAND[c]);
    const results = await Promise.all(brands.map((b) => keywordSearch(b, {
      location: loc, radius: SEARCH_RADIUS, sort: kakao.maps.services.SortBy.DISTANCE,
    }).then((rows) => rows
      // 본사·사무실 등을 빼고 실제 영화관만 (카카오 분류: "... > 영화,영상 > 영화관")
      .filter((d) => d.place_name.replace(/\s/g, "").toUpperCase().startsWith(b.toUpperCase())
        && (d.category_name || "").includes("영화관"))
      .map(toPlace))));
    return results.flat()
      .map((p) => ({ ...p, dist: haversine(origin, p) }))
      .sort((a, b) => a.dist - b.dist).slice(0, 5);
  }

  // 공연·전시: 공연장 한 곳 (DB 좌표 → 장소명 검색 → 주소 검색 순)
  let venue = null;
  if (w.venue_lat != null && w.venue_lng != null) {
    venue = { name: w.venue, address: w.venue_address, lat: w.venue_lat, lng: w.venue_lng };
  }
  if (!venue && w.venue) {
    const [hit] = await keywordSearch(w.venue);
    if (hit) venue = toPlace(hit);
  }
  if (!venue && w.venue_address) {
    const [hit] = await addressSearch(w.venue_address);
    if (hit) venue = { name: w.venue, address: w.venue_address, lat: Number(hit.y), lng: Number(hit.x) };
  }
  return venue ? [{ ...venue, dist: haversine(origin, venue) }] : [];
}

function routeUrl(origin, p) {
  const clean = (s) => String(s).replace(/[,/]/g, " ");
  return `https://map.kakao.com/link/from/${encodeURIComponent(clean(origin.name))},${origin.lat},${origin.lng}`
       + `/to/${encodeURIComponent(clean(p.name))},${p.lat},${p.lng}`;
}

function drawMap(el, origin, places) {
  el.hidden = false;
  el.innerHTML = "";
  const map = new kakao.maps.Map(el, { center: new kakao.maps.LatLng(origin.lat, origin.lng), level: 6 });
  const bounds = new kakao.maps.LatLngBounds();
  const add = (p, label, mine) => {
    const pos = new kakao.maps.LatLng(p.lat, p.lng);
    bounds.extend(pos);
    new kakao.maps.CustomOverlay({
      map, position: pos, yAnchor: 1.3,
      content: `<div class="pin ${mine ? "me" : ""}">${esc(label)}</div>`,
    });
  };
  add(origin, origin.name, true);
  places.forEach((p, i) => add(p, `${i + 1}. ${p.name}`));
  map.setBounds(bounds, 40, 40, 40, 40);
}

async function showNearby(w, root, getOrigin) {
  const msg = root.querySelector(".near-msg");
  const list = root.querySelector(".near-list");
  msg.textContent = "찾는 중…";
  list.innerHTML = "";
  try {
    await loadKakao(META.kakao_js_key);
  } catch {
    msg.textContent = "지도를 불러오지 못했어요. 카카오 JavaScript 키와 등록된 사이트 주소를 확인해 주세요.";
    return;
  }
  try {
    const origin = await getOrigin();
    const places = await findPlaces(w, origin);
    if (!places.length) {
      msg.textContent = w.genre === "영화"
        ? `반경 ${fmtDist(SEARCH_RADIUS)} 안에 해당 극장이 없어요.`
        : `'${w.venue || "공연장"}' 위치를 지도에서 찾지 못했어요.`;
      return;
    }
    msg.textContent = `${origin.name} 기준 · 직선거리`;
    drawMap(root.querySelector(".near-map"), origin, places);
    list.innerHTML = places.map((p, i) => `
      <li>
        <div><b>${i + 1}. ${esc(p.name)}</b> <span class="dist">${fmtDist(p.dist)}</span>
          <br><small>${esc(p.address || "")}</small></div>
        <div class="near-links">
          ${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">상세</a>` : ""}
          <a href="${esc(routeUrl(origin, p))}" target="_blank" rel="noopener">길찾기</a>
        </div>
      </li>`).join("");
  } catch (err) {
    msg.textContent = err.message;
  }
}

function setupNearby(w, root) {
  if (!META.kakao_js_key) {
    root.innerHTML = `<p class="msg">.env에 KAKAO_JS_KEY를 넣으면 가까운 장소를 지도로 보여드려요.</p>`;
    return;
  }
  root.innerHTML = `
    <div class="near-ctl">
      <button type="button" class="near-me">📍 내 위치로 찾기</button>
      <form class="near-form">
        <input name="q" type="search" placeholder="동네·역 이름 (예: 강남역)">
        <button type="submit">찾기</button>
      </form>
    </div>
    <p class="msg near-msg">${window.isSecureContext ? "" : "와이파이 주소(http)로 접속하면 위치 권한이 막혀요. 동네·역 이름으로 찾아 주세요."}</p>
    <div class="near-map" hidden></div>
    <ol class="near-list"></ol>`;
  root.querySelector(".near-me").addEventListener("click", () => showNearby(w, root, myPosition));
  root.querySelector(".near-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = e.target.q.value.trim();
    if (q) showNearby(w, root, () => placeFromText(q));
  });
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

    <h3>${w.genre === "영화" ? "가까운 극장" : "공연장 위치"}</h3>
    <div id="near"></div>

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

  setupNearby(w, $("#near"));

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
  const meta = META = await api("/api/meta");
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
