"""schema inicial

Revision ID: 0001
Revises:
Create Date: 2026-08-18

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    papel_enum = postgresql.ENUM("N1", "N2_NOC", "CAMPO", "ADMIN", name="papel_usuario")
    papel_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "usuarios",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("senha_hash", sa.String(length=255), nullable=False),
        sa.Column("papel", papel_enum, nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_usuarios_email", "usuarios", ["email"])

    op.create_table(
        "auditoria",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("usuario_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("acao", sa.String(length=120), nullable=False),
        sa.Column("gateway_mac", sa.String(length=12), nullable=True),
        sa.Column("customized_id", sa.String(length=256), nullable=True),
        sa.Column("endpoint", sa.String(length=255), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("status_http", sa.Integer(), nullable=False),
        sa.Column("ip_origem", sa.String(length=45), nullable=False),
        sa.Column("erro", sa.Text(), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_auditoria_gateway_mac", "auditoria", ["gateway_mac"])
    op.create_index("ix_auditoria_criado_em", "auditoria", ["criado_em"])

    op.create_table(
        "diagnosticos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("gateway_mac", sa.String(length=12), nullable=False),
        sa.Column("tipo", sa.String(length=60), nullable=False),
        sa.Column("task_id", sa.String(length=120), nullable=False),
        sa.Column("resultado_json", postgresql.JSONB(), nullable=True),
        sa.Column("veredito", sa.String(length=255), nullable=True),
        sa.Column("usuario_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_diagnosticos_gateway_mac", "diagnosticos", ["gateway_mac"])
    op.create_index("ix_diagnosticos_criado_em", "diagnosticos", ["criado_em"])

    op.create_table(
        "speedtests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("gateway_mac", sa.String(length=12), nullable=False),
        sa.Column("task_id", sa.String(length=120), nullable=False),
        sa.Column("download_mbps", sa.Float(), nullable=True),
        sa.Column("upload_mbps", sa.Float(), nullable=True),
        sa.Column("latencia_ms", sa.Float(), nullable=True),
        sa.Column("servidor", sa.String(length=120), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_speedtests_gateway_mac", "speedtests", ["gateway_mac"])
    op.create_index("ix_speedtests_criado_em", "speedtests", ["criado_em"])

    op.create_table(
        "snapshot_gateway",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("gateway_mac", sa.String(length=12), nullable=False),
        sa.Column("customized_id", sa.String(length=256), nullable=True),
        sa.Column("sn", sa.String(length=64), nullable=True),
        sa.Column("modelo", sa.String(length=120), nullable=True),
        sa.Column("firmware", sa.String(length=60), nullable=True),
        sa.Column("estado", sa.String(length=30), nullable=True),
        sa.Column("rx_power", sa.Float(), nullable=True),
        sa.Column("tx_power", sa.Float(), nullable=True),
        sa.Column("temperatura", sa.Float(), nullable=True),
        sa.Column("coletado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_snapshot_gateway_gateway_mac", "snapshot_gateway", ["gateway_mac"])
    op.create_index("ix_snapshot_gateway_customized_id", "snapshot_gateway", ["customized_id"])
    op.create_index("ix_snapshot_gateway_coletado_em", "snapshot_gateway", ["coletado_em"])


def downgrade() -> None:
    op.drop_table("snapshot_gateway")
    op.drop_table("speedtests")
    op.drop_table("diagnosticos")
    op.drop_table("auditoria")
    op.drop_table("usuarios")
    postgresql.ENUM(name="papel_usuario").drop(op.get_bind(), checkfirst=True)
