import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SnapshotGateway(Base):
    __tablename__ = "snapshot_gateway"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    gateway_mac: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    customized_id: Mapped[str | None] = mapped_column(String(256), nullable=True, index=True)
    sn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    modelo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    firmware: Mapped[str | None] = mapped_column(String(60), nullable=True)
    estado: Mapped[str | None] = mapped_column(String(30), nullable=True)
    rx_power: Mapped[float | None] = mapped_column(Float, nullable=True)
    tx_power: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperatura: Mapped[float | None] = mapped_column(Float, nullable=True)
    coletado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
