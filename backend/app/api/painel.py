from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.api.deps import get_current_user
from app.models.usuario import Papel, Usuario
from app.services.gateway_search import GatewayNaoEncontrado, buscar_mac_por_texto
from app.services.gateway_info import buscar_info_completa
from app.services.nce_client import NCEError

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

_PAPEIS_COM_VALOR_BRUTO = {Papel.N2_NOC, Papel.CAMPO, Papel.ADMIN}


@router.get("/", response_class=HTMLResponse)
async def pagina_busca(request: Request, usuario: Usuario = Depends(get_current_user)):
    return templates.TemplateResponse(request, "busca.html", {"usuario": usuario})


@router.get("/buscar", response_class=HTMLResponse)
async def buscar(request: Request, q: str, usuario: Usuario = Depends(get_current_user)):
    contexto = {"usuario": usuario, "consulta": q}

    if not q.strip():
        contexto["erro"] = "Digite MAC, SN, PPPoE, GPON SN, LOID, código do contrato ou alias."
        return templates.TemplateResponse(request, "_resultado.html", contexto, status_code=400)

    try:
        mac = await buscar_mac_por_texto(q)
        info = await buscar_info_completa(mac)
    except GatewayNaoEncontrado:
        contexto["erro"] = f"Nenhum gateway encontrado para '{q}'."
        return templates.TemplateResponse(request, "_resultado.html", contexto, status_code=404)
    except NCEError:
        contexto["erro"] = "O NCE está indisponível no momento. Tente novamente em instantes."
        return templates.TemplateResponse(request, "_resultado.html", contexto, status_code=503)

    if usuario.papel not in _PAPEIS_COM_VALOR_BRUTO:
        info["veredito"].pop("rx_power_dbm", None)
        info["veredito"].pop("software_version", None)
        for dispositivo in info["dispositivos"]:
            dispositivo.pop("transmit-power", None)

    contexto["info"] = info
    return templates.TemplateResponse(request, "_resultado.html", contexto)
