"""Inter-service HTTP client (httpx).

Mirrors golang-commons/httpclient: timeout, error mapping, and automatic
unwrapping of the {"success", "data"} response envelope.
"""

from typing import Any

import httpx

from python_commons import apperror


class ServiceClient:
    """Thin async HTTP client for service-to-service REST calls."""

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        # trust_env=False: ignore HTTP(S)_PROXY/ALL_PROXY env vars — internal
        # service-to-service traffic must not leave through a proxy.
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout, trust_env=False)

    async def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET a JSON endpoint and unwrap the response envelope.

        Raises AppError on non-2xx responses so callers see domain errors
        (404 -> not_found) instead of transport details.
        """
        try:
            resp = await self._client.get(path, params=params)
        except httpx.HTTPError as exc:
            raise apperror.internal(f"call {path}", exc) from exc
        return self._unwrap(resp, path)

    async def post_json(self, path: str, body: Any) -> Any:
        try:
            resp = await self._client.post(path, json=body)
        except httpx.HTTPError as exc:
            raise apperror.internal(f"call {path}", exc) from exc
        return self._unwrap(resp, path)

    @staticmethod
    def _unwrap(resp: httpx.Response, path: str) -> Any:
        try:
            payload = resp.json()
        except ValueError as exc:
            raise apperror.internal(f"decode response from {path}", exc) from exc

        if isinstance(payload, dict) and "success" in payload:
            if payload["success"]:
                return payload.get("data")
            message = payload.get("error", "unknown error")
        else:
            message = f"unexpected response from {path} (status {resp.status_code})"

        if resp.status_code == 404:
            raise apperror.not_found(message)
        if resp.status_code == 400:
            raise apperror.bad_input(message)
        if resp.status_code == 409:
            raise apperror.conflict(message)
        raise apperror.internal(f"call {path} (status {resp.status_code}: {message})")

    async def aclose(self) -> None:
        await self._client.aclose()
