import type { OpportunityCard } from "../../shared/api/types";
import { formatDate } from "../../shared/lib/date";

type OpportunityDatesProps = Pick<OpportunityCard, "earliest_start_date" | "latest_end_date">;

export function OpportunityDates({ earliest_start_date, latest_end_date }: OpportunityDatesProps) {
  return (
    <div className="row" style={{ marginTop: "var(--space-2)" }}>
      <span>Самое раннее начало: {formatDate(earliest_start_date) || "не указано"}</span>
      <span>Самое позднее окончание: {formatDate(latest_end_date) || "не указано"}</span>
    </div>
  );
}
