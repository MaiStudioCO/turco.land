// What every provider client shares: the error type, and reading a streamed (server-sent events) reply.

/**
 * An API refused or broke off a request. `status` is the HTTP status (0 when there is none), `kind` the provider's
 * own name for the problem, and `reason` the same thing in the few words the panel knows how to explain:
 *   "auth" (key refused) | "permission" | "not_found" (model) | "rate_limit" | "credit" (no balance or quota)
 *   | "overloaded" | "dropped" (the stream ended early) | "request" (anything else)
 */
export class ApiError extends Error {
  constructor(status, kind, message, requestId = null, reason = null) {
    super(message || kind || String(status));
    this.name = "ApiError";
    this.status = status;
    this.kind = kind || "error";
    this.requestId = requestId;
    this.reason = reason || reasonOf(status, this.kind, this.message);
  }
}

function reasonOf(status, kind, message) {
  if (kind === "stream_incomplete") return "dropped";
  if (/credit balance|insufficient_quota|credit_balance|spend_limit|billing/i.test(`${kind} ${message}`)) return "credit";
  if (status === 401) return "auth";
  if (status === 403) return "permission";
  if (status === 404) return "not_found";
  if (status === 429) return "rate_limit";
  if (status >= 500 || /overloaded|unavailable/i.test(kind)) return "overloaded";
  return "request";
}

/** Server-sent events from a fetch response body: yields each event's parsed `data` (JSON). */
export async function* sseEvents(body) {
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
        if (data && data !== "[DONE]") yield JSON.parse(data);
      }
      if (done) return;
    }
  } finally {
    reader.releaseLock?.();
  }
}

/** The JSON body of a failed response, or null when it is not JSON. */
export async function errorBody(res) {
  try {
    return await res.json();
  } catch {
    return null;
  }
}

/** Token counts for a turn, summed over its requests: {input (not from cache), cache_read, cache_write, output}. */
export const newUsage = () => ({ input: 0, cache_read: 0, cache_write: 0, output: 0 });
