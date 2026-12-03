import type { OpportunityCard } from "../../shared/api/types";
import { formatDate } from "../../shared/lib/date";
import { formatMoney } from "../../shared/lib/format";

export function CostLabel({ cost }: { cost: OpportunityCard["cost"] }) {
  if (!cost) return null;
  const rateDate = formatDate(cost.fx_date);
  return (
    <span title={rateDate ? `Расчёт по курсу Банка России на ${rateDate}` : undefined}>
      Взнос {rateDate && "≈ "}{formatMoney(cost.amount, cost.currency)}
    </span>
  );
}
