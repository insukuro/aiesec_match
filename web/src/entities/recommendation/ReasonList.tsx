import type { RecommendationReason } from "../../shared/api/types";
import { pluralRu } from "../../shared/lib/format";

const groups = [
  { polarity: "positive", label: "Совпало", marker: "+" },
  { polarity: "neutral", label: "Нейтрально", marker: "•" },
  { polarity: "negative", label: "Что проверить", marker: "−" },
] as const;

export function ReasonList({ reasons }: { reasons: RecommendationReason[] }) {
  if (reasons.length === 0) return null;
  if (!reasons.some((reason) => reason.code === "fit_evidence")) {
    return <p className="muted">Подробное объяснение появится при новом подборе.</p>;
  }

  const count = reasons.length;
  const countLabel = pluralRu(count, ["пояснение", "пояснения", "пояснений"]);

  return (
    <details className="rec-reasons">
      <summary className="rec-reasons__summary">
        <span>Подробнее о подборе</span>
        <span className="rec-reasons__count">{count} {countLabel}</span>
      </summary>
      <div className="rec-reasons__groups">
        {groups.map(({ polarity, label, marker }) => {
          const ordered = reasons
            .filter((reason) => reason.polarity === polarity)
            .sort((a, b) => b.weight - a.weight);
          if (ordered.length === 0) return null;

          return (
            <section key={polarity} className="rec-reasons__group" data-polarity={polarity} aria-label={label}>
              <h4>{label}</h4>
              <ul role="list">
                {ordered.map((reason) => (
                  <li key={reason.code}>
                    <span className="rec-reasons__marker" aria-hidden="true">{marker}</span>
                    <span>{reason.text}</span>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </details>
  );
}
