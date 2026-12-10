import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../../features/auth/AuthContext";
import { api } from "../../shared/api/endpoints";
import { qk } from "../../shared/api/queries";
import type { OpportunityCard, ProgrammeKind } from "../../shared/api/types";

export interface RequirementChipsProps {
  programme: ProgrammeKind;
  requirements: OpportunityCard["requirements"];
}

export function RequirementChips({ programme, requirements }: RequirementChipsProps) {
  const { me } = useAuth();
  const { data } = useQuery({
    queryKey: [...qk.requirementMatches, me?.user_id],
    queryFn: api.getRequirementMatches,
    enabled: Boolean(me?.has_profile && requirements.length),
    staleTime: 60_000,
    retry: false,
  });
  const matches = me?.has_profile ? data?.[programme] : undefined;

  if (requirements.length === 0) return null;
  return (
    <div className="ui-chip-group" role="group" aria-label="Требования вакансии" style={{ marginTop: "var(--space-2)" }}>
      {requirements.map((requirement) => {
        const matched = matches?.[requirement.kind]?.includes(requirement.constant_id);
        const title = matched ? "Совпадает с текущей анкетой" :
          requirement.option === "required" ? "Обязательное требование" : undefined;
        return (
          <span
            key={`${requirement.kind}-${requirement.constant_id}`}
            className={`ui-chip ui-chip--requirement${matched ? " ui-chip--on" : ""}`}
            title={title}
          >
            {requirement.name}
          </span>
        );
      })}
    </div>
  );
}
