import { useState } from "react";
import type { FormField, FormOption } from "../../shared/api/types";
import { ChipGroup } from "../../shared/ui/ChipGroup";
import { Segmented } from "../../shared/ui/Segmented";
import { Select } from "../../shared/ui/Select";
import { Toggle } from "../../shared/ui/Toggle";
import { NumberStepper } from "../../shared/ui/NumberStepper";
import { DateField } from "../../shared/ui/DateField";
import { TextArea } from "../../shared/ui/TextArea";
import { TextField } from "../../shared/ui/TextField";
import { ProgrammeCards } from "./ProgrammeCards";
import { maxBirthDate, minBirthDate, validateAge } from "../../shared/lib/age";

export interface FieldRendererProps {
  id: string;
  field: FormField;
  value: unknown;
  options: FormOption[];
  selectedInterests?: ReadonlySet<string>;
  onChange: (v: unknown) => void;
}

function selectedOptions(value: string[], options: FormOption[]): FormOption[] {
  const byCode = new Map(options.map((option) => [option.code, option]));
  return value.map((code) => byCode.get(code) ?? { code, label: `${code} (ранее выбрано)` });
}

function SearchChips({ id, options, value, selectedInterests, onChange }: {
  id: string;
  options: FormOption[];
  value: string[];
  selectedInterests?: ReadonlySet<string>;
  onChange: (values: string[]) => void;
}) {
  const [query, setQuery] = useState("");
  const search = query.trim().toLowerCase();
  const matching = options.filter((option) =>
    !value.includes(option.code) && option.label.toLowerCase().includes(search),
  );
  const suggested = search || !selectedInterests?.size ? [] : options.filter((option) =>
    option.related_interests?.some((code) => selectedInterests.has(code)),
  ).slice(0, 12);
  const suggestedCodes = new Set(suggested.map((option) => option.code));
  const otherOptions = matching.filter((option) => !suggestedCodes.has(option.code)).slice(0, 12);
  const shownOptions = [
    ...selectedOptions(value, options).filter((option) => !suggestedCodes.has(option.code)),
    ...otherOptions,
  ];

  return (
    <div className="stack">
      <TextField id={id} type="search" value={query} onChange={setQuery} placeholder="Введите название" />
      {suggested.length > 0 && (
        <div role="group" aria-labelledby={`${id}-suggestions`}>
          <span id={`${id}-suggestions`} className="field__hint">Навыки по вашим интересам</span>
          <ChipGroup options={suggested} value={value} onChange={onChange} />
        </div>
      )}
      {shownOptions.length > 0 && <ChipGroup options={shownOptions} value={value} onChange={onChange} />}
      {search && matching.length === 0 && <span className="muted">Совпадений нет</span>}
    </div>
  );
}

export function FieldRenderer({ id, field, value, options, selectedInterests, onChange }: FieldRendererProps) {
  const widget = field.ui?.widget;

  switch (field.kind) {
    case "boolean":
      if (widget === "segmented") {
        return <Segmented
          options={[
            { code: "yes", label: "Да" },
            { code: "no", label: "Нет" },
            { code: "unsure", label: "Пока не знаю" },
          ]}
          value={value === true ? "yes" : value === false ? "no" : "unsure"}
          onChange={(choice) => onChange(choice === "yes" ? true : choice === "no" ? false : null)}
        />;
      }
      return <Toggle value={Boolean(value)} onChange={onChange} />;

    case "date": {
      const isBirth = field.maps_to === "birth_date" || field.id === "birth_date";
      if (isBirth) {
        return (
          <>
            <DateField
              value={value ? String(value) : null}
              onChange={onChange}
              min={minBirthDate()}
              max={maxBirthDate()}
            />
            {value ? validateAge(String(value)) && (
              <span className="field__error">{validateAge(String(value))}</span>
            ) : null}
          </>
        );
      }
      return (
        <DateField
          value={value ? String(value) : null}
          onChange={onChange}
          max={new Date().toISOString().slice(0, 10)}
        />
      );
    }

    case "number":
      return widget === "stepper" ? (
        <NumberStepper
          value={typeof value === "number" ? value : undefined}
          min={field.validation?.min ?? 0}
          max={field.validation?.max ?? 100}
          onChange={onChange}
        />
      ) : (
        <TextField
          id={id}
          type="number"
          value={value == null ? null : String(value)}
          onChange={(v) => onChange(v === "" ? null : Number(v))}
          min={field.validation?.min}
          max={field.validation?.max}
        />
      );

    case "text":
      return (
        <TextField
          id={id}
          value={value == null ? null : String(value)}
          onChange={(v) => onChange(v)}
          maxLength={field.validation?.max_length}
        />
      );

    case "textarea":
      return (
        <TextArea
          value={String(value ?? "")}
          maxLength={field.validation?.max_length ?? 2000}
          onChange={onChange}
        />
      );

    case "single":
      if (widget === "segmented") {
        return (
          <Segmented
            options={options}
            value={value == null ? null : String(value)}
            onChange={onChange}
          />
        );
      }
      if (widget === "select") {
        return (
          <Select
            id={id}
            options={options}
            value={value == null ? null : String(value)}
            onChange={onChange}
          />
        );
      }
      return (
        <ChipGroup
          options={options}
          value={value ? [String(value)] : []}
          multi={false}
          onChange={(arr) => onChange(arr[0] ?? null)}
        />
      );

    case "multi": {
      const selected = Array.isArray(value) ? value.map(String) : [];
      if (widget === "cards") {
        return (
          <ProgrammeCards
            options={options}
            value={selected}
            onChange={(arr: unknown) => onChange(arr)}
          />
        );
      }
      if (widget === "search_chips") {
        return (
          <SearchChips
            id={id}
            options={options}
            value={selected}
            selectedInterests={selectedInterests}
            onChange={onChange}
          />
        );
      }
      const missing = selectedOptions(selected, options).filter((option) =>
        !options.some((current) => current.code === option.code),
      );
      return (
        <ChipGroup
          options={[...missing, ...options]}
          value={selected}
          onChange={(arr) => onChange(arr)}
        />
      );
    }
  }
}
