import type { RecommendationReason } from "../../shared/api/types";

const groupLabels = {
  positive: "Совпало",
  negative: "Что проверить",
  neutral: "Данные для подбора",
};

export function ReasonList({ reasons }: { reasons: RecommendationReason[] }) {
  if (reasons.length === 0) return null;
  if (!reasons.some((reason) => reason.code === "fit_evidence")) {
    return <p className="muted">Подробное объяснение появится при новом подборе.</p>;
  }

  const lead = [
    reasons.find((reason) => reason.polarity === "positive"),
    reasons.find((reason) => reason.polarity === "negative" || reason.code === "cost_unknown"),
  ].filter((reason) => reason != null);
  if (lead.length === 0) {
    const evidence = reasons.find((reason) => reason.code === "fit_evidence");
    if (evidence) lead.push(evidence);
  }
  const details = reasons.filter((reason) => !lead.includes(reason));

  return (
    <section style={{ marginTop: "var(--space-3)", fontSize: "var(--fs-caption)" }} aria-label="Причины рекомендации">
      {lead.map((reason) => (
        <p key={reason.code} style={{ margin: "var(--space-1) 0" }}>
          <strong>{groupLabels[reason.polarity]}</strong> · {reason.text}
        </p>
      ))}
      {details.length > 0 && (
        <details>
          <summary style={{ cursor: "pointer" }}>Подробнее о подборе</summary>
          <ul>
            {details.map((reason) => <li key={reason.code}>{reason.text}</li>)}
          </ul>
        </details>
      )}
    </section>
  );
}
