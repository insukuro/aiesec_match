import { useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../../shared/api/client";
import { api } from "../../shared/api/endpoints";
import { qk } from "../../shared/api/queries";

export function useCreateRecommendations() {
  const qc = useQueryClient();
  const idempotencyKey = useRef<string | null>(null);
  return useMutation({
    mutationFn: async () => {
      idempotencyKey.current ??= crypto.randomUUID();
      const run = await api.createRecommendations(idempotencyKey.current, { mode: "sync", limit_per_programme: 10 });
      if (run.state === "failed") {
        idempotencyKey.current = null;
        throw new Error("Не удалось завершить подбор");
      }
      return run;
    },
    onSuccess: (run) => {
      idempotencyKey.current = null;
      qc.setQueryData(qk.run, run);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status > 0) idempotencyKey.current = null;
    },
  });
}
