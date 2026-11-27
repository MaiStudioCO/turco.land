// Checks a tool's input against its JSON Schema (the small subset the tools use: objects with required and
// additionalProperties, strings with enum, numbers, integers, booleans, arrays of those). The assistant streams
// tool inputs as the model writes them, so the API no longer checks them for us: every input is checked here
// before a tool runs.

/** → a list of problems as text ([] when the input fits the schema). */
export function checkInput(schema, value, path = "") {
  const at = path || "girdi";
  const errors = [];
  const type = schema?.type;
  if (type === "object") {
    if (!value || typeof value !== "object" || Array.isArray(value)) return [`${at}: nesne olmalı`];
    const props = schema.properties || {};
    for (const key of schema.required || []) if (value[key] === undefined) errors.push(`${path ? `${path}.` : ""}${key}: zorunlu alan eksik`);
    for (const [key, v] of Object.entries(value)) {
      const where = `${path ? `${path}.` : ""}${key}`;
      if (!(key in props)) {
        if (schema.additionalProperties === false) errors.push(`${where}: bilinmeyen alan`);
        continue;
      }
      errors.push(...checkInput(props[key], v, where));
    }
    return errors;
  }
  if (type === "array") {
    if (!Array.isArray(value)) return [`${at}: liste olmalı`];
    if (schema.maxItems != null && value.length > schema.maxItems) errors.push(`${at}: en çok ${schema.maxItems} öğe`);
    value.forEach((v, k) => errors.push(...checkInput(schema.items || {}, v, `${at}[${k}]`)));
    return errors;
  }
  if (type === "string" && typeof value !== "string") return [`${at}: metin olmalı`];
  if (type === "boolean" && typeof value !== "boolean") return [`${at}: true ya da false olmalı`];
  if ((type === "number" || type === "integer") && !Number.isFinite(value)) return [`${at}: sayı olmalı`];
  if (type === "integer" && !Number.isInteger(value)) return [`${at}: tam sayı olmalı`];
  if (Array.isArray(type) && !type.some((k) => (k === "number" ? Number.isFinite(value) : typeof value === k))) return [`${at}: ${type.join(" ya da ")} olmalı`];
  if (schema?.enum && !schema.enum.includes(value)) errors.push(`${at}: şunlardan biri olmalı: ${schema.enum.join(", ")}`);
  if (schema?.minimum != null && Number.isFinite(value) && value < schema.minimum) errors.push(`${at}: en az ${schema.minimum}`);
  if (schema?.maximum != null && Number.isFinite(value) && value > schema.maximum) errors.push(`${at}: en çok ${schema.maximum}`);
  return errors;
}
