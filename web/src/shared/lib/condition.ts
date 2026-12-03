import type { Condition } from "../api/types";
import { getPath } from "./get";

export function evaluate(cond: Condition | undefined, values: Record<string, unknown>): boolean {
  if (!cond) return true;
  if ("any" in cond) return cond.any.some((c) => evaluate(c, values));
  if ("all" in cond) return cond.all.every((c) => evaluate(c, values));
  const v = getPath(values, cond.field);
  const selected = Array.isArray(v) ? v : [v];
  const candidates = Array.isArray(cond.value) ? cond.value : [];
  switch (cond.op) {
    case "eq": return v === cond.value;
    case "in": return selected.some((item) => candidates.includes(item));
    case "not_in": return Array.isArray(cond.value) && selected.every((item) => !candidates.includes(item));
    case "empty": return v == null || v === "" || (Array.isArray(v) && v.length === 0);
    case "not_empty": return !(v == null || v === "" || (Array.isArray(v) && v.length === 0));
  }
}
