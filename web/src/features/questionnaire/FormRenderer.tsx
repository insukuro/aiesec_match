import { useState } from "react";
import type { FormOptions, FormStep } from "../../shared/api/types";
import { getPath } from "../../shared/lib/get";
import { useFormState } from "./useFormState";
import { FieldRenderer } from "./FieldRenderer";
import { Button } from "../../shared/ui/Button";
import { Spinner } from "../../shared/ui/Spinner";

export interface FormRendererProps {
  step: FormStep;
  options: FormOptions;
  initialValues: Record<string, unknown>;
  onNext: (values: Record<string, unknown>) => Promise<void> | void;
  onBack?: () => void;
  onDirty?: () => void;
  nextLabel?: string;
  busyLabel?: string;
}

export function FormRenderer({
  step, options, initialValues, onNext, onBack, onDirty, nextLabel = "Далее", busyLabel = "Сохраняем…",
}: FormRendererProps) {
  const { values, errors, visibleFields, update, validate, sanitized } = useFormState(step, initialValues);
  const [busy, setBusy] = useState(false);
  const hasRequired = visibleFields.some((f) => f.required);
  const legacyBudget = getPath(values, "financial.max_budget_eur");
  const rubleBudget = getPath(values, "financial.max_budget_rub");
  const selectedInterests = new Set(
    visibleFields.flatMap((field) => {
      if (field.id !== "spheres" && field.id !== "activities") return [];
      const selected = getPath(values, field.maps_to ?? field.id);
      return Array.isArray(selected) ? selected.map(String) : [];
    }),
  );

  const submit = async () => {
    if (busy || !validate()) return;
    setBusy(true);
    try {
      await onNext(sanitized);
    } finally {
      setBusy(false);
    }
  };

  const skip = async () => {
    setBusy(true);
    try {
      await onNext(sanitized);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      className="form"
      onSubmit={(e) => { e.preventDefault(); void submit(); }}
      noValidate
    >
      <h2 className="form__step-title">{step.title}</h2>
      {step.description && <p className="muted">{step.description}</p>}

      {visibleFields.map((f) => (
        <div className="field" key={f.id}>
          <label className="field__label" htmlFor={f.id}>
            {f.label}
            {f.required && <span className="req" aria-hidden> *</span>}
          </label>
          <FieldRenderer
            id={f.id}
            field={f}
            value={getPath(values, f.maps_to ?? f.id)}
            options={f.options_source ? options[f.options_source] ?? [] : f.options ?? []}
            selectedInterests={selectedInterests}
            onChange={(v) => {
              update(f.id, f.maps_to, v);
              onDirty?.();
            }}
          />
          {f.help && <span className="field__hint">{f.help}</span>}
          {f.maps_to === "financial.max_budget_rub" && rubleBudget == null && typeof legacyBudget === "number" && (
            <span className="field__hint">Сохранён лимит {legacyBudget} €. Можно заменить его лимитом в рублях.</span>
          )}
          {errors[f.id] && <span className="field__error">{errors[f.id]}</span>}
        </div>
      ))}

      {busy && <Spinner label={busyLabel} />}
      <div className="form__actions">
        {onBack ? <Button variant="outline" onClick={onBack} disabled={busy}>Назад</Button> : <span />}
        <Button type="submit" disabled={busy}>{busy ? busyLabel : nextLabel}</Button>
        {!hasRequired && nextLabel === "Далее" && (
          <Button variant="text" onClick={() => void skip()} disabled={busy}>
            Пропустить
          </Button>
        )}
      </div>
    </form>
  );
}
