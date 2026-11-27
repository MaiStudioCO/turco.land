// The Gemini client: one conversation turn against streamGenerateContent, from the browser with the visitor's own
// key (sent in a header, never in the address). Same contract as claude.js runTurn; `messages` holds Gemini
// `contents` entries and is only ever appended to. The model's parts go back as they arrived, because a part can
// carry a thought signature that the API checks on the next request; only neighbouring pieces of plain text (a
// stream delivers an answer a few words at a time) are joined into one part.
import { ApiError, sseEvents, errorBody, newUsage } from "./http.js";
import { runCalls, NOT_RUN } from "./loop.js";

const BASE = "https://generativelanguage.googleapis.com/v1beta/models/";
const MAX_STEPS = 8;
const DECLINED = new Set(["SAFETY", "RECITATION", "LANGUAGE", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"]);

/** The models offered in the picker, most capable first. */
export const MODELS = [
  { id: "gemini-4-carbon", name: "Gemini 4 Carbon" },
  { id: "gemini-3.8-flash", name: "Gemini 3.8 Flash" },
  { id: "gemini-3.5-flash-lite", name: "Gemini 3.5 Flash-Lite" },
];

export const userMessage = (text) => ({ role: "user", parts: [{ text }] });

/**
 * A tool's JSON Schema in the subset Gemini's `parameters` documents: upper-case type names, and only type,
 * description, enum, properties, required and items. A property with no single type becomes a string. (Ranges and
 * unknown fields are still checked here before a tool runs.)
 */
export function geminiSchema(schema) {
  const type = typeof schema?.type === "string" ? schema.type.toUpperCase() : "STRING";
  const out = { type };
  if (schema?.description) out.description = schema.description;
  if (Array.isArray(schema?.enum)) out.enum = schema.enum;
  if (type === "OBJECT") {
    out.properties = Object.fromEntries(Object.entries(schema.properties || {}).map(([k, v]) => [k, geminiSchema(v)]));
    if (schema.required?.length) out.required = schema.required;
  }
  if (type === "ARRAY") out.items = geminiSchema(schema.items || {});
  return out;
}

export function requestBody({ system, tools, messages }) {
  return {
    systemInstruction: { parts: [{ text: system }] },
    contents: messages,
    tools: [{ functionDeclarations: tools.map((x) => ({ name: x.name, description: x.description, parameters: geminiSchema(x.input_schema) })) }],
  };
}

const urlFor = (model) => `${BASE}${encodeURIComponent(String(model).replace(/^models\//, ""))}:streamGenerateContent?alt=sse`;

function fail(status, json) {
  const e = (Array.isArray(json) ? json[0] : json)?.error || {};
  const badKey = (e.details || []).some((d) => d.reason === "API_KEY_INVALID") || /api key not valid/i.test(e.message || "");
  return new ApiError(status, e.status, e.message, null, badKey ? "auth" : null);
}

/** A part that is nothing but text: no signature, not a thought, no call. */
const isPlainText = (part) => typeof part.text === "string" && Object.keys(part).length === 1;

/** One request → {parts: the model's parts, finish, blocked, usage, model}. */
async function streamOnce({ key, model, body, signal, fetchImpl, onEvent }) {
  const res = await fetchImpl(urlFor(model), {
    method: "POST", signal, body: JSON.stringify(body),
    headers: { "content-type": "application/json", "x-goog-api-key": key },
  });
  if (!res.ok) throw fail(res.status, await errorBody(res));
  const parts = [];
  let finish = null, blocked = null, usage = {}, version = null;
  for await (const chunk of sseEvents(res.body)) {
    if (chunk.error) throw fail(res.status, chunk);
    const c = chunk.candidates?.[0];
    for (const part of c?.content?.parts || []) {
      const plain = isPlainText(part), last = parts.at(-1);
      if (plain && !part.text) continue; // an empty closing piece
      if (plain && last && isPlainText(last)) parts[parts.length - 1] = { text: last.text + part.text };
      else parts.push(part);
      if (typeof part.text === "string" && !part.thought) onEvent?.({ type: "text", text: part.text });
    }
    if (c?.finishReason) finish = c.finishReason;
    if (chunk.promptFeedback?.blockReason) blocked = chunk.promptFeedback.blockReason;
    if (chunk.usageMetadata) usage = chunk.usageMetadata;
    if (chunk.modelVersion) version = chunk.modelVersion;
  }
  if (!finish && !blocked) throw new ApiError(0, "stream_incomplete", "");
  return { parts, finish, blocked, usage, model: version };
}

/** A tool's JSON result as the object Gemini expects for a function response. */
function responseObject(content, isError) {
  let value;
  try { value = JSON.parse(content); } catch { value = content; }
  if (isError) return { error: value?.hata ?? value };
  return value && typeof value === "object" && !Array.isArray(value) ? value : { result: value };
}

export async function runTurn({ key, model, system, tools, messages, runTool, onEvent, signal, fetchImpl = fetch, maxSteps = MAX_STEPS }) {
  const usage = newUsage();
  let served = model;
  for (let step = 0; step < maxSteps; step++) {
    const r = await streamOnce({ key, model, body: requestBody({ system, tools, messages }), signal, fetchImpl, onEvent });
    const cached = r.usage.cachedContentTokenCount || 0;
    usage.input += Math.max(0, (r.usage.promptTokenCount || 0) - cached);
    usage.cache_read += cached;
    usage.output += (r.usage.candidatesTokenCount || 0) + (r.usage.thoughtsTokenCount || 0);
    served = r.model || served;
    if (r.parts.length) messages.push({ role: "model", parts: r.parts });
    const calls = r.parts.filter((p) => p.functionCall).map((p) => p.functionCall);
    const answer = (fc, content, isError) => ({ functionResponse: { name: fc.name, ...(fc.id != null ? { id: fc.id } : {}), response: responseObject(content, isError) } });
    const stop = r.blocked || DECLINED.has(r.finish) ? "refusal" : r.finish === "MAX_TOKENS" ? "max_tokens" : r.finish !== "STOP" ? "failed" : calls.length ? null : "end_turn";
    if (stop) {
      // Calls in a reply that was cut off or declined are answered, not run: the conversation stays valid.
      if (calls.length) messages.push({ role: "user", parts: calls.map((fc) => answer(fc, NOT_RUN, true)) });
      return { stop, usage, model: served, details: null };
    }
    const done = await runCalls({ calls: calls.map((fc, k) => ({ id: fc.id ?? k, name: fc.name, input: fc.args || {}, ref: fc })), tools, runTool, onEvent });
    messages.push({ role: "user", parts: done.map((d) => answer(d.call.ref, d.content, d.is_error)) });
  }
  return { stop: "max_steps", usage, model: served, details: null };
}
