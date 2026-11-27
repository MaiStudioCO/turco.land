// Asistan: ask anything about the site's data, answered by Claude with the visitor's own Anthropic API key.
//
// The site has no server, so the browser talks to api.anthropic.com directly (claude.js). The model does not get
// the data files; it gets tools (tools.js) that look things up in the data already loaded here, and one tool that
// marks iller on the map. The key stays in this browser: in sessionStorage, or in localStorage if the visitor asks
// to keep it.
//
//   app mode "assistant"; URL hash #asistan=1; top-bar button "Asistan"
//   app.assistant = {open(), ask(text), state()} for the console and tests
import { t } from "../../i18n/tr.js";
import { esc, compact } from "../../format.js";
import { icon } from "../../ui/icon.js";
import { buildData } from "../advisors/core/data.js";
import { createToolkit } from "./tools.js";
import { runTurn, ApiError, MODELS, DEFAULT_MODEL } from "./claude.js";
import { renderMarkdown } from "./markdown.js";

const KEY = "turco.ai.key";
const MODEL = "turco.ai.model";
const DOCK_W = 420;
const KEYS_URL = "https://platform.claude.com/settings/keys";
const SUGGEST = ["ai.suggest.1", "ai.suggest.2", "ai.suggest.3", "ai.suggest.4"];
const TABLE_LABEL = { iller: "ai.tool.table.iller", sehirler: "ai.tool.table.sehirler", ilceler: "ai.tool.table.ilceler" };
const MODEL_NOTE = { "claude-opus-5-5": "ai.model.opus", "claude-sonnet-5-5": "ai.model.sonnet", "claude-haiku-5-5": "ai.model.haiku" };

const store = (kind) => {
  try {
    return window[kind];
  } catch {
    return null; // storage is off: the key lives for this page only
  }
};
function readKey() {
  for (const kind of ["sessionStorage", "localStorage"]) {
    try {
      const v = store(kind)?.getItem(KEY);
      if (v) return { key: v, kept: kind === "localStorage" };
    } catch { /* try the next one */ }
  }
  return { key: "", kept: false };
}
function writeKey(key, keep) {
  for (const kind of ["sessionStorage", "localStorage"]) {
    try { store(kind)?.removeItem(KEY); } catch { /* nothing to clear */ }
  }
  if (!key) return;
  try { store(keep ? "localStorage" : "sessionStorage")?.setItem(KEY, key); } catch { /* kept in memory below */ }
}

function injectCss() {
  if (document.getElementById("assistant-css")) return;
  const l = document.createElement("link");
  l.id = "assistant-css";
  l.rel = "stylesheet";
  l.href = new URL("../../../css/assistant.css", import.meta.url).href;
  document.head.appendChild(l);
}

