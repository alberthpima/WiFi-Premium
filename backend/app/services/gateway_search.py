import re

from app.services.nce_client import nce_client

_ENDPOINT_MAPPING = (
    "/restconf/v1/operations/"
    "huawei-nce-resource-activation-configuration-home-gateway:batch-query-gateway-id-mapping"
)

_MAC_REGEX = re.compile(r"^[0-9A-F]{12}$")
_TODOS_OS_TIPOS = ("MAC", "SN", "PPPOE", "GPON_SN", "LOID", "CUSTOMIZED_ID", "ALIAS")


class GatewayNaoEncontrado(Exception):
    pass


def normalizar_mac(texto: str) -> str | None:
    candidato = re.sub(r"[:\-.]", "", texto).upper()
    return candidato if _MAC_REGEX.match(candidato) else None


def detectar_tipo(texto: str) -> tuple[str, str]:
    """Retorna (gateway-id-type mais provável, gateway-id normalizado)."""
    mac = normalizar_mac(texto)
    if mac:
        return "MAC", mac
    if len(texto) == 16 and texto.isalnum():
        return "SN", texto
    if "@" in texto:
        return "PPPOE", texto
    if texto.upper().startswith("48575443"):
        return "GPON_SN", texto
    if texto.isdigit():
        return "CUSTOMIZED_ID", texto
    return "ALIAS", texto


async def _consultar_mapeamento(gateway_id_type: str, gateway_id: str) -> str | None:
    resposta = await nce_client.rpc(
        _ENDPOINT_MAPPING,
        {"input": {"gateway-id-type": gateway_id_type, "gateway-id-list": [{"gateway-id": gateway_id}]}},
    )
    # Formato de resposta assumido pela convenção batch-* do NBI Huawei; validar
    # contra o NBI Test Tool antes de ir para produção (ver pendência na spec).
    itens = (resposta or {}).get("output", {}).get("gateway-id-mapping-list", [])
    for item in itens:
        mac = item.get("mac")
        if mac:
            return mac
    return None


async def buscar_mac_por_texto(texto: str) -> str:
    """Detecta o formato digitado e resolve para o MAC do gateway, com fallback em cascata."""
    texto = texto.strip()
    tipo_principal, gateway_id = detectar_tipo(texto)

    ordem_tentativas = [tipo_principal] + [t for t in _TODOS_OS_TIPOS if t != tipo_principal]
    for tipo in ordem_tentativas:
        mac = await _consultar_mapeamento(tipo, gateway_id if tipo != "MAC" else (normalizar_mac(texto) or texto))
        if mac:
            return mac

    raise GatewayNaoEncontrado(f"Nenhum gateway encontrado para '{texto}'")
