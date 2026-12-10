import axios, { type AxiosError, type AxiosRequestConfig, isAxiosError } from "axios";

/**
 * Client HTTP unique de l'application.
 * Session Django (cookie HttpOnly) + jeton CSRF : aucun jeton n'est stocké côté navigateur.
 */
export const http = axios.create({
  withCredentials: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

/** URL de connexion CAS qui ramène ensuite l'utilisateur à la page courante. */
export function loginUrl(location: Pick<Location, "pathname" | "search">): string {
  return `/auth/login?next=${encodeURIComponent(`${location.pathname}${location.search}`)}`;
}

/**
 * 401 = non connecté : redirection vers la connexion CAS.
 * 403 = connecté mais non autorisé : l'erreur remonte à l'écran appelant.
 */
export function handleResponseError(error: AxiosError, redirect: (url: string) => void = (url) => window.location.assign(url)): Promise<never> {
  if (error.response?.status === 401) {
    redirect(loginUrl(window.location));
  }
  return Promise.reject(error);
}

http.interceptors.response.use((response) => response, handleResponseError);

/** Point d'entrée utilisé par le client généré par orval. */
export function apiClient<T>(config: AxiosRequestConfig, options?: AxiosRequestConfig): Promise<T> {
  return http.request<T>({ ...config, ...options }).then(({ data }) => data);
}

export type ErrorType<E> = AxiosError<E>;

/** Code HTTP d'une erreur de requête, ou undefined si ce n'est pas une erreur HTTP. */
export function httpStatus(error: unknown): number | undefined {
  return isAxiosError(error) ? error.response?.status : undefined;
}

/** Corps de la réponse d'erreur (ex. ``{detail}`` de DRF), ou undefined. */
export function errorPayload<T>(error: unknown): T | undefined {
  return isAxiosError(error) ? (error.response?.data as T | undefined) : undefined;
}
