const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = async (url, opts = {}) => {
  const r = await fetch(url, { headers: opts.body && !(opts.body instanceof FormData) ? { "Content-Type": "application/json" } : {}, ...opts });
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return r;
};

const state = {
  creatures: [], sel: null, engine: "vieneu", voices: {}, engines: [], scriptSrc: "full",
  script: null, edited: false, options: null, job: null, es: null,
};

// ---------------- trạng thái hệ thống
async function loadStatus() {
  const s = await (await api("/api/status")).json();
  const chips = [
    [s.openrouter_key, "OpenRouter key"],
    [s.vieneu, "VieNeu"],
    [s.kokoro, "Kokoro"],
    [s.ffmpeg, "ffmpeg"],
    [s.images.mflux, "mflux offline"],
  ];
  $("#status").innerHTML = chips.map(([ok, n]) => `<span class="chip ${ok ? "ok" : "bad"}">${n}</span>`).join("");
  state.status = s;
}

// ---------------- 1. loài
async function loadCreatures() {
  state.creatures = await (await api("/api/creatures")).json();
  const chans = [...new Set(state.creatures.map((c) => c.channel))];
  $("#channelFilter").innerHTML += chans.map((c) => `<option>${esc(c)}</option>`).join("");
  renderCreatures();
}

function renderCreatures() {
  const q = $("#search").value.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  const ch = $("#channelFilter").value;
  const list = state.creatures.filter((c) => (!ch || c.channel === ch) &&
    (c.name + " " + (c.title || "") + c.slug).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").includes(q));
  let html = "", last = "";
  for (const c of list) {
    if (c.channel !== last) { html += `<div class="ch-title">${esc(c.channel)}</div>`; last = c.channel; }
    const sel = state.sel && state.sel.slug === c.slug && state.sel.channel === c.channel;
    html += `<button class="creature ${sel ? "sel" : ""}" data-ch="${esc(c.channel)}" data-slug="${esc(c.slug)}">
      <span>${esc(c.name)}<small>${esc(c.title || "Chưa có kịch bản sẵn, dùng AI viết")}</small></span>
      <span class="tags">${c.has_full ? '<i class="tag">bản dài</i>' : '<i class="tag no">chưa có</i>'}${c.has_reel ? '<i class="tag">reel</i>' : ""}</span>
    </button>`;
  }
  $("#creatures").innerHTML = html || '<p class="hint">Không tìm thấy</p>';
}

$("#creatures").addEventListener("click", (e) => {
  const b = e.target.closest(".creature");
  if (!b) return;
  state.sel = state.creatures.find((c) => c.slug === b.dataset.slug && c.channel === b.dataset.ch);
  if (!state.sel.has_full && state.scriptSrc !== "ai") setScriptSrc("ai");
  else if (state.scriptSrc === "reel" && !state.sel.has_reel) setScriptSrc("full");
  renderCreatures();
  loadScriptPreview();
});
$("#search").addEventListener("input", renderCreatures);
$("#channelFilter").addEventListener("change", renderCreatures);

// ---------------- 2. giọng
async function loadVoices() {
  const v = await (await api("/api/voices")).json();
  state.voices = v.voices;
  state.engines = v.engines;
  $("#engines").innerHTML = v.engines.map((e) => `<button data-v="${e.id}" title="${esc(e.name)}">${esc(e.name.split(" (")[0])}</button>`).join("");
  setEngine(localStorage.engine && v.voices[localStorage.engine] ? localStorage.engine : "vieneu");
}

function setEngine(id) {
  state.engine = id;
  localStorage.engine = id;
  document.querySelectorAll("#engines button").forEach((b) => b.classList.toggle("on", b.dataset.v === id));
  const vs = state.voices[id] || [];
  $("#voice").innerHTML = vs.map((v) => `<option value="${esc(v.id)}">${esc(v.name)}</option>`).join("");
  const saved = localStorage["voice_" + id];
  if (saved && vs.some((v) => v.id === saved)) $("#voice").value = saved;
  $("#cloneBox").hidden = id !== "vieneu";
  const eng = state.engines.find((e) => e.id === id);
  $("#langNote").textContent = eng && eng.lang === "en"
    ? "Giọng tiếng Anh: kịch bản tiếng Việt sẽ được DeepSeek dịch sang tiếng Anh trước khi đọc."
    : id === "silent" ? "Chạy thử: video không có tiếng, mỗi cảnh dài theo số chữ." : "";
}

$("#engines").addEventListener("click", (e) => e.target.dataset.v && setEngine(e.target.dataset.v));
$("#voice").addEventListener("change", () => (localStorage["voice_" + state.engine] = $("#voice").value));
$("#speed").addEventListener("input", () => ($("#speedVal").textContent = (+$("#speed").value).toFixed(2) + "×"));

$("#previewVoice").addEventListener("click", async () => {
  const b = $("#previewVoice");
  b.disabled = true; b.textContent = "Đang tạo...";
  try {
    const first = state.script && state.script.scenes[0] && state.script.lang === langOf() ? state.script.scenes[0].voiceover : "";
    const r = await api("/api/tts/preview", { method: "POST", body: JSON.stringify({ engine: state.engine, voice: $("#voice").value, speed: +$("#speed").value, text: first }) });
    const a = $("#voiceAudio");
    a.src = URL.createObjectURL(await r.blob());
    a.hidden = false; a.play();
  } catch (err) { alertMsg(err.message); }
  b.disabled = false; b.textContent = "▶ Nghe thử";
});

$("#cloneBtn").addEventListener("click", async () => {
  const f = $("#cloneFile").files[0], name = $("#cloneName").value.trim();
  if (!f || !name) return alertMsg("Cần đặt tên và chọn file ghi âm");
  const fd = new FormData();
  fd.append("name", name); fd.append("file", f);
  $("#cloneBtn").disabled = true;
  try {
    await api("/api/voices/clone", { method: "POST", body: fd });
    await loadVoices();
    setEngine("vieneu"); $("#voice").value = name;
    alertMsg("Đã thêm giọng " + name);
  } catch (err) { alertMsg(err.message); }
  $("#cloneBtn").disabled = false;
});

const langOf = () => (state.engines.find((e) => e.id === state.engine) || {}).lang || "vi";

// ---------------- 3. kịch bản
function setScriptSrc(v) {
  if (state.sel && v === "full" && !state.sel.has_full) return alertMsg("Loài này chưa có kịch bản sẵn, dùng AI viết mới");
  if (state.sel && v === "reel" && !state.sel.has_reel) return alertMsg("Loài này chưa có bản reel");
  state.scriptSrc = v;
  document.querySelectorAll("#scriptSrc button").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
  $("#aiBox").hidden = v !== "ai";
  loadScriptPreview();
}
$("#scriptSrc").addEventListener("click", (e) => e.target.dataset.v && setScriptSrc(e.target.dataset.v));

async function loadScriptPreview() {
  state.script = null; state.edited = false;
  const box = $("#scriptPreview");
  if (!state.sel) { box.innerHTML = '<p class="hint">Chọn một loài để xem kịch bản.</p>'; return; }
  if (state.scriptSrc === "ai") { box.innerHTML = '<p class="hint">Bấm "Cho AI viết thử" để xem và sửa trước, hoặc cứ bấm Tạo video.</p>'; return; }
  try {
    const r = await api(`/api/script?channel=${encodeURIComponent(state.sel.channel)}&slug=${encodeURIComponent(state.sel.slug)}&kind=${state.scriptSrc}`);
    showScript(await r.json());
  } catch (err) { box.innerHTML = `<p class="hint">${esc(err.message)}</p>`; }
}

function showScript(sc) {
  state.script = sc; state.edited = false;
  const total = sc.scenes.reduce((n, s) => n + s.voiceover.split(/\s+/).length, 0);
  $("#scriptPreview").innerHTML = `<p class="hint"><b>${esc(sc.title)}</b> · ${sc.scenes.length} cảnh · ~${Math.round(total / 2.7)}s lời đọc · bấm vào lời thoại để sửa</p>` +
    sc.scenes.map((s, i) => `<div class="scene" data-i="${i}">
      <header><span>${i + 1}. ${esc(s.section)} ${esc(s.label || "")}</span><span>${esc(s.on_screen_text || "")}</span></header>
      <textarea rows="${Math.max(2, Math.ceil(s.voiceover.length / 70))}">${esc(s.voiceover)}</textarea></div>`).join("");
}

$("#scriptPreview").addEventListener("input", (e) => {
  const el = e.target.closest(".scene");
  if (!el || !state.script) return;
  state.script.scenes[+el.dataset.i].voiceover = e.target.value;
  el.classList.add("edited");
  state.edited = true;
});

$("#aiBtn").addEventListener("click", async () => {
  if (!state.sel) return alertMsg("Chọn loài trước");
  const b = $("#aiBtn");
  b.disabled = true; b.textContent = "DeepSeek đang viết...";
  try {
    const r = await api("/api/script/ai", { method: "POST", body: JSON.stringify({
      channel: state.sel.channel, slug: state.sel.slug, kind: $("#aiKind").value, lang: langOf(), note: $("#aiNote").value }) });
    showScript(await r.json());
    state.edited = true; // dùng đúng bản AI vừa viết
  } catch (err) { alertMsg(err.message); }
  b.disabled = false; b.textContent = "✨ Cho AI viết lại";
});

// ---------------- 4. hình & nhạc
async function loadOptions() {
  const o = await (await api("/api/options")).json();
  state.options = o;
  $("#style").innerHTML = o.styles.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("");
  $("#provider").innerHTML = o.providers.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
  $("#music").innerHTML = '<option value="">Không nhạc</option>' + o.music.map((m) => `<option>${esc(m)}</option>`).join("");
  for (const id of ["style", "provider", "music"]) if (localStorage[id] !== undefined) $("#" + id).value = localStorage[id];
  if (!$("#style").value) $("#style").selectedIndex = 0;
  if (!$("#provider").value) $("#provider").selectedIndex = 0;
  styleNote();
}
function styleNote() {
  const s = state.options.styles.find((x) => x.id === $("#style").value);
  $("#styleNote").textContent = s ? s.note : "";
}
$("#style").addEventListener("change", () => { localStorage.style = $("#style").value; styleNote(); });
$("#provider").addEventListener("change", () => (localStorage.provider = $("#provider").value));
$("#music").addEventListener("change", () => (localStorage.music = $("#music").value));

// ---------------- tạo video
$("#go").addEventListener("click", async () => {
  if (!state.sel) return alertMsg("Chọn loài trước đã");
  const body = {
    channel: state.sel.channel, slug: state.sel.slug, script_source: state.scriptSrc,
    ai_kind: $("#aiKind").value, ai_note: $("#aiNote").value,
    script_override: state.edited && state.script ? state.script : null,
    tts_engine: state.engine, voice: $("#voice").value, speed: +$("#speed").value,
    image_provider: $("#provider").value, style: $("#style").value,
    consistent: $("#consistent").checked, effects: $("#effects").checked, titles: $("#titles").checked,
    music: $("#music").value, music_volume: +$("#musicVol").value,
  };
  $("#go").disabled = true;
  try {
    const r = await api("/api/jobs", { method: "POST", body: JSON.stringify(body) });
    const { id } = await r.json();
    watchJob(id);
    alertMsg("Đã đưa vào hàng đợi. Theo dõi tiến độ ở cột bên phải.");
  } catch (err) { alertMsg(err.message); }
  $("#go").disabled = false;
});

function alertMsg(m) { $("#goMsg").textContent = m; setTimeout(() => { if ($("#goMsg").textContent === m) $("#goMsg").textContent = ""; }, 8000); }

// ---------------- theo dõi
const STATUS = { queued: "Đang chờ", running: "Đang làm", done: "Xong", error: "Lỗi", cancelled: "Đã dừng" };
const ICON = { pending: "○", running: "✱", done: "✓", error: "✗" };

function watchJob(id) {
  if (state.es) state.es.close();
  state.es = new EventSource(`/api/jobs/${id}/events`);
  state.es.onmessage = (e) => renderJob(JSON.parse(e.data));
  state.es.onerror = () => { state.es.close(); setTimeout(async () => {
    try { const j = await (await api(`/api/jobs/${id}`)).json(); renderJob(j); if (["queued", "running"].includes(j.status)) watchJob(id); } catch {}
  }, 1500); };
}

let tick = null;
function renderJob(j) {
  state.job = j;
  const p = j.params;
  $("#jobTitle").textContent = (j.result && j.result.title) || `${p.channel} / ${p.slug}`;
  $("#jobStatus").textContent = STATUS[j.status] || j.status;
  $("#jobStatus").className = "badge " + j.status;
  const meta = () => {
    const el = Math.round(Date.now() / 1000 - j.created);
    $("#jobMeta").textContent = `Giọng ${p.voice} · ${p.script_source === "ai" ? "AI viết" : "kịch bản có sẵn"} · ${p.style} · ${p.image_provider}` +
      (j.cost ? ` · chi phí ảnh ~$${j.cost}` : "") + (["running", "queued"].includes(j.status) ? ` · ${Math.floor(el / 60)}p${el % 60}s` : "");
  };
  meta();
  clearInterval(tick);
  if (["running", "queued"].includes(j.status)) tick = setInterval(meta, 1000);
  $("#steps").innerHTML = j.steps.map((s) => `<li class="step ${s.status}"><span class="ico">${ICON[s.status] || "○"}</span>
    <div><b>${esc(s.name)}</b> <span class="detail">${esc(s.detail || "")}</span>
    ${s.status === "running" || (s.progress > 0 && s.progress < 1) ? `<div class="bar"><i style="width:${Math.round(s.progress * 100)}%"></i></div>` : ""}</div></li>`).join("");
  $("#sceneStrip").innerHTML = (j.scenes || []).map((s, i) => s.image
    ? `<div class="thumb" style="background-image:url('${s.image}')" title="${esc(s.text)}"><span>${i + 1}${s.duration ? " · " + s.duration + "s" : ""}</span></div>`
    : `<div class="thumb wait" title="${esc(s.text)}">${i + 1}${s.duration ? "<br>" + s.duration + "s" : ""}</div>`).join("");
  const log = $("#log");
  const atBottom = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
  log.textContent = (j.logs || []).join("\n") + (j.error ? "\n\nLỖI: " + j.error : "");
  if (atBottom) log.scrollTop = log.scrollHeight;
  $("#cancel").hidden = !["running", "queued"].includes(j.status);
  const r = j.result || {};
  $("#result").hidden = !r.video;
  if (r.video && !$("#player").src.endsWith(r.video)) $("#player").src = r.video;
  $("#links").innerHTML = r.video ? [
    [r.video, "⬇ Tải video .mp4"], [r.srt, "Phụ đề .srt"], [r.description, "Mô tả YouTube"], [`/output/${j.id}/kich-ban.json`, "Kịch bản đã dùng"],
  ].filter((x) => x[0]).map(([u, t]) => `<a href="${u}" download target="_blank">${t}</a>`).join("") + (r.folder ? `<p class="hint">Thư mục: <code>${esc(r.folder)}</code></p>` : "") : "";
  if (["done", "error", "cancelled"].includes(j.status)) loadHistory();
}

$("#cancel").addEventListener("click", () => state.job && api(`/api/jobs/${state.job.id}/cancel`, { method: "POST" }));

async function loadHistory() {
  const list = await (await api("/api/jobs")).json();
  $("#history").innerHTML = list.map((j) => `<div class="hist" data-id="${j.id}">
    <div class="thumb" style="${j.thumb ? `background-image:url('${j.thumb}')` : ""}"></div>
    <div class="t">${esc(j.title)}<br><small>${STATUS[j.status] || j.status} · ${new Date(j.created * 1000).toLocaleString("vi-VN")}</small></div></div>`).join("")
    || '<p class="hint">Chưa có video nào.</p>';
  return list;
}
$("#history").addEventListener("click", (e) => { const h = e.target.closest(".hist"); if (h) { watchJob(h.dataset.id); window.scrollTo({ top: 0, behavior: "smooth" }); } });

// ---------------- khởi động
(async () => {
  setScriptSrc("full");
  await Promise.all([loadStatus(), loadCreatures(), loadVoices(), loadOptions()]);
  const list = await loadHistory();
  const active = list.find((j) => ["running", "queued"].includes(j.status));
  if (active) watchJob(active.id);
  setInterval(loadStatus, 15000);
})();
