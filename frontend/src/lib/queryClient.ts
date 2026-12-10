import { QueryClient } from "@tanstack/react-query";
import { httpStatus } from "./http";

const FIVE_MINUTES = 5 * 60 * 1000;

/** Pas de nouvelle tentative sur 401 / 403 / 404 : l'erreur ne disparaîtra pas en réessayant. */
function shouldRetry(failureCount: number, error: unknown): boolean {
  if ([401, 403, 404].includes(httpStatus(error) ?? 0)) {
    return false;
  }
  return failureCount < 1;
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: FIVE_MINUTES, retry: shouldRetry },
    },
  });
}
