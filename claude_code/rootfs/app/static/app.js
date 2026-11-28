"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const md = (s) => (window.marked && window.DOMPurify) ? DOMPurify.sanitize(marked.parse(s || "", { breaks: false, gfm: true })) : esc(s).replace(/\n/g, "<br>");
const short = (p) => String(p || "").replace(/^\/config\//, "").replace(/^\/homeassistant\//, "");

const ICON = {
  file: '<svg viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/><path d="M14 3v5h5"/></svg>',
  edit: '<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg>',
  term: '<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M13 15h4"/></svg>',
  search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/></svg>',
  globe: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/></svg>',
  tool: '<svg viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 00-5.4 5.4L4 17v3h3l5.3-5.3a4 4 0 005.4-5.4l-2.5 2.5-2.5-2.5z"/></svg>',
  ask: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 015 .5c0 1.7-2.5 2-2.5 3.5M12 17h.01"/></svg>',
  plan: '<svg viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/></svg>',
  ok: '<svg class="st" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7"/></svg>',
  err: '<svg class="st" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  chev: '<svg class="chev" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg>',
  spark: '<span class="logo"><svg viewBox="0 0 24 24"><path d="M12 2.5l1.9 6.2 6.1-2.3-3.9 5.1 4.9 4-6.4.2-.9 6.3-2.6-5.8-5.7 2.9 2.3-6-5.8-2.8 6.3-1.2-.9-6.3z"/></svg></span>',
};

// ------------------------------------------------------------------ Werkzeug-Beschriftung
function toolInfo(name, input = {}) {
  const f = short(input.file_path || input.notebook_path || input.path);
  switch (name) {
    case "Read": return { icon: ICON.file, label: `Liest <b>${esc(f)}</b>` };
    case "Write": return { icon: ICON.edit, label: `Schreibt <b>${esc(f)}</b>` };
    case "Edit": case "MultiEdit": case "NotebookEdit": return { icon: ICON.edit, label: `Bearbeitet <b>${esc(f)}</b>` };
    case "Bash": return { icon: ICON.term, label: esc(input.description || "Führt einen Befehl aus") };
    case "Glob": case "Grep": case "LS": return { icon: ICON.search, label: `Durchsucht Dateien${input.pattern ? ` nach <b>${esc(input.pattern)}</b>` : ""}` };
    case "WebFetch": return { icon: ICON.globe, label: `Öffnet <b>${esc(input.url)}</b>` };
    case "WebSearch": return { icon: ICON.globe, label: `Sucht im Web: <b>${esc(input.query)}</b>` };
    case "Task": case "Agent": return { icon: ICON.tool, label: esc(input.description || "Arbeitet an einer Teilaufgabe") };
    default: return { icon: ICON.tool, label: esc(name) };
  }
}

function diffHtml(input) {
  const blk = (txt, cls) => String(txt ?? "").split("\n").map((l) => `<div class="${cls}">${esc(l) || " "}</div>`).join("");
  if (input.edits) return input.edits.map((e) => blk(e.old_string, "d") + blk(e.new_string, "a")).join('<div> </div>');
  if (input.old_string != null) return blk(input.old_string, "d") + blk(input.new_string, "a");
  if (input.content != null) return blk(input.content, "a");
  return "";
}

// ------------------------------------------------------------------ Zustand
const S = { session: null, busy: false, ws: null, stream: null, streamText: "", tools: new Map(), thinkingEl: null, sessions: [] };
const msgs = $("#messages"), scroller = $("#scroll");

function atBottom() { return scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120; }
function scrollDown(force) { if (force || atBottom()) requestAnimationFrame(() => { scroller.scrollTop = scroller.scrollHeight; }); }
function add(node, force) { const stick = force || atBottom(); hideThinking(); msgs.append(node); $("#empty").classList.add("hidden"); if (S.busy) showThinking(); if (stick) scrollDown(true); return node; }

function clearChat() {
  msgs.innerHTML = ""; S.stream = null; S.streamText = ""; S.tools.clear(); S.thinkingEl = null;
  $("#empty").classList.remove("hidden");
}

function hasOpenPerm() {
  for (const c of permCards.values()) if (!c.classList.contains("answered")) return true;
  return false;
}

function showThinking() {
  if (S.thinkingEl || S.stream || hasOpenPerm()) return;
  S.thinkingEl = el("div", "thinking", `${ICON.spark}<span>Denkt nach …</span>`);
  msgs.append(S.thinkingEl); scrollDown();
}
function hideThinking() { if (S.thinkingEl) { S.thinkingEl.remove(); S.thinkingEl = null; } }

// ------------------------------------------------------------------ Rendering
function renderUser(text, images = []) {
  const box = el("div", "msg-user" + (images.length ? " with-images" : ""));
  if (images.length) {
    const grid = el("div", "msg-images" + (images.length === 1 ? " one" : ""));
    for (const src of images) {
      const img = el("img");
      img.src = src; img.alt = "Angehängtes Bild"; img.loading = "lazy";
      img.onclick = () => openLightbox(src);
      grid.append(img);
    }
    box.append(grid);
  }
  if (text) box.append(el("div", "mt", esc(text)));
  add(box, true);
}

function openLightbox(src) {
  const lb = $("#lightbox");
  lb.querySelector("img").src = src;
  lb.classList.remove("hidden");
}
$("#lightbox").onclick = () => $("#lightbox").classList.add("hidden");
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("#lightbox").classList.add("hidden"); });

