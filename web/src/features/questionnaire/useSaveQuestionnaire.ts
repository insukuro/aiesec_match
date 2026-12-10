import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "../../app/routes";
import { api } from "../../shared/api/endpoints";
import { qk } from "../../shared/api/queries";
import { errorMessage } from "../../shared/lib/errors";
import { useToast } from "../../shared/ui/Toast";
import { useAuth } from "../auth/AuthContext";
import { useCreateRecommendations } from "../recommendations/useCreateRecommendations";

export function useSaveQuestionnaire() {
  const nav = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();
  const { me, setMe } = useAuth();
  const matching = useCreateRecommendations();
  const save = useMutation({
    mutationFn: ({ body, ifMatch }: { body: unknown; ifMatch?: string }) => api.putProfile(body, ifMatch),
    onSuccess: (profile) => {
      qc.setQueryData(qk.profile, profile);
      void qc.invalidateQueries({ queryKey: qk.requirementMatches });
      void qc.invalidateQueries({ queryKey: qk.profileVersions });
      if (me) setMe({ ...me, has_profile: true, profile_version: profile.profile_version });
    },
  });

  const matchAfterSave = async () => {
    try {
      await matching.mutateAsync();
    } catch (error) {
      toast.show(`Анкета сохранена. ${errorMessage(error)}`, "error");
    }
    nav(ROUTES.results, { replace: true });
  };

  return { save, matchAfterSave, isMatching: matching.isPending };
}
