// The Claude client: one conversation turn against the Messages API, straight from the browser with the visitor's
// own API key. No SDK (the site has no build step or packages): plain fetch, the streamed reply read event by
// event, and the tool loop run here. Nothing in this file touches the DOM or storage; tests/test_js.py runs it in
// Node with a scripted fetch.
//
//   runTurn({key, model, system, tools, messages, runTool, onEvent?, signal?, fetchImpl?}) → {stop, usage, model}
//     Sends `messages` (the conversation so far, ending with the visitor's question), streams the answer, runs the
//     tools the model asks for (runTool(name, input) → {content, is_error?}) and repeats until the model is done.
//     `messages` is only ever appended to: the model's turns go back exactly as they came, thinking blocks
//     included, which the API requires.
//     onEvent: {type: "text", text} as the answer streams; {type: "tool", phase: "start" | "done", name, input, error?}.
//     stop: "end_turn" | "max_tokens" | "refusal" | "max_steps" | …  usage: tokens summed over the turn's requests.
//     Throws ApiError for anything the API refuses (bad key, rate limit, overload) and whatever fetch throws.
import { checkInput } from "./schema.js";

const URL = "https://api.anthropic.com/v1/messages";
const VERSION = "2026-10-21";
const FALLBACK_BETA = "server-side-fallback-2026-07-01";
const MAX_TOKENS = 64000; // a ceiling, not a target: answers here are short, and a cut-off answer is worse than a roomy limit
const MAX_STEPS = 8; // requests per question: the model's tool calls and the final answer

/** The models offered in the picker, most capable first. fallback: the API can re-run a declined request on another model. */
export const MODELS = [
  { id: "claude-opus-5-5", name: "Claude Opus 5.5", fallback: true },
  { id: "claude-sonnet-5-5", name: "Claude Sonnet 5.5", fallback: true },
  { id: "claude-haiku-5-5", name: "Claude Haiku 5.5", fallback: false },
];
export const DEFAULT_MODEL = MODELS[0].id;

export class ApiError extends Error {
  constructor(status, kind, message, requestId = null) {
    super(message || kind || String(status));
    this.name = "ApiError";
    this.status = status;
    this.kind = kind || "error";
    this.requestId = requestId;
  }
}

/** The request body for one step of a turn. Thinking is left to the model (it cannot be turned off on these models). */
export function requestBody({ model, system, tools, messages }) {
  const m = MODELS.find((x) => x.id === model);
  return {
    model,
    max_tokens: MAX_TOKENS,
    stream: true,
    // The prompt and the tool list are the same on every request: cached after the first one.
    system: [{ type: "text", text: system, cache_control: { type: "ephemeral" } }],
    tools,
    messages,
    output_config: { effort: "medium" },
    ...(m?.fallback ? { fallbacks: "default" } : {}),
  };
}

function headers(key, model) {
  const m = MODELS.find((x) => x.id === model);
  return {
    "content-type": "application/json",
    "x-api-key": key,
    "anthropic-version": VERSION,
    "anthropic-dangerous-direct-browser-access": "true", // the visitor's own key, sent from their own browser
    ...(m?.fallback ? { "anthropic-beta": FALLBACK_BETA } : {}),
  };
}

/** Server-sent events from a fetch response body: yields each event's parsed `data`. */
async function* events(body) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      buf += decoder.decode(value || new Uint8Array(), { stream: !done });
      let cut;
      while ((cut = buf.search(/\r?\n\r?\n/)) >= 0) {
        const raw = buf.slice(0, cut);
        buf = buf.slice(cut).replace(/^\r?\n\r?\n/, "");
        const data = raw.split(/\r?\n/).filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trimStart()).join("\n");
        if (data) yield JSON.parse(data);
      }
      if (done) return;
    }
  } finally {
    reader.releaseLock?.();
  }
}

