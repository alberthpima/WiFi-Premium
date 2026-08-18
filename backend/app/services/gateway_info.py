from app.services.nce_client import nce_client
from app.services.veredito import montar_veredito, ordenar_por_pior_sinal

_PREFIXO_HOME_GATEWAY = "huawei-nce-resource-activation-configuration-home-gateway"

# Caminhos e formato de resposta assumidos a partir da referência da spec (seção 12);
# validar contra o NBI Test Tool antes de produção (pendência da seção 11).
_PATH_INFO = f"/restconf/v1/data/{_PREFIXO_HOME_GATEWAY}:home-gateway/home-gateway-info"
_PATH_SUB_DEVICES = f"/restconf/v1/data/{_PREFIXO_HOME_GATEWAY}:home-gateway/sub-devices"
_PATH_SSIDS = f"/restconf/v1/data/{_PREFIXO_HOME_GATEWAY}:home-gateway/ssids"


async def buscar_info_completa(mac: str) -> dict:
    info_resp, ssids_resp, dispositivos_resp = (
        await nce_client.get(_PATH_INFO, mac=mac),
        await nce_client.get(_PATH_SSIDS, mac=mac),
        await nce_client.get(_PATH_SUB_DEVICES, mac=mac, state="Online"),
    )

    home_gateway_info = (info_resp or {}).get("home-gateway-info", {})
    modelo = home_gateway_info.get("model")

    ssids = (ssids_resp or {}).get("ssids", [])
    dispositivos = ordenar_por_pior_sinal((dispositivos_resp or {}).get("sub-devices", []))

    return {
        "mac": mac,
        "modelo": modelo,
        "veredito": montar_veredito(home_gateway_info, modelo=modelo),
        "wifi": ssids,
        "dispositivos": dispositivos,
    }
