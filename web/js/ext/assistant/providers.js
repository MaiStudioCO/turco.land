// The AI providers the assistant can talk to. Each has its own client (its own request and stream format, and its
// own shape for the conversation it keeps), behind one contract:
//   runTurn({key, model, system, tools, messages, runTool, onEvent?, signal?}) → {stop, usage, model}
//   userMessage(text) → the entry to push on `messages` for the visitor's question
// A conversation belongs to the provider that started it: switching provider starts a new one.
import * as claude from "./claude.js";
import * as openai from "./openai.js";
import * as gemini from "./gemini.js";

export const PROVIDERS = [
  {
    id: "anthropic", name: "Anthropic Claude", host: "api.anthropic.com", keysUrl: "https://platform.claude.com/settings/keys",
    placeholder: "sk-ant-…", models: claude.MODELS, runTurn: claude.runTurn, userMessage: claude.userMessage,
  },
  {
    id: "openai", name: "OpenAI", host: "api.openai.com", keysUrl: "https://platform.openai.com/api-keys",
    placeholder: "sk-…", models: openai.MODELS, runTurn: openai.runTurn, userMessage: openai.userMessage,
  },
  {
    id: "gemini", name: "Google Gemini", host: "generativelanguage.googleapis.com", keysUrl: "https://aistudio.google.com/apikey",
    placeholder: "", models: gemini.MODELS, runTurn: gemini.runTurn, userMessage: gemini.userMessage,
  },
];

/** The provider with this id, or the first one. */
export const providerById = (id) => PROVIDERS.find((p) => p.id === id) || PROVIDERS[0];
