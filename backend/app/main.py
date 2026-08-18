from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, painel
from app.api.deps import NaoAutenticado
from app.services.nce_client import nce_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await nce_client.aclose()


app = FastAPI(title="Painel Premium Wi-Fi", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.exception_handler(NaoAutenticado)
async def redirecionar_para_login(request: Request, exc: NaoAutenticado):
    return RedirectResponse("/login", status_code=303)


app.include_router(auth.router)
app.include_router(painel.router)


@app.get("/saude")
async def saude():
    return {"status": "ok"}