/** One request: the reply assembled from its stream → {message, broken: Map<tool_use id, raw input text>}. */
async function streamOnce({ key, body, signal, fetchImpl, onEvent }) {
  const res = await fetchImpl(URL, { method: "POST", headers: headers(key, body.model), body: JSON.stringify(body), signal });
  if (!res.ok) {
    let json = null;
    try { json = await res.json(); } catch { /* not JSON: the status alone will do */ }
    throw new ApiError(res.status, json?.error?.type, json?.error?.message, json?.request_id || res.headers?.get?.("request-id"));
  }
  let message = null, finished = false;
  const blocks = [], partial = new Map(), broken = new Map();
  for await (const ev of events(res.body)) {
    if (ev.type === "message_start") message = { ...ev.message, content: [] };
    else if (ev.type === "content_block_start") {
      blocks[ev.index] = { ...ev.content_block };
      if (ev.content_block.type === "tool_use") partial.set(ev.index, "");
    } else if (ev.type === "content_block_delta") {
      const b = blocks[ev.index], d = ev.delta;
      if (!b) continue;
      if (d.type === "text_delta") {
        b.text = (b.text || "") + d.text;
        onEvent?.({ type: "text", text: d.text });
      } else if (d.type === "input_json_delta") partial.set(ev.index, (partial.get(ev.index) || "") + d.partial_json);
      else if (d.type === "thinking_delta") b.thinking = (b.thinking || "") + d.thinking;
      else if (d.type === "signature_delta") b.signature = d.signature;
    } else if (ev.type === "content_block_stop") {
      const b = blocks[ev.index];
      if (b?.type === "tool_use") {
        const raw = partial.get(ev.index) || "";
        // Inputs stream as the model writes them, unchecked by the API: one that does not parse is answered as an
        // error, never run.
        try {
          b.input = raw.trim() ? JSON.parse(raw) : {};
          if (!b.input || typeof b.input !== "object" || Array.isArray(b.input)) throw new Error("not an object"); // copy-ok: caught just below
        } catch {
          b.input = {};
          broken.set(b.id, raw);
        }
      }
    } else if (ev.type === "message_delta") {
      Object.assign(message, ev.delta);
      message.usage = { ...message.usage, ...ev.usage };
    } else if (ev.type === "message_stop") finished = true;
    else if (ev.type === "error") throw new ApiError(res.status, ev.error?.type, ev.error?.message);
  }
  if (!message || !finished) throw new ApiError(0, "stream_incomplete", "");
  message.content = blocks.filter(Boolean);
  return { message, broken };
}

/**
 * What to send back of a reply, and which of its tool calls to run. Normally everything, as it came. If the API
 * switched models in the middle of the reply (a "fallback" block), the thinking and tool calls from before the
 * switch are left out and the block itself stays where it was, as the API asks; those earlier calls are not run.
 */
export function echoContent(content) {
  const at = content.map((b) => b.type).lastIndexOf("fallback");
  const kept = content.filter((b, k) => k >= at || b.type === "text");
  return { content: kept, calls: kept.filter((b) => b.type === "tool_use") };
}

const NOT_RUN = JSON.stringify({ hata: "Yanıt yarıda kesildi; bu araç çalıştırılmadı." });

export async function runTurn({ key, model, system, tools, messages, runTool, onEvent, signal, fetchImpl = fetch, maxSteps = MAX_STEPS }) {
  const usage = { input: 0, cache_read: 0, cache_write: 0, output: 0 };
  const schemas = new Map(tools.map((x) => [x.name, x.input_schema]));
  let served = model;
  for (let step = 0; step < maxSteps; step++) {
    const { message, broken } = await streamOnce({ key, body: requestBody({ model, system, tools, messages }), signal, fetchImpl, onEvent });
    const u = message.usage || {};
    usage.input += u.input_tokens || 0;
    usage.cache_read += u.cache_read_input_tokens || 0;
    usage.cache_write += u.cache_creation_input_tokens || 0;
    usage.output += u.output_tokens || 0;
    served = message.model || served;
    const { content, calls } = echoContent(message.content);
    if (content.length) messages.push({ role: "assistant", content });
    const result = (call, r) => ({ type: "tool_result", tool_use_id: call.id, content: r.content, ...(r.is_error ? { is_error: true } : {}) });
    if (message.stop_reason !== "tool_use" || !calls.length) {
      // A reply that was cut off or declined can still hold tool calls: they are answered, not run, so the
      // conversation stays valid for the next question.
      if (calls.length) messages.push({ role: "user", content: calls.map((c) => result(c, { content: NOT_RUN, is_error: true })) });
      return { stop: message.stop_reason, usage, model: served, details: message.stop_details || null };
    }
    const results = await Promise.all(calls.map(async (call) => {
      onEvent?.({ type: "tool", phase: "start", name: call.name, input: call.input });
      let r;
      if (broken.has(call.id)) r = { content: JSON.stringify({ INVALID_JSON: broken.get(call.id) }), is_error: true };
      else {
        const problems = schemas.has(call.name) ? checkInput(schemas.get(call.name), call.input) : [];
        if (problems.length) r = { content: JSON.stringify({ hata: `Girdi hatalı: ${problems.join("; ")}.` }), is_error: true };
        else {
          try {
            r = await runTool(call.name, call.input);
          } catch (err) {
            r = { content: JSON.stringify({ hata: String(err?.message || err) }), is_error: true };
          }
        }
      }
      onEvent?.({ type: "tool", phase: "done", name: call.name, input: call.input, error: !!r.is_error });
      return result(call, r);
    }));
    // Every result of this step in one message, in the order the calls were made.
    messages.push({ role: "user", content: results });
  }
  return { stop: "max_steps", usage, model: served, details: null };
}
