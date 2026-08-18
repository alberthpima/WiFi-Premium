# Faixas de sinal óptico ainda não validadas com o padrão das OLTs Huawei da
# Starman (pendência da spec, seção 11) — ajustar aqui antes de produção.
_FAIXAS_SINAL_OPTICO = (
    (-8.0, "vermelho", "Sinal óptico alto demais — verificar atenuador"),
    (-25.0, "verde", "Sinal óptico OK"),
    (-27.0, "amarelo", "Sinal óptico no limite — monitorar"),
)

# Preencher por modelo de gateway assim que a versão homologada for definida.
VERSOES_HOMOLOGADAS: dict[str, str] = {}

LIMIAR_WIFI_FRACO_DBM = -70


def classificar_sinal_optico(rx_power_dbm: float) -> tuple[str, str]:
    for limite, status, frase in _FAIXAS_SINAL_OPTICO:
        if rx_power_dbm >= limite:
            return status, frase
    return "vermelho", "Sinal óptico ruim — abrir OS de fibra"


def formatar_uptime(segundos: int) -> str:
    dias, resto = divmod(int(segundos), 86400)
    horas, resto = divmod(resto, 3600)
    minutos, _ = divmod(resto, 60)
    partes = []
    if dias:
        partes.append(f"{dias}d")
    if horas or dias:
        partes.append(f"{horas}h")
    partes.append(f"{minutos}min")
    return "ligado há " + " ".join(partes)


def versao_desatualizada(modelo: str, versao_atual: str) -> bool:
    versao_homologada = VERSOES_HOMOLOGADAS.get(modelo)
    if versao_homologada is None:
        return False
    return versao_atual != versao_homologada


def montar_veredito(home_gateway_info: dict, modelo: str | None = None) -> dict:
    pon_info = home_gateway_info.get("pon-info", {})
    rx_power = pon_info.get("receiving-power")
    status_sinal, frase_sinal = (
        classificar_sinal_optico(float(rx_power)) if rx_power is not None else ("cinza", "Sinal óptico indisponível")
    )

    software_version = home_gateway_info.get("software-version")
    up_time = home_gateway_info.get("up-time")

    return {
        "status_sinal": status_sinal,
        "frase_sinal": frase_sinal,
        "rx_power_dbm": rx_power,
        "state": home_gateway_info.get("state"),
        "up_time_formatado": formatar_uptime(up_time) if up_time is not None else None,
        "software_version": software_version,
        "versao_desatualizada": versao_desatualizada(modelo, software_version) if modelo and software_version else False,
    }


def ordenar_por_pior_sinal(dispositivos: list[dict]) -> list[dict]:
    def chave(dispositivo: dict) -> tuple[int, float]:
        interface = (dispositivo.get("connect-interface") or "").upper()
        potencia = dispositivo.get("transmit-power")
        e_cabo = interface.startswith("LAN") or potencia is None
        if e_cabo:
            return (1, 0.0)
        return (0, float(potencia))

    dispositivos_ordenados = sorted(dispositivos, key=chave)
    for dispositivo in dispositivos_ordenados:
        potencia = dispositivo.get("transmit-power")
        dispositivo["sinal_fraco"] = potencia is not None and float(potencia) < LIMIAR_WIFI_FRACO_DBM
    return dispositivos_ordenados
