from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auditoria import Auditoria


async def registrar_auditoria(
    db: AsyncSession,
    *,
    usuario_id: UUID,
    acao: str,
    endpoint: str,
    status_http: int,
    ip_origem: str,
    gateway_mac: str | None = None,
    customized_id: str | None = None,
    payload: dict | None = None,
    erro: str | None = None,
) -> None:
    db.add(
        Auditoria(
            usuario_id=usuario_id,
            acao=acao,
            gateway_mac=gateway_mac,
            customized_id=customized_id,
            endpoint=endpoint,
            payload=payload,
            status_http=status_http,
            ip_origem=ip_origem,
            erro=erro,
        )
    )
    await db.commit()
