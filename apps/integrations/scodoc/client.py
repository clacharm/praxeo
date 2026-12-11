"""Client de l'API ScoDoc 9, en lecture seule (repris de MonStage GEII, passé à httpx).

Authentification : ``POST {base}/api/tokens`` en Basic Auth renvoie ``{"token": …}``, puis chaque
requête porte ``Authorization: Bearer <jeton>``. Un 401 en cours de route redemande un jeton, une fois.
Les messages d'erreur ne contiennent jamais les identifiants.
"""

from __future__ import annotations

from types import TracebackType
from typing import Any, Self

import httpx

TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class ScoDocError(Exception):
    """ScoDoc injoignable ou réponse inattendue."""


class ScoDocAuthError(ScoDocError):
    """Identifiants refusés par ScoDoc."""


class ScoDocClient:
    def __init__(self, base_url: str, username: str, password: str, *, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self._auth = (username, password)
        self._http = httpx.Client(base_url=self.base_url, timeout=TIMEOUT, transport=transport, follow_redirects=False)
        self._token: str | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def _authenticate(self) -> str:
        try:
            response = self._http.post("/api/tokens", auth=self._auth)
        except httpx.HTTPError as exc:
            raise ScoDocError(f"ScoDoc injoignable ({type(exc).__name__}).") from None
        if response.status_code in (401, 403):
            raise ScoDocAuthError("ScoDoc refuse les identifiants du connecteur.")
        if response.status_code != 200:
            raise ScoDocError(f"Jeton ScoDoc refusé : HTTP {response.status_code}.")
        data = _json(response)
        token = data.get("token") if isinstance(data, dict) else None
        if not token:
            raise ScoDocError("ScoDoc n'a pas renvoyé de jeton.")
        self._token = str(token)
        return self._token

    def _send(self, path: str, params: dict[str, str] | None) -> httpx.Response:
        token = self._token or self._authenticate()
        try:
            return self._http.get(path, params=params, headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as exc:
            raise ScoDocError(f"ScoDoc injoignable ({type(exc).__name__}) sur {path}.") from None

    def get(self, path: str, params: dict[str, str] | None = None) -> Any:
        """GET authentifié ; un 401 redemande un jeton une seule fois."""
        response = self._send(path, params)
        if response.status_code == 401:
            self._token = None
            response = self._send(path, params)
            if response.status_code == 401:
                raise ScoDocAuthError("ScoDoc refuse le jeton du connecteur.")
        if response.status_code != 200:
            raise ScoDocError(f"ScoDoc répond HTTP {response.status_code} sur {path}.")
        return _json(response)

    def current_formsemestres(self, department: str) -> list[dict[str, Any]]:
        """Formsemestres en cours du département (acronyme ScoDoc)."""
        return _list(self.get(f"/api/departement/{department}/formsemestres_courants"), "formsemestres")

    def students(self, formsemestre_id: int, *, long: bool = False) -> list[dict[str, Any]]:
        """Inscrits (``etat=I``) d'un formsemestre. Format court : groupes ; format long : ``adresses[]``."""
        suffix = "/long" if long else ""
        data = self.get(f"/api/formsemestre/{formsemestre_id}/etudiants{suffix}/query", params={"etat": "I"})
        return _list(data, "étudiants")


def _json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        raise ScoDocError("ScoDoc a renvoyé une réponse qui n'est pas du JSON.") from None


def _list(data: Any, what: str) -> list[dict[str, Any]]:
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ScoDocError(f"Réponse ScoDoc inattendue : liste de {what} attendue.")
    return data
