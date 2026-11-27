// The OpenAI client: one conversation turn against the Responses API, from the browser with the visitor's own key.
// Stateless (store: false): the whole conversation is sent each time, and every item the model returned goes back
// in order, reasoning items included, as the API asks. Same contract as claude.js runTurn; `messages` holds
// Responses API input items and is only ever appended to.
import { ApiError, sseEvents, errorBody, newUsage } from "./http.js";
import { runCalls, parseInput, NOT_RUN } from "./loop.js";

const URL = "https://api.openai.com/v1/responses";
const MAX_STEPS = 8;

/** The models offered in the picker, most capable first. */
export const MODELS = [
  { id: "gpt-6.2-astra", name: "GPT-6.2 Astra" },
  { id: "gpt-6.2-sol", name: "GPT-6.2 Sol" },
  { id: "gpt-6-luna", name: "GPT-6 Luna" },
];

export const userMessage = (text) => ({ role: "user", content: text });

/** The request body for one step. The prompt leads the input as a developer message, where the API caches it. */
export function requestBody({ model, system, tools, messages }) {
  return {
    model,
    input: [{ role: "developer", content: system }, ...messages],
    tools: tools.map((x) => ({ type: "function", name: x.name, description: x.description, parameters: x.input_schema, strict: false })),
    stream: true,
    store: false,
    include: ["reasoning.encrypted_content"], // reasoning items must be replayable without the API storing them
  };
}

const fail = (status, error) => new ApiError(status, error?.code || error?.type, error?.message);

/** One request → {output: the reply's items, status, reason, usage, model}. */
async function streamOnce({ key, body, signal, fetchImpl, onEvent }) {
  const res = await fetchImpl(URL, {
    method: "POST", signal, body: JSON.stringify(body),
    headers: { "content-type": "application/json", authorization: `Bearer ${key}` },
  });
  if (!res.ok) throw fail(res.status, (await errorBody(res))?.error);
  const seen = []; // items by output_index, from the events on the way
  let final = null;
  for await (const ev of sseEvents(res.body)) {
    if (ev.type === "response.output_text.delta") onEvent?.({ type: "text", text: ev.delta });
    else if (ev.type === "response.output_item.done") seen[ev.output_index ?? seen.length] = ev.item;
    else if (ev.type === "response.completed" || ev.type === "response.incomplete") final = ev.response || {};
    else if (ev.type === "response.failed") throw fail(res.status, ev.response?.error);
    else if (ev.type === "error") throw fail(res.status, ev.error || ev);
  }
  if (!final) throw new ApiError(0, "stream_incomplete", "");
  const output = Array.isArray(final.output) && final.output.length ? final.output : seen.filter(Boolean);
  return { output, status: final.status, reason: final.incomplete_details?.reason || null, usage: final.usage || {}, model: final.model };
}

export async function runTurn({ key, model, system, tools, messages, runTool, onEvent, signal, fetchImpl = fetch, maxSteps = MAX_STEPS }) {
  const usage = newUsage();
  let served = model;
  for (let step = 0; step < maxSteps; step++) {
    const r = await streamOnce({ key, body: requestBody({ model, system, tools, messages }), signal, fetchImpl, onEvent });
    const cached = r.usage.input_tokens_details?.cached_tokens || 0;
    usage.input += Math.max(0, (r.usage.input_tokens || 0) - cached);
    usage.cache_read += cached;
    usage.cache_write += r.usage.input_tokens_details?.cache_write_tokens || 0;
    usage.output += r.usage.output_tokens || 0;
    served = r.model || served;
    messages.push(...r.output);
    const calls = r.output.filter((x) => x.type === "function_call");
    const refused = r.output.some((x) => x.type === "message" && (x.content || []).some((c) => c.type === "refusal"));
    const output = (call, content) => ({ type: "function_call_output", call_id: call.call_id, output: content });
    const stop = r.status === "incomplete" ? (r.reason === "max_output_tokens" ? "max_tokens" : r.reason === "content_filter" ? "refusal" : "failed")
      : refused ? "refusal" : calls.length ? null : "end_turn";
    if (stop) {
      // Calls in a reply that was cut off or declined are answered, not run: the conversation stays valid.
      messages.push(...calls.map((c) => output(c, NOT_RUN)));
      return { stop, usage, model: served, details: null };
    }
    const done = await runCalls({ calls: calls.map((c) => ({ id: c.call_id, name: c.name, ref: c, ...parseInput(c.arguments) })), tools, runTool, onEvent });
    messages.push(...done.map((d) => output(d.call.ref, d.content)));
  }
  return { stop: "max_steps", usage, model: served, details: null };
}
