import { useMutation, useQueryClient } from "@tanstack/react-query";

/** Une modification du PAÉ final : à la réussite, tout ce qui en dépend est rechargé. */
export function useFinalAction<T>(fn: (vars: T) => Promise<unknown>, onSuccess?: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: async () => {
      await queryClient.invalidateQueries();
      onSuccess?.();
    },
  });
}
