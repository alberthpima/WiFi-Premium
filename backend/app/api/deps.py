from uuid import UUID

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decodificar_access_token
from app.database import get_db
from app.models.usuario import Usuario


class NaoAutenticado(Exception):
    """Sessão ausente, expirada ou inválida — tratado globalmente como redirect para /login."""


async def get_current_user(
    access_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> Usuario:
    if not access_token:
        raise NaoAutenticado()

    payload = decodificar_access_token(access_token)
    if payload is None:
        raise NaoAutenticado()

    usuario = await db.get(Usuario, UUID(payload["sub"]))
    if usuario is None or not usuario.ativo:
        raise NaoAutenticado()

    return usuario


def ip_do_cliente(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"
