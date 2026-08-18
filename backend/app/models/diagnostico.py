import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Diagnostico(Base):
    __tablename__ = "diagnosticos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    gateway_mac: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    task_id: Mapped[str] = mapped_column(String(120), nullable=False)
    resultado_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    veredito: Mapped[str | None] = mapped_column(String(255), nullable=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("usuarios.id"), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
