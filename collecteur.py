from classes_communes import Alerte, Equipement, Metrique, EtatEquipement, ImportanceAlerte
from pydantic import BaseModel
from fastapi import FastAPI, Depends, Header, Request, HTTPException
from sqlite import DepotSQLite
from contextlib import asynccontextmanager
from typing import Any
import os, httpx

AUTH_URL = os.getenv("AUTH_SERVICE_URL", "http://auth:8000/auth/verify")
DB_PATH = os.getenv("COLLECTOR_DB_PATH", "./collecteur.db")

class AcquittementRQ(BaseModel):
    utilisateur: str

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = DepotSQLite(chemin_db=DB_PATH)
    app.state.http_client = httpx.AsyncClient(timeout=3.0)
    try:
        yield
    finally:
        await app.state.http_client.aclose()

app = FastAPI(title="Collecteur Supervision", lifespan=lifespan)

async def verifier_jeton(request: Request, authorization: str | None = Header(default=None)) -> dict [str, Any] : 
    if not authorization or not authorization.startswith("Bearer") :
        raise HTTPException(status_code=401, detail="En-tête Authorization Bearer manquant ou mal formé")
    client : httpx.AsyncClient = request.app.state.http_client
    auth_verify_url: str = request.app.state.auth_verify_url

    try :
        reponse = await client.post(auth_verify_url, headers={"Authorization":authorization})
    except httpx.TimeoutException :
        raise HTTPException(status_code=503, detail=
                            "Délai dépassé lors de la vérification auprès du service Auth")
    except httpx.HTTPError :
        raise HTTPException(status_code=503, detail="Service d'authentification indisponible")

    if reponse.status_code != 200 :
        raise HTTPException(status_code=401, detail="Jeton invalide, expiré ou refusé par Auth")

    return reponse.json()