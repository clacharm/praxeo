import { AxiosError, AxiosHeaders, type AxiosRequestConfig } from "axios";

export type RequestConfig = AxiosRequestConfig;

/** Erreur HTTP telle que le client axios la rejette. */
export function httpError(status: number, data: unknown = {}): AxiosError {
  const response = { status, data, statusText: "", headers: {}, config: { headers: new AxiosHeaders() } };
  return new AxiosError("échec", undefined, undefined, undefined, response);
}
