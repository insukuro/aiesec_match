import { useCallback, useMemo, useState } from "react";
import type { FormStep } from "../../shared/api/types";
import { evaluate } from "../../shared/lib/condition";
import { getPath, setPath, stripEmpty } from "../../shared/lib/get";
import { validateAge } from "../../shared/lib/age";

function convertDuration(value: unknown): { min_weeks?: number; max_weeks?: number } | null {
  if (!Array.isArray(value) || value.length === 0) return null;
  const nums = value.map((v) => Number(v)).filter((n) => Number.isFinite(n));
  if (nums.length === 0) return null;
  return { min_weeks: Math.min(...nums), max_weeks: Math.max(...nums) };
}

export function useFormState(step: FormStep, initial: Record<string, unknown>) {
  const [values, setValues] = useState<Record<string, unknown>>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const visibleFields = useMemo(
    () => step.fields.filter((f) => evaluate(f.show_if, values)),
    [step.fields, values]
  );

  const update = useCallback((fieldId: string, mapsTo: string | undefined, value: unknown) => {
    setValues((prev) => {
      const next = setPath(prev, mapsTo ?? fieldId, value);
      if (mapsTo === "financial.willing_to_pay" && value !== true) {
        const withoutRubles = setPath(next, "financial.max_budget_rub", undefined);
        return setPath(withoutRubles, "financial.max_budget_eur", undefined);
      }
      if (mapsTo === "financial.max_budget_rub") {
        return setPath(next, "financial.max_budget_eur", undefined);
      }
      return next;
    });
    setErrors((prev) => ({ ...prev, [fieldId]: "" }));
  }, []);

  const validate = useCallback((): boolean => {
    const next: Record<string, string> = {};
    for (const f of visibleFields) {
      const v = getPath(values, f.maps_to ?? f.id);
      const empty = v == null || v === "" || (Array.isArray(v) && v.length === 0);
      if (f.required && empty) next[f.id] = "Обязательное поле";
      const max = f.validation?.max_length;
      if (max && typeof v === "string" && v.length > max) next[f.id] = `Не более ${max} символов`;
      const num = f.validation;
      if (num?.min != null && typeof v === "number" && v < num.min) next[f.id] = `Минимум ${num.min}`;
      if (num?.max != null && typeof v === "number" && v > num.max) next[f.id] = `Максимум ${num.max}`;
      if (f.maps_to?.startsWith("duration.") && typeof v === "number" && !Number.isInteger(v)) {
        next[f.id] = "Укажите целое число недель";
      }
      if (f.maps_to === "duration.max_weeks") {
        const min = getPath(values, "duration.min_weeks");
        if (typeof min === "number" && typeof v === "number" && min > v) {
          next[f.id] = "Верхняя граница должна быть не меньше нижней";
        }
      }
      if (f.kind === "date" && (f.maps_to === "birth_date" || f.id === "birth_date") && typeof v === "string") {
        const ageErr = validateAge(v);
        if (ageErr) next[f.id] = ageErr;
      }
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  }, [visibleFields, values]);

  const sanitized = useMemo(() => {
    const raw = stripEmpty(values) as Record<string, unknown>;
    if (Array.isArray(raw.duration)) {
      raw.duration = convertDuration(raw.duration);
    } else if (raw.duration && typeof raw.duration === "object") {
      const bounds = Object.fromEntries(Object.entries(raw.duration).filter(([, value]) => value != null));
      raw.duration = Object.keys(bounds).length ? bounds : null;
    }
    return raw;
  }, [values]);

  return { values, errors, visibleFields, update, validate, sanitized };
}