let renderPending = false;
function onDelta(text) {
  if (!S.stream) { hideThinking(); S.stream = el("div", "msg-ai cursor"); S.streamText = ""; add(S.stream); }
  S.streamText += text;
  if (!renderPending) {
    renderPending = true;
    requestAnimationFrame(() => { renderPending = false; if (S.stream) { const b = atBottom(); S.stream.innerHTML = md(S.streamText); if (b) scrollDown(true); } });
  }
}

function renderAssistant(message) {
  for (const b of message.content || []) {
    if (b.type === "text" && b.text) {
      if (S.stream) { S.stream.classList.remove("cursor"); S.stream.innerHTML = md(b.text); S.stream = null; }
      else add(el("div", "msg-ai", md(b.text)));
    } else if (b.type === "tool_use") {
      if (S.stream) { S.stream.classList.remove("cursor"); S.stream = null; }
      renderTool(b);
    }
  }
}

function renderTool(b) {
  if (b.name === "TodoWrite") return renderTodo(b.input);
  if (b.name === "AskUserQuestion" || b.name === "ExitPlanMode") return; // erscheinen als Abfrage
  const info = toolInfo(b.name, b.input);
  const d = el("details", "tool run");
  d.innerHTML = `<summary><span class="ti">${info.icon}</span><span class="tl">${info.label}</span><span class="st"></span>${ICON.chev}</summary><div class="tbody"></div>`;
  const body = d.querySelector(".tbody");
  if (b.name === "Bash") body.append(el("pre", null, esc(b.input.command)));
  else if (["Edit", "MultiEdit", "Write"].includes(b.name)) body.append(el("div", "diff", diffHtml(b.input)));
  else body.append(el("pre", null, esc(JSON.stringify(b.input, null, 2))));
  S.tools.set(b.id, d);
  add(d);
}

function renderTodo(input) {
  const box = el("div", "todo", `<div class="th">Plan</div>`);
  for (const t of input.todos || []) {
    const mark = t.status === "completed" ? "☑" : t.status === "in_progress" ? "▸" : "☐";
    const cls = t.status === "completed" ? "done" : t.status === "in_progress" ? "active" : "";
    box.append(el("div", "it", `<span>${mark}</span><span class="${cls}">${esc(t.status === "in_progress" && t.activeForm ? t.activeForm : t.content)}</span>`));
  }
  add(box);
}

function resultText(c) {
  if (typeof c === "string") return c;
  if (Array.isArray(c)) return c.map((x) => x.type === "text" ? x.text : x.type === "image" ? "[Bild]" : "").join("\n");
  return "";
}