export function install(app) {
  if (!Array.isArray(app.data.states) || !app.data.states.length) return;
  injectCss();

  let key = readKey().key; // also the in-memory copy when storage is unavailable
  let model = DEFAULT_MODEL;
  try {
    const saved = store("localStorage")?.getItem(MODEL);
    if (MODELS.some((m) => m.id === saved)) model = saved;
  } catch { /* the default */ }

  let root = null, log = null, input = null;
  let kit = null, kitP = null;
  let messages = []; // the conversation as the API sees it; only ever appended to
  let view = []; // what the panel shows: {role: "user", text} | {role: "bot", text, tools, state, usage, stop, error}
  let busy = false, ctl = null, setupOpen = false, marked = false;

  // --- data and tools --------------------------------------------------------------------------------------------
  function act(action) {
    if (action.type !== "map") return false;
    const index = new Map(app.w.raw.states.map((s, k) => [s.abbr, k]));
    const owners = action.states.map((p) => index.get(p)).filter((k) => k != null);
    if (owners.length) {
      const h = { states: new Set(owners), dimOthers: true, color: "#ecd08e" };
      app.setHighlight(h);
      const b = app.highlightBounds(h);
      if (b) app.fitBounds(b.x0, b.y0, b.x1, b.y1, { padLeft: 40, padRight: 40, padTop: 40, padBottom: 40, maxScale: 2.4, ms: 650 });
      marked = true;
    } else if (marked) {
      app.setHighlight(null);
      marked = false;
    }
    if ("lens" in action) app.setLens(action.lens);
    return true;
  }
  function ensureKit() {
    kitP ??= (app.advisors?.ensureData ? app.advisors.ensureData() : app.loadCounties().catch(() => null).then(() => buildData(app))).then((data) => {
      kit = createToolkit({
        levels: data.levels, states: app.data.states, nation: app.data.nation, resources: app.data.resources,
        lenses: app.data.lenses?.lenses || [], load: (name) => app.loadData(name), act,
      });
      return kit;
    });
    return kitP;
  }

  // --- top-bar button --------------------------------------------------------------------------------------------
  const btn = app.ui.addTopButton({
    id: "btn-assistant", icon: "g-people", label: t("ai.button"), title: t("ai.buttonTitle"),
    onClick: () => (app.mode === "assistant" ? app.setMode(null) : app.setMode("assistant", {})),
  });
  if (btn) {
    btn.innerHTML = `<svg class="icon" width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 2.5l1.9 5.6 5.6 1.9-5.6 1.9L12 17.5l-1.9-5.6L4.5 10l5.6-1.9z" fill="currentColor"/><path d="M18.5 15l.9 2.6 2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9z" fill="currentColor"/></svg><span class="lbl">${esc(t("ai.button"))}</span>`;
    btn.setAttribute("aria-pressed", "false");
  }
  app.on("mode", ({ name }) => btn?.setAttribute("aria-pressed", String(name === "assistant")));

  // --- rendering -------------------------------------------------------------------------------------------------
  const toolLabel = (name, inp) => (name === "tablo_sorgula" ? t(TABLE_LABEL[inp?.duzey] || TABLE_LABEL.iller)
    : name === "il_profili" ? t("ai.tool.profile", { il: String(inp?.il ?? "") })
    : name === "depremler" ? t("ai.tool.quakes") : name === "yerler" ? t("ai.tool.places")
    : name === "goc_akislari" ? t("ai.tool.migration") : t("ai.tool.map"));

  function describe(err) {
    if (!(err instanceof ApiError)) return { text: t("ai.err.network"), detail: "" };
    const detail = err.message && err.message !== err.kind ? err.message : "";
    const text = err.status === 401 ? t("ai.err.key")
      : err.status === 403 ? t("ai.err.permission")
      : err.status === 404 ? t("ai.err.model")
      : err.status === 429 ? t("ai.err.rate")
      : err.kind === "overloaded_error" || err.status >= 500 ? t("ai.err.busy")
      : err.kind === "stream_incomplete" ? t("ai.err.dropped")
      : /credit balance/i.test(detail) ? t("ai.err.credit")
      : t("ai.err.request");
    return { text, detail };
  }

  function itemHtml(item) {
    if (item.role === "user") return `<div class="ai-bubble">${esc(item.text).replace(/\n/g, "<br>")}</div>`;
    const tools = item.tools.length ? `<div class="ai-tools">${item.tools.map((x) => `<span class="ai-tool${x.done ? (x.error ? " bad" : " ok") : " run"}">${esc(x.label)}</span>`).join("")}</div>` : "";
    const body = item.text ? `<div class="ai-bubble ai-md">${renderMarkdown(item.text)}</div>` : "";
    const wait = item.state === "busy" && !item.text ? `<div class="ai-wait" role="status">${esc(t("ai.thinking"))}<i></i><i></i><i></i></div>` : "";
    const note = item.state === "stopped" ? t("ai.stopped")
      : item.stop === "refusal" ? t("ai.stop.refusal") : item.stop === "max_tokens" ? t("ai.stop.length") : item.stop === "max_steps" ? t("ai.stop.steps") : "";
    const usage = item.usage && item.state === "done"
      ? t("ai.usage", { input: compact(item.usage.input + item.usage.cache_read + item.usage.cache_write), output: compact(item.usage.output) }) : "";
    const meta = note || usage ? `<div class="ai-meta">${note ? `<span class="ai-note">${esc(note)}</span>` : ""}${usage ? `<span>${esc(usage)}</span>` : ""}</div>` : "";
    const error = item.error ? `<div class="ai-error" role="alert"><b>${esc(item.error.text)}</b>${item.error.detail ? `<span>${esc(item.error.detail)}</span>` : ""}
      <button type="button" class="btn" data-act="retry">${esc(t("ai.retry"))}</button></div>` : "";
    return `${tools}${body}${wait}${meta}${error}`;
  }
  function paint(item) {
    if (!log || !item.el) return;
    const stick = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
    item.el.innerHTML = itemHtml(item);
    if (stick) log.scrollTop = log.scrollHeight;
  }
  function add(item) {
    view.push(item);
    if (!log) return;
    log.querySelector(".ai-empty")?.remove();
    item.el = document.createElement("div");
    item.el.className = `ai-msg ${item.role}`;
    log.appendChild(item.el);
    item.el.innerHTML = itemHtml(item);
    log.scrollTop = log.scrollHeight;
  }
  let queued = new Set(), frame = 0;
  function paintSoon(item) {
    queued.add(item);
    frame ||= requestAnimationFrame(() => {
      frame = 0;
      const list = queued;
      queued = new Set();
      list.forEach(paint);
    });
  }

  function emptyHtml() {
    return `<div class="ai-empty"><p>${esc(t("ai.intro"))}</p>
      <div class="ai-suggest">${SUGGEST.map((k) => `<button type="button" data-act="suggest">${esc(t(k))}</button>`).join("")}</div></div>`;
  }
  function setupHtml() {
    const saved = readKey();
    return `<div class="ai-setup"><h3>${esc(t("ai.setup.title"))}</h3><p>${esc(t("ai.setup.intro"))}</p>
      <ul><li>${esc(t("ai.setup.local"))}</li><li>${esc(t("ai.setup.sent"))}</li><li>${esc(t("ai.setup.limit"))}</li></ul>
      <label class="ai-field"><span>${esc(t("ai.setup.keyLabel"))}</span>
        <input type="password" class="ai-key" autocomplete="off" spellcheck="false" placeholder="${key ? esc(t("ai.setup.keySaved")) : "sk-ant-…"}"></label>
      <label class="ai-check"><input type="checkbox" class="ai-keep"${saved.kept ? " checked" : ""}> <span>${esc(t("ai.setup.keep"))}</span></label>
      <label class="ai-field"><span>${esc(t("ai.setup.model"))}</span>
        <select class="ai-model">${MODELS.map((m) => `<option value="${m.id}"${m.id === model ? " selected" : ""}>${esc(`${m.name}: ${t(MODEL_NOTE[m.id])}`)}</option>`).join("")}</select></label>
      <p class="ai-setup-msg" role="status"></p>
      <div class="ai-actions"><button type="button" class="btn" data-act="save">${esc(t("ai.setup.save"))}</button>
        ${key ? `<button type="button" class="ai-link" data-act="forget">${esc(t("ai.setup.forget"))}</button>` : ""}
        <a class="ai-link" href="${KEYS_URL}" target="_blank" rel="noopener noreferrer">${esc(t("ai.setup.where"))}</a></div></div>`;
  }
  function renderAll() {
    if (!root) return;
    const showSetup = setupOpen || !key;
    root.innerHTML = `<header class="ai-head"><h2>${esc(t("ai.title"))}</h2>
        <button type="button" class="ai-hbtn" data-act="new" title="${esc(t("ai.new"))}" aria-label="${esc(t("ai.new"))}">${esc(t("ai.newShort"))}</button>
        <button type="button" class="ai-hbtn" data-act="setup" aria-pressed="${showSetup}" title="${esc(t("ai.settingsTitle"))}">${esc(t("ai.settings"))}</button>
        <button type="button" class="icon-btn ai-close" data-act="close" aria-label="${esc(t("ai.closeAria"))}" title="${esc(t("panel.close"))}">${icon("close", "✕", { size: 12 })}</button></header>
      ${showSetup ? setupHtml() : ""}
      <div class="ai-log" role="log" aria-label="${esc(t("ai.logAria"))}"${showSetup ? " hidden" : ""}></div>
      <form class="ai-form"${showSetup ? " hidden" : ""}><textarea class="ai-input" rows="1" placeholder="${esc(t("ai.placeholder"))}" aria-label="${esc(t("ai.placeholder"))}"></textarea>
        <button type="submit" class="btn ai-send">${esc(t("ai.send"))}</button></form>
      <p class="ai-foot"${showSetup ? " hidden" : ""}>${esc(t("ai.foot"))}</p>`;
    log = root.querySelector(".ai-log");
    input = root.querySelector(".ai-input");
    if (!view.length) log.innerHTML = emptyHtml();
    for (const item of view) {
      item.el = document.createElement("div");
      item.el.className = `ai-msg ${item.role}`;
      item.el.innerHTML = itemHtml(item);
      log.appendChild(item.el);
    }
    log.scrollTop = log.scrollHeight;
    syncForm();
    (showSetup ? root.querySelector(".ai-key") : input)?.focus({ preventScroll: true });
  }
  function syncForm() {
    const send = root?.querySelector(".ai-send");
    if (!send) return;
    send.textContent = t(busy ? "ai.stop" : "ai.send");
    send.classList.toggle("stop", busy);
  }
  function grow() {
    if (!input) return;
    input.style.height = "auto";
    input.style.height = `${Math.min(140, input.scrollHeight)}px`;
  }

  // --- a turn ----------------------------------------------------------------------------------------------------
  async function turn(item) {
    busy = true;
    ctl = new AbortController();
    item.state = "busy";
    item.error = null;
    syncForm();
    paint(item);
    try {
      const k = await ensureKit();
      const res = await runTurn({
        key, model, system: k.system(), tools: k.tools, messages, runTool: k.run, signal: ctl.signal,
        onEvent(ev) {
          if (ev.type === "text") item.text += ev.text;
          else if (ev.phase === "start") {
            if (item.text && !item.text.endsWith("\n\n")) item.text += "\n\n"; // the next step's words start a new paragraph
            item.tools.push({ name: ev.name, label: toolLabel(ev.name, ev.input), done: false, error: false });
          } else {
            const open = item.tools.find((x) => x.name === ev.name && !x.done);
            if (open) { open.done = true; open.error = ev.error; }
          }
          paintSoon(item);
        },
      });
      item.usage = res.usage;
      item.stop = res.stop;
      item.state = "done";
    } catch (err) {
      if (err?.name === "AbortError") item.state = "stopped";
      else {
        if (!(err instanceof ApiError)) console.error(err);
        item.state = "error";
        item.error = describe(err);
        if (err instanceof ApiError && err.status === 401) {
          setupOpen = true;
          busy = false;
          renderAll();
          const msg = root?.querySelector(".ai-setup-msg");
          if (msg) msg.textContent = t("ai.err.key");
          return;
        }
      }
    } finally {
      busy = false;
      ctl = null;
    }
    for (const x of item.tools) x.done = true;
    syncForm();
    paint(item);
  }
  function ask(text) {
    const q = String(text || "").trim();
    if (!q || busy) return false;
    if (!key) { setupOpen = true; renderAll(); return false; }
    add({ role: "user", text: q });
    messages.push({ role: "user", content: q });
    const item = { role: "bot", text: "", tools: [], state: "busy", usage: null, stop: null, error: null };
    add(item);
    turn(item);
    return true;
  }
  function reset() {
    ctl?.abort();
    messages = [];
    view = [];
    if (marked) { app.setHighlight(null); marked = false; }
    renderAll();
  }

  // --- events ----------------------------------------------------------------------------------------------------
  function onClick(e) {
    const b = e.target.closest("button[data-act]");
    if (!b) return;
    const a = b.dataset.act;
    if (a === "close") return app.setMode(null);
    if (a === "new") return reset();
    if (a === "setup") { setupOpen = !setupOpen || !key; return renderAll(); }
    if (a === "suggest") return ask(b.textContent);
    if (a === "retry") { const last = view.at(-1); return last?.role === "bot" && !busy ? turn(last) : null; }
    if (a === "forget") {
      key = "";
      writeKey("", false);
      setupOpen = true;
      return renderAll();
    }
    if (a === "save") {
      const typed = root.querySelector(".ai-key").value.trim();
      const keep = root.querySelector(".ai-keep").checked;
      const msg = root.querySelector(".ai-setup-msg");
      if (!typed && !key) { msg.textContent = t("ai.setup.empty"); return; }
      if (typed) key = typed;
      writeKey(key, keep);
      model = root.querySelector(".ai-model").value;
      try { store("localStorage")?.setItem(MODEL, model); } catch { /* this visit only */ }
      setupOpen = false;
      renderAll();
    }
  }
  function onSubmit(e) {
    e.preventDefault();
    if (busy) return ctl?.abort();
    if (ask(input.value)) { input.value = ""; grow(); }
  }
  function onKey(e) {
    if (e.target !== input || e.key !== "Enter" || e.shiftKey || e.isComposing) return;
    e.preventDefault();
    onSubmit(e);
  }

  // --- mode and URL ----------------------------------------------------------------------------------------------
  app.registerMode("assistant", {
    enter() {
      const dock = app.ui.dock("left", { width: DOCK_W, label: t("ai.title") });
      dock.classList.add("ai-dock");
      root = document.createElement("div");
      root.className = "ai-root";
      root.addEventListener("click", onClick);
      root.addEventListener("submit", onSubmit);
      root.addEventListener("keydown", onKey);
      root.addEventListener("input", (e) => { if (e.target === input) grow(); });
      dock.appendChild(root);
      renderAll();
      ensureKit().catch((err) => console.error(err)); // the tables are ready by the first question
    },
    exit() {
      ctl?.abort();
      if (marked) { app.setHighlight(null); marked = false; }
      const dock = root?.parentElement;
      root?.remove();
      root = log = input = null;
      for (const item of view) item.el = null;
      dock?.classList.remove("ai-dock");
      queueMicrotask(() => { if (dock && !dock.children.length) app.ui.undock("left"); });
    },
  });

  app.hash.register("asistan", {
    get: () => (app.mode === "assistant" ? "1" : null),
    set(v) {
      if (v && app.mode !== "assistant") app.setMode("assistant", {});
      else if (!v && app.mode === "assistant") app.setMode(null);
    },
  });

  app.assistant = {
    open: () => (app.mode === "assistant" ? true : app.setMode("assistant", {})),
    ask: (text) => { if (app.mode !== "assistant") app.setMode("assistant", {}); return ask(text); },
    state: () => ({ busy, model, hasKey: !!key, messages, view: view.map(({ el, ...rest }) => rest) }),
    ensureKit,
  };
}
