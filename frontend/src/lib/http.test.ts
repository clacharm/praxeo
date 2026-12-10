import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it, vi } from "vitest";

import { handleResponseError, http, httpStatus, loginUrl } from "./http";

function errorWithStatus(status: number): AxiosError {
  const config = { headers: new AxiosHeaders() };
  return new AxiosError("échec", undefined, config, undefined, {
    status,
    statusText: "",
    headers: {},
    config,
    data: null,
  });
}

describe("client HTTP", () => {
  it("test_http_redirige_sur_401", async () => {
    window.history.pushState({}, "", "/pae/concevoir?onglet=preuves");
    const redirect = vi.fn();
    await expect(handleResponseError(errorWithStatus(401), redirect)).rejects.toBeInstanceOf(AxiosError);
    expect(redirect).toHaveBeenCalledWith("/auth/login?next=%2Fpae%2Fconcevoir%3Fonglet%3Dpreuves");
  });

  it("test_http_ne_redirige_pas_sur_403", async () => {
    const redirect = vi.fn();
    await expect(handleResponseError(errorWithStatus(403), redirect)).rejects.toBeInstanceOf(AxiosError);
    expect(redirect).not.toHaveBeenCalled();
  });

  it("test_login_url_encode_next", () => {
    expect(loginUrl({ pathname: "/a b", search: "?x=1&y=2" })).toBe("/auth/login?next=%2Fa%20b%3Fx%3D1%26y%3D2");
  });

  it("test_http_session_et_csrf", () => {
    expect(http.defaults.withCredentials).toBe(true);
    expect(http.defaults.xsrfCookieName).toBe("csrftoken");
    expect(http.defaults.xsrfHeaderName).toBe("X-CSRFToken");
  });
});

describe("httpStatus", () => {
  it("test_http_status_extrait_le_code", () => {
    expect(httpStatus(errorWithStatus(404))).toBe(404);
    expect(httpStatus(new Error("autre"))).toBeUndefined();
  });
});
