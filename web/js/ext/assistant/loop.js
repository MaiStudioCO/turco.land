// Running the tools a model asked for, the same way for every provider.
import { checkInput } from "./schema.js";

/** The answer given for a tool call that arrived in a reply that was cut off or declined: answered, never run. */
export const NOT_RUN = JSON.stringify({ hata: "Yanıt yarıda kesildi; bu araç çalıştırılmadı." });

/**
 * Run a step's tool calls together and return their results in the order the calls were made.
 *   calls: [{id, name, input, broken?}]   broken = the raw text of an input that did not parse as JSON
 *   tools: the toolkit's definitions (for their input schemas)
 *   → [{call, content, is_error}]
 * An input that did not parse, or that does not fit the tool's schema, is answered as an error the model can read
 * and try again from; such a call never reaches runTool.
 */
export function runCalls({ calls, tools, runTool, onEvent }) {
  const schemas = new Map(tools.map((x) => [x.name, x.input_schema]));
  return Promise.all(calls.map(async (call) => {
    onEvent?.({ type: "tool", phase: "start", name: call.name, input: call.input });
    let r;
    if (call.broken != null) r = { content: JSON.stringify({ INVALID_JSON: call.broken }), is_error: true };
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
    return { call, content: r.content, is_error: !!r.is_error };
  }));
}

/** Tool input text → {input} or, when it is not a JSON object, {input: {}, broken: the text}. */
export function parseInput(raw) {
  try {
    const input = String(raw || "").trim() ? JSON.parse(raw) : {};
    if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("not an object"); // copy-ok: caught just below
    return { input };
  } catch {
    return { input: {}, broken: String(raw) };
  }
}
