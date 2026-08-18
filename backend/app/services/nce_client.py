import asyncio
import logging
from typing import Any

import httpx

from app.config import settings
from app.redis_client import redis_client

logger = logging.getLogger(__name__)

_REDIS_KEY_TOKEN = "nce:access_session"
_REDIS_KEY_ROARAND = "nce:roa_rand"
_TOKEN_TTL_SECONDS = 1500  # 25 min — o NCE expira a sessão em 30 min
_MAX_TENTATIVAS_503 = 3


class NCEError(Exception):
    """Erro de comunicação com o iMaster NCE-FAN após esgotar as tentativas."""


class NCEClient:
    def __init__(self) -> None:
        self._login_lock = asyncio.Lock()
        self._http = httpx.AsyncClient(
            base_url=settings.nce_base_url,
            verify=settings.nce_verify_ssl,
            timeout=30.0,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _login(self) -> tuple[str, str]:
        response = await self._http.put(
            "/rest/plat/smapp/v1/sessions",
            json={
                "grantType": "password",
                "userName": settings.nce_username,
                "value": settings.nce_password,
            },
        )
        response.raise_for_status()
        data = response.json()
        access_session, roa_rand = data["accessSession"], data["roaRand"]

        await redis_client.set(_REDIS_KEY_TOKEN, access_session, ex=_TOKEN_TTL_SECONDS)
        await redis_client.set(_REDIS_KEY_ROARAND, roa_rand, ex=_TOKEN_TTL_SECONDS)
        return access_session, roa_rand

    async def _token(self) -> tuple[str, str]:
        access_session = await redis_client.get(_REDIS_KEY_TOKEN)
        roa_rand = await redis_client.get(_REDIS_KEY_ROARAND)
        if access_session and roa_rand:
            return access_session, roa_rand

        async with self._login_lock:
            # outra corrotina pode ter renovado o token enquanto esperávamos o lock
            access_session = await redis_client.get(_REDIS_KEY_TOKEN)
            roa_rand = await redis_client.get(_REDIS_KEY_ROARAND)
            if access_session and roa_rand:
                return access_session, roa_rand
            return await self._login()

    async def _invalidar_token(self) -> None:
        await redis_client.delete(_REDIS_KEY_TOKEN, _REDIS_KEY_ROARAND)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
        _permitir_relogin: bool = True,
        _tentativa_503: int = 0,
    ) -> Any:
        access_session, roa_rand = await self._token()
        headers = {"X-Auth-Token": access_session}
        if method.upper() != "GET":
            headers["roarand"] = roa_rand

        response = await self._http.request(method, path, headers=headers, json=json, params=params)

        if response.status_code in (302, 401) and _permitir_relogin:
            logger.warning("Token do NCE inválido (%s) em %s, refazendo login", response.status_code, path)
            await self._invalidar_token()
            return await self._request(
                method, path, json=json, params=params, _permitir_relogin=False, _tentativa_503=_tentativa_503
            )

        if response.status_code == 503:
            if _tentativa_503 >= _MAX_TENTATIVAS_503:
                raise NCEError(f"NCE indisponível (503) após {_tentativa_503} tentativas: {path}")
            espera = 2**_tentativa_503
            logger.warning("NCE 503 em %s, nova tentativa em %ss", path, espera)
            await asyncio.sleep(espera)
            return await self._request(
                method,
                path,
                json=json,
                params=params,
                _permitir_relogin=_permitir_relogin,
                _tentativa_503=_tentativa_503 + 1,
            )

        response.raise_for_status()
        if not response.content:
            return None
        return response.json()

    async def get(self, path: str, **params: Any) -> Any:
        return await self._request("GET", path, params=params or None)

    async def rpc(self, path: str, body: dict) -> Any:
        return await self._request("POST", path, json=body)


nce_client = NCEClient()
