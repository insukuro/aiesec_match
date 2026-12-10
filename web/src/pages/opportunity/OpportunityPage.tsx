import { useEffect, useRef } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../shared/api/endpoints";
import { qk } from "../../shared/api/queries";
import { RequirementChips } from "../../entities/opportunity/RequirementChips";
import { CapacityBadge } from "../../entities/opportunity/CapacityBadge";
import { CostLabel } from "../../entities/opportunity/CostLabel";
import { ProgrammeBadge } from "../../entities/opportunity/ProgrammeBadge";
import { Spinner } from "../../shared/ui/Spinner";
import { ErrorBanner } from "../../shared/ui/ErrorBanner";
import { Button } from "../../shared/ui/Button";
import { formatDate } from "../../shared/lib/date";
import { useSendFeedback } from "../../features/feedback/useSendFeedback";
import { useAuth } from "../../features/auth/AuthContext";

const AIESEC_SLUG: Record<string, string> = {
  talent: "global-talent",
  teacher: "global-teacher",
  volunteer: "global-volunteer",
};

export function OpportunityPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const { isAuthenticated } = useAuth();
  const { mutate: sendFeedback, isPending: feedbackPending } = useSendFeedback();
  const openedId = useRef<number | null>(null);
  const oppId = Number(id);
  const q = useQuery({
    queryKey: qk.opportunity(oppId),
    queryFn: () => api.getOpportunity(oppId),
    retry: 0,
  });
  useEffect(() => { if (q.data) document.title = `${q.data.title} — AIESEC Match`; }, [q.data]);
  useEffect(() => {
    if (!isAuthenticated || !q.data || openedId.current === q.data.opportunity_id) return;
    openedId.current = q.data.opportunity_id;
    sendFeedback({ opportunity_id: q.data.opportunity_id, signal: "opened" });
  }, [isAuthenticated, q.data, sendFeedback]);

  if (q.isLoading) return <main className="page"><Spinner /></main>;
  if (q.error) return <main className="page"><ErrorBanner error={q.error} onRetry={() => q.refetch()} /></main>;
  if (!q.data) return null;
  const o = q.data;

  const onApply = () => {
    if (!isAuthenticated) {
      nav(`/login?next=${encodeURIComponent(`/opportunity/${oppId}`)}`);
      return;
    }
    const slug = AIESEC_SLUG[o.programme.kind] ?? "global-talent";
    window.open(`https://aiesec.org/opportunity/${slug}/${o.opportunity_id}`, "_blank", "noopener");
    sendFeedback({ opportunity_id: o.opportunity_id, signal: "applied" });
  };

  return (
    <main className="page">
      <Button variant="text" onClick={() => nav(-1)}>← Назад</Button>
      <h1 className="page__title">{o.title}</h1>
      <div className="row">
        <ProgrammeBadge kind={o.programme.kind} />
        <span className="muted">{o.place.country_name} · {o.place.lc_name}</span>
      </div>
      {o.organisation_name && <p className="muted">{o.organisation_name}</p>}

      <div className="row section">
        <CostLabel cost={o.cost} />
        {o.duration_weeks != null && <span>{o.duration_weeks} нед.</span>}
        <CapacityBadge capacity={o.capacity} />
      </div>

      <RequirementChips programme={o.programme.kind} requirements={o.requirements} />

      <section className="section">
        <h2 className="section__title">Даты</h2>
        <ul className="muted">
          <li>Открыта: {formatDate(o.date_opened) || "не указано"}</li>
          <li>Заявки до: {formatDate(o.applications_close_date) || "не указано"}</li>
          <li>Самое раннее начало: {formatDate(o.earliest_start_date) || "не указано"}</li>
          <li>Самое позднее окончание: {formatDate(o.latest_end_date) || "не указано"}</li>
        </ul>
      </section>

      {o.family.siblings_count > 0 && (
        <p className="muted">Ещё {o.family.siblings_count} похожих проектов</p>
      )}

      <Button size="lg" block onClick={onApply} disabled={!o.is_open || (isAuthenticated && feedbackPending)}>
        {!o.is_open
          ? "Набор закрыт"
          : !isAuthenticated
            ? "Войдите, чтобы откликнуться"
            : feedbackPending ? "Отправляем…" : "Откликнуться"}
      </Button>
    </main>
  );
}