function renderToolResults(message) {
  if (!Array.isArray(message.content)) return;
  for (const r of message.content) {
    if (r.type !== "tool_result") continue;
    const d = S.tools.get(r.tool_use_id);
    if (!d) continue;
    d.classList.remove("run");
    d.classList.add(r.is_error ? "err" : "ok");
    d.querySelector(".st").outerHTML = r.is_error ? ICON.err : ICON.ok;
    const txt = resultText(r.content).trim();
    if (txt) {
      const body = d.querySelector(".tbody");
      body.append(el("div", "lbl", r.is_error ? "Fehler" : "Ergebnis"));
      body.append(el("pre", null, esc(txt.length > 6000 ? txt.slice(0, 6000) + "\n…" : txt)));
    }
  }
}

function finishRunningTools() { for (const d of S.tools.values()) if (d.classList.contains("run")) { d.classList.remove("run"); d.querySelector(".st").outerHTML = ""; } }

// ------------------------------------------------------------------ Erlaubnis-Abfragen
const permCards = new Map();
function renderPerm(p) {
  if (permCards.has(p.id)) return;
  const card = el("div", "perm");
  const input = p.input || {};
  const f = short(input.file_path);
  let icon = ICON.tool, title = `Claude möchte <b>${esc(p.tool)}</b> verwenden`, body = "";
  if (p.tool === "Bash") { icon = ICON.term; title = "Claude möchte einen Befehl ausführen"; body = `${input.description ? `<div class="pd">${esc(input.description)}</div>` : ""}<pre>${esc(input.command)}</pre>`; }
  else if (["Edit", "MultiEdit", "Write"].includes(p.tool)) { icon = ICON.edit; title = `Claude möchte <b>${esc(f)}</b> ${p.tool === "Write" ? "schreiben" : "ändern"}`; body = `<div class="diff">${diffHtml(input)}</div>`; }
  else if (p.tool === "WebFetch") { icon = ICON.globe; title = "Claude möchte eine Webseite öffnen"; body = `<pre>${esc(input.url)}</pre>`; }
  else if (p.tool === "ExitPlanMode") { icon = ICON.plan; title = "Claude hat einen Plan erstellt"; body = `<div class="plan">${md(input.plan)}</div>`; }
  else if (p.tool === "AskUserQuestion") return renderQuestion(p);
  else body = `<pre>${esc(JSON.stringify(input, null, 2))}</pre>`;

  card.innerHTML = `<div class="ph"><span class="ti">${icon}</span><span>${title}</span></div>${body}<div class="pa"></div>`;
  const pa = card.querySelector(".pa");
  const allowLabel = p.tool === "ExitPlanMode" ? "Plan umsetzen" : "Erlauben";
  const b1 = el("button", "btn primary", allowLabel); b1.onclick = () => answer(p.id, true, false);
  pa.append(b1);
  if (p.can_always && p.tool !== "ExitPlanMode") { const b2 = el("button", "btn", "Immer erlauben"); b2.onclick = () => answer(p.id, true, true); pa.append(b2); }
  const b3 = el("button", "btn", "Ablehnen"); b3.onclick = () => answer(p.id, false); pa.append(b3);
  permCards.set(p.id, card);
  add(card, true);
}

function renderQuestion(p) {
  const card = el("div", "perm");
  card.innerHTML = `<div class="ph"><span class="ti">${ICON.ask}</span><span>Claude hat eine Frage</span></div>`;
  const answers = {};
  const qs = (p.input && p.input.questions) || [];
  const submit = el("button", "btn primary", "Antworten");
  const check = () => { submit.disabled = qs.some((q) => !answers[q.question] || !answers[q.question].length); };
  for (const q of qs) {
    const box = el("div", "q", `<div class="qt">${esc(q.question)}</div>`);
    const opts = el("div", "opts");
    answers[q.question] = [];
    for (const o of q.options || []) {
      const b = el("button", "opt", `${esc(o.label)}${o.description ? `<small>${esc(o.description)}</small>` : ""}`);
      b.onclick = () => {
        let sel = answers[q.question];
        if (q.multiSelect) { sel = sel.includes(o.label) ? sel.filter((x) => x !== o.label) : [...sel, o.label]; }
        else { sel = [o.label]; opts.querySelectorAll(".opt").forEach((x) => x.classList.remove("sel")); }
        answers[q.question] = sel;
        b.classList.toggle("sel", sel.includes(o.label));
        check();
      };
      opts.append(b);
    }
    box.append(opts); card.append(box);
  }
  const pa = el("div", "pa");
  submit.onclick = () => {
    const out = {}; for (const k in answers) out[k] = answers[k].join(", ");
    send({ t: "perm", id: p.id, allow: true, answers: out });
  };
  const cancel = el("button", "btn", "Überspringen"); cancel.onclick = () => answer(p.id, false);
  pa.append(submit, cancel); card.append(pa); check();
  permCards.set(p.id, card);
  add(card, true);
}

function answer(id, allow, always) { send({ t: "perm", id, allow, always }); }
function permDone(id, allow) {
  const c = permCards.get(id); if (!c || c.classList.contains("answered")) return;
  c.classList.add("answered");
  c.append(el("div", "verdict muted", allow ? "✓ Erlaubt" : "✕ Abgelehnt"));
  if (S.busy) showThinking();
}

// ------------------------------------------------------------------ WebSocket
// Nachrichten und Antworten auf Rückfragen warten, bis die Verbindung steht: Am Handy reißt sie ab, während Kamera
// oder Galerie offen sind – ohne Warteschlange ginge eine direkt danach gesendete Nachricht verloren.
S.outbox = [];
function send(o) {
  if (S.ws && S.ws.readyState === 1) S.ws.send(JSON.stringify(o));
  else if (o.t === "send" || o.t === "perm") { S.outbox.push(o); if (!S.ws) connect(); }
}

function connect() {
  clearTimeout(S.retry);
  const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${location.pathname.replace(/[^/]*$/, "")}ws`;
  const ws = new WebSocket(url);
  S.ws = ws;
  ws.onopen = () => { for (const o of S.outbox.splice(0)) ws.send(JSON.stringify(o)); };
  ws.onmessage = (ev) => { if (S.ws === ws) handle(JSON.parse(ev.data)); };
  ws.onclose = () => { if (S.ws !== ws) return; S.ws = null; S.retry = setTimeout(connect, 2000); };
}

// Zurück auf der Seite (nach Galerie, Kamera, App-Wechsel): War sie länger weg, ist die alte Verbindung oft schon tot,
// ohne dass der Browser es merkt – dann gleich neu verbinden.
let hiddenAt = 0;
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { hiddenAt = Date.now(); return; }
  if ($("#app").classList.contains("hidden")) return;
  if (!S.ws) connect();
  else if (S.ws.readyState > 1 || Date.now() - hiddenAt > 8000) {
    const old = S.ws; S.ws = null;
    try { old.close(); } catch { /* schon zu */ }
    connect();
  }
});

function handle(m) {
  switch (m.t) {
    case "delta": onDelta(m.text); break;
    case "thinking": showThinking(); break;
    case "assistant": renderAssistant(m.message); break;
    case "user": renderToolResults(m.message); break;
    case "perm": renderPerm(m); break;
    case "perm_done": permDone(m.id, m.allow); break;
    case "busy": setBusy(m.busy); break;
    case "auto": setAuto(m.on); break;
    case "session":
      if (m.id !== S.session) { S.session = m.id; }
      loadSessions();
      setTimeout(loadSessions, 2500); // Verlaufsdatei wird kurz danach geschrieben
      break;
    case "result":
      if (S.stream) { S.stream.classList.remove("cursor"); S.stream = null; }
      finishRunningTools();
      if (!m.ok && m.text) add(el("div", "notice", esc(m.text)));
      loadSessions();
      break;
  }
}

function setBusy(b) {
  S.busy = b;
  $("#btn-send").classList.toggle("hidden", b);
  $("#btn-stop").classList.toggle("hidden", !b);
  if (b) showThinking(); else { hideThinking(); if (S.stream) { S.stream.classList.remove("cursor"); S.stream = null; } }
}

// ------------------------------------------------------------------ Sitzungen
async function loadSessions() {
  try { S.sessions = await (await fetch("api/sessions")).json(); } catch { return; }
  const nav = $("#sessions"); nav.innerHTML = "";
  for (const s of S.sessions) {
    const b = el("button", "sess" + (s.id === S.session ? " active" : ""), esc(s.title));
    b.title = s.title;
    b.onclick = () => openSession(s.id);
    nav.append(b);
  }
  const cur = S.sessions.find((s) => s.id === S.session);
  $("#chat-title").textContent = cur ? cur.title : "";
}

async function openSession(id, notify = true) {
  closeSide();
  if (notify) send({ t: "open", session: id });
  S.session = id; clearChat(); permCards.clear();
  const hist = await (await fetch(`api/sessions/${id}`)).json();
  for (const h of hist) {
    if (h.t === "user_text") renderUser(h.text, h.images || []);
    else if (h.t === "assistant") renderAssistant(h.message);
    else if (h.t === "user") renderToolResults(h.message);
  }
  finishRunningTools();
  loadSessions(); scrollDown(true);
}

function newChat() { closeSide(); send({ t: "new" }); S.session = null; clearChat(); permCards.clear(); loadSessions(); $("#input").focus(); }

// ------------------------------------------------------------------ Eingabe
const input = $("#input");
function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 220) + "px"; updateSend(); }
input.addEventListener("input", autosize);
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && matchMedia("(min-width: 821px)").matches) { e.preventDefault(); $("#composer").requestSubmit(); }
});
$("#composer").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  const ready = S.att.filter((a) => a.status === "ok");
  if ((!text && !ready.length) || S.busy || S.att.some((a) => a.status === "up")) return;
  renderUser(text, ready.map((a) => a.url));
  send({ t: "send", text, images: ready.map((a) => a.id), session: S.session });
  setBusy(true);
  input.value = ""; clearAttachments(); autosize();
});

// ------------------------------------------------------------------ Bilder anhängen
const MAX_ATT = 10, MAX_BYTES = 15 * 1024 * 1024;
S.att = [];

function updateSend() {
  const ready = S.att.some((a) => a.status === "ok");
  const uploading = S.att.some((a) => a.status === "up");
  $("#btn-send").disabled = uploading || (!input.value.trim() && !ready);
  saveDraft();
}

// Entwurf (Text + fertig hochgeladene Bilder) merken: Am Handy beendet der Browser die Seite oft im Hintergrund, während
// Kamera oder Galerie offen sind – danach lädt sie neu und der Anhang wäre weg.
const DRAFT_KEY = "cc-draft";
function saveDraft() {
  try {
    const att = S.att.filter((a) => a.status === "ok").map((a) => ({ id: a.id, url: a.url, name: a.name }));
    if (!input.value && !att.length) sessionStorage.removeItem(DRAFT_KEY);
    else sessionStorage.setItem(DRAFT_KEY, JSON.stringify({ text: input.value, att }));
  } catch { /* ohne Speicher */ }
}
function restoreDraft() {
  let d;
  try { d = JSON.parse(sessionStorage.getItem(DRAFT_KEY) || "null"); } catch { d = null; }
  if (!d || S.att.length || input.value) return;
  input.value = d.text || "";
  S.att = (d.att || []).filter((a) => a && a.id && a.url).slice(0, MAX_ATT)
    .map((a) => ({ status: "ok", id: a.id, url: a.url, name: a.name || "Bild", preview: a.url }));
  renderAttachments(); autosize();
}

function renderAttachments() {
  const box = $("#attachments");
  box.innerHTML = "";
  box.classList.toggle("hidden", !S.att.length);
  for (const a of S.att) {
    const item = el("div", `att ${a.status}`);
    item.title = a.error || a.name;
    const img = el("img"); img.src = a.preview; img.alt = a.name;
    img.onclick = () => openLightbox(a.preview);
    const x = el("button", "att-x", "×");
    x.type = "button"; x.setAttribute("aria-label", "Entfernen");
    x.onclick = () => { revoke(a); S.att = S.att.filter((b) => b !== a); renderAttachments(); };
    item.append(img, x);
    if (a.status === "up") item.append(el("span", "att-spin"));
    if (a.status === "err") item.append(el("span", "att-err", "!"));
    box.append(item);
  }
  const err = S.att.find((a) => a.status === "err");
  if (err) box.append(el("div", "att-msg", esc(err.error)));
  updateSend();
}

function revoke(a) { if (a.preview && a.preview.startsWith("blob:")) URL.revokeObjectURL(a.preview); }

function clearAttachments() {
  for (const a of S.att) revoke(a);
  S.att = [];
  renderAttachments();
}

// Formate, die der Server (Pillow) direkt liest. Alles andere – vor allem HEIC/HEIF von Handys – wandelt der Browser
// in JPEG um, soweit er es selbst anzeigen kann (Safari kann HEIC, Chrome/Firefox meist nicht).
const SERVER_TYPES = /^image\/(jpeg|png|webp|gif)$/;
const isHeic = (f) => /^image\/hei[cf]/.test(f.type) || /\.hei[cf]$/i.test(f.name || "");

async function toJpeg(file, maxEdge) {
  let src;
  try {
    src = await createImageBitmap(file);
  } catch {
    // Ältere Browser: über ein <img> dekodieren
    src = await new Promise((resolve, reject) => {
      const img = new Image(), url = URL.createObjectURL(file);
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("nicht lesbar")); };
      img.src = url;
    });
  }
  const w = src.width || src.naturalWidth, h = src.height || src.naturalHeight;
  const scale = Math.min(1, maxEdge / Math.max(w, h));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale);
  canvas.getContext("2d").drawImage(src, 0, 0, canvas.width, canvas.height);
  if (src.close) src.close();
  const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.9));
  if (!blob) throw new Error("Umwandeln fehlgeschlagen");
  return new File([blob], (file.name || "bild").replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
}

/** Für den Server vorbereiten: unbekannte Formate (HEIC) in JPEG umwandeln, sehr große Bilder verkleinern
 *  (Ingress nimmt höchstens 16 MB pro Anfrage an). */
async function prepare(file) {
  if (SERVER_TYPES.test(file.type) && file.size <= MAX_BYTES) return file;
  try {
    return await toJpeg(file, 4096);
  } catch (e) {
    if (isHeic(file)) {
      throw new Error("HEIC-Foto kann dieser Browser nicht umwandeln. In der Kamera-App „Kompatibel“/JPEG einstellen " +
        "oder das Foto als JPG teilen (Screenshots gehen immer)");
    }
    if (file.size > MAX_BYTES) throw new Error("Bild größer als 15 MB");
    return file;                            // der Server prüft selbst und meldet, was nicht geht
  }
}

async function uploadAttachment(a, file) {
  try {
    const body = await prepare(file);
    const res = await fetch("api/upload", {
      method: "POST", body,
      headers: { "Content-Type": body.type || "application/octet-stream", "X-Filename": encodeURIComponent(body.name || file.name || "bild") },
    });
    if (!res.ok) throw new Error((await res.text()) || `Fehler ${res.status}`);
    const r = await res.json();
    Object.assign(a, { status: "ok", id: r.id, url: r.url });
  } catch (e) {
    const msg = e instanceof TypeError ? "Verbindung unterbrochen – nochmal anhängen" : (e.message || "Hochladen fehlgeschlagen");
    Object.assign(a, { status: "err", error: `${a.name}: ${msg}` });
  }
  renderAttachments();
}

function addFiles(files, fromPicker = false) {
  // Aus der Auswahl (accept="image/*") alles nehmen: Handys liefern manche Fotos ohne Dateityp oder Endung
  const list = [...files];
  const images = fromPicker ? list
    : list.filter((f) => f.type.startsWith("image/") || /\.(jpe?g|png|webp|gif|hei[cf])$/i.test(f.name));
  if (!images.length) { if (list.length) alert("Das ist kein Bild."); return; }
  for (const file of images) {
    if (S.att.length >= MAX_ATT) { alert(`Höchstens ${MAX_ATT} Bilder pro Nachricht.`); break; }
    const a = { status: "up", name: file.name || "Bild", preview: URL.createObjectURL(file) };
    S.att.push(a);
    uploadAttachment(a, file);
  }
  renderAttachments();
}

// Android-App von Home Assistant vor 2026.11: Mit "multiple" liefert der Auswahldialog die Fotos als ClipData, die App
// gab sie nicht an die Seite weiter – es kam gar keine Datei an (home-assistant/android#7548). Dort nur ein Bild pro Auswahl.
const HA_APP = navigator.userAgent.match(/Home ?Assistant\/(\d+)\.(\d+)/);
const OLD_HA_ANDROID = !!HA_APP && /Android/.test(navigator.userAgent) && (+HA_APP[1] * 100 + +HA_APP[2]) < 202611;
if (OLD_HA_ANDROID) $("#file").removeAttribute("multiple");

/** Ablauf der Bildauswahl ins Protokoll des Add-ons schreiben (am Handy sonst nicht nachvollziehbar). */
function clientLog(event, extra = {}) {
  try {
    fetch("api/clientlog", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event, ua: navigator.userAgent, ...extra }), keepalive: true }).catch(() => {});
  } catch { /* egal */ }
}

$("#btn-attach").onclick = () => { clientLog("Bildauswahl geöffnet", { multiple: $("#file").multiple }); $("#file").click(); };
$("#file").addEventListener("change", (e) => {
  const files = [...e.target.files];
  clientLog("Bildauswahl fertig", { files: files.map((f) => `${f.name || "?"} (${f.type || "ohne Typ"}, ${f.size} B)`) });
  addFiles(files, true); e.target.value = "";
});
// Abbrechen und "App hat nichts übergeben" sehen im Browser gleich aus – nur protokollieren
$("#file").addEventListener("cancel", () => clientLog("Bildauswahl ohne Datei beendet", { multiple: $("#file").multiple }));
document.addEventListener("paste", (e) => {
  const files = [...(e.clipboardData?.files || [])];
  if (files.some((f) => f.type.startsWith("image/")) && !$("#app").classList.contains("hidden")) {
    e.preventDefault();
    addFiles(files);
  }
});
let dragDepth = 0;
const mainEl = document.querySelector(".main");
const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
mainEl.addEventListener("dragenter", (e) => { if (!hasFiles(e)) return; e.preventDefault(); dragDepth++; $("#drop").classList.remove("hidden"); });
mainEl.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
mainEl.addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; $("#drop").classList.add("hidden"); } });
mainEl.addEventListener("drop", (e) => {
  if (!hasFiles(e)) return;
  e.preventDefault(); dragDepth = 0; $("#drop").classList.add("hidden");
  addFiles(e.dataTransfer.files);
});
$("#btn-stop").onclick = () => send({ t: "stop" });

// Automatik-Schalter: Claude arbeitet ohne Rückfragen
S.auto = false;
function setAuto(on) {
  const changed = S.auto !== on && S.autoKnown;
  S.auto = on; S.autoKnown = true;
  const b = $("#btn-auto");
  b.classList.toggle("on", on);
  b.setAttribute("aria-checked", String(on));
  b.querySelector(".auto-label").textContent = on ? "Automatisch" : "Nachfragen";
  if (changed && msgs.children.length) {
    add(el("div", "auto-note", on ? "Automatik an – Claude führt Änderungen jetzt ohne Rückfrage aus."
                                  : "Automatik aus – Claude fragt wieder vor jeder Änderung."));
  }
  if (on) for (const [id, c] of permCards) if (!c.classList.contains("answered") && !c.querySelector(".q")) permDone(id, true);
}
$("#btn-auto").onclick = async () => {
  const want = !S.auto;
  setAuto(want);  // sofort anzeigen
  try {
    const res = await fetch("api/auto", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ on: want }) });
    if (!res.ok) throw new Error(res.status);
    setAuto(!!(await res.json()).auto);
  } catch (e) {
    setAuto(!want);
    alert("Die Einstellung konnte nicht gespeichert werden. Bitte noch einmal versuchen.");
  }
};
document.querySelectorAll(".chip").forEach((c) => c.onclick = () => { input.value = c.textContent; autosize(); input.focus(); });
$("#btn-new").onclick = newChat; $("#btn-new2").onclick = newChat;

function closeSide() { $("#app").classList.remove("side-open"); }
$("#btn-menu").onclick = () => $("#app").classList.add("side-open");
$("#btn-close-side").onclick = closeSide; $("#scrim").onclick = closeSide;

// ------------------------------------------------------------------ Status / Login
async function status() { return (await fetch("api/status")).json(); }

function showRc(r) {
  const box = $("#rc-status");
  box.classList.remove("on", "wait");
  if (!r.enabled) { box.querySelector(".rc-text").textContent = "Remote Control aus"; return; }
  if (r.state === "aktiv") { box.classList.add("on"); box.querySelector(".rc-text").textContent = `Remote Control · „${r.name}“`; }
  else { box.classList.add("wait"); box.querySelector(".rc-text").textContent = `Remote Control ${r.state}`; }
}

function greet() {
  const h = new Date().getHours();
  $("#greeting").textContent = h < 11 ? "Guten Morgen! Was steht an?" : h < 18 ? "Hallo! Was soll ich erledigen?" : "Guten Abend! Was steht an?";
}

async function boot() {
  let st;
  try { st = await status(); } catch { setTimeout(boot, 2000); return; }
  if (!st.auth.loggedIn) { $("#app").classList.add("hidden"); $("#login").classList.remove("hidden"); return; }
  $("#login").classList.add("hidden"); $("#app").classList.remove("hidden");
  $("#acc-mail").textContent = st.auth.email || "Angemeldet";
  $("#acc-plan").textContent = st.auth.subscriptionType ? `Claude ${st.auth.subscriptionType[0].toUpperCase()}${st.auth.subscriptionType.slice(1)}` : "";
  $("#avatar").textContent = (st.auth.email || "?")[0].toUpperCase();
  showRc(st.remote); greet();
  if (!S.ws) connect();
  if (st.session) await openSession(st.session, false); else await loadSessions();
  restoreDraft();
  setBusy(st.busy); setAuto(!!st.auto);
  setInterval(async () => { try { showRc((await status()).remote); } catch {} }, 15000);
}

$("#btn-login").onclick = async () => {
  const btn = $("#btn-login"); btn.disabled = true; btn.textContent = "Einen Moment …";
  $("#login-error").classList.add("hidden");
  const win = window.open("about:blank", "_blank");
  try {
    const r = await (await fetch("api/auth/login", { method: "POST" })).json();
    if (!r.url) throw new Error(r.error || "Kein Link");
    if (win) win.location = r.url;
    $("#login-link").href = r.url;
    $("#login-step1").classList.add("hidden"); $("#login-step2").classList.remove("hidden");
    $("#login-code").focus();
  } catch (e) {
    if (win) win.close();
    $("#login-error").textContent = e.message; $("#login-error").classList.remove("hidden");
  } finally { btn.disabled = false; btn.textContent = "Anmelden"; }
};

$("#btn-code").onclick = async () => {
  const code = $("#login-code").value.trim(); if (!code) return;
  const btn = $("#btn-code"); btn.disabled = true; btn.textContent = "Verbinde …";
  $("#login-error").classList.add("hidden");
  try {
    const res = await fetch("api/auth/code", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) });
    const r = await res.json();
    if (!res.ok) { const err = new Error(r.error || "Fehlgeschlagen"); err.retry = r.retry; throw err; }
    boot();
  } catch (e) {
    $("#login-error").textContent = e.message; $("#login-error").classList.remove("hidden");
    if (e.retry) { $("#login-code").select(); }
    else { $("#login-step2").classList.add("hidden"); $("#login-step1").classList.remove("hidden"); }
  } finally { btn.disabled = false; btn.textContent = "Verbinden"; }
};
$("#login-code").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#btn-code").click(); });

$("#btn-logout").onclick = async () => {
  if (!confirm("Wirklich von Claude abmelden? Remote Control wird dann ebenfalls beendet.")) return;
  await fetch("api/auth/logout", { method: "POST" });
  location.reload();
};

boot();
