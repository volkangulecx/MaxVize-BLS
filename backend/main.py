"""
BLS Bot Backend — FastAPI (REST + WebSocket).
Railway'de çalışır; Vercel'deki panel buraya bağlanır.
"""
import os
import asyncio

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager

from config import settings
from utils.logger import logger
from loghub import hub, HubLogHandler
import database as db
from manager import manager
import auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    hub.set_loop(asyncio.get_running_loop())
    logger.addHandler(HubLogHandler(hub))  # tüm loglar WebSocket'e aksın
    logger.info("Backend başlatıldı.")
    if not settings.PANEL_PASSWORD:
        logger.warning("PANEL_PASSWORD tanımlı değil! Panel girişi devre dışı.")
    yield
    manager.stop_all()


app = FastAPI(title="BLS Bot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- Modeller ----------------

class LoginBody(BaseModel):
    password: str


class ProfileBody(BaseModel):
    # Esnek tutuldu; BLS form alanlarının hepsi opsiyonel
    name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    birth_date: str | None = None
    passport_no: str | None = None
    ppt_issue_date: str | None = None
    ppt_expiry_date: str | None = None
    ppt_issue_place: str | None = None
    passport_type: str | None = None
    visa_category: str | None = None
    visa_type: str | None = None
    target_city: str | None = None
    active: bool | None = True


class SettingsBody(BaseModel):
    check_interval_seconds: int | None = None
    target_city: str | None = None
    auto_book: bool | None = None
    max_retries: int | None = None


class BotActionBody(BaseModel):
    profile_id: str | None = None  # boşsa tüm aktif profiller


# ---------------- Auth ----------------

@app.post("/api/login")
def login(body: LoginBody):
    if not auth.verify_password(body.password):
        raise HTTPException(status_code=401, detail="Hatalı şifre")
    return {"token": auth.create_token()}


# ---------------- Profiller ----------------

@app.get("/api/profiles", dependencies=[Depends(auth.require_auth)])
def list_profiles():
    return db.get_all_profiles()


@app.post("/api/profiles", dependencies=[Depends(auth.require_auth)])
def create_profile(body: ProfileBody):
    return db.add_profile(body.model_dump(exclude_none=True))


@app.put("/api/profiles/{profile_id}", dependencies=[Depends(auth.require_auth)])
def edit_profile(profile_id: str, body: ProfileBody):
    existing = db.get_profile(profile_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Profil bulunamadı")
    merged = {**existing, **body.model_dump(exclude_none=True)}
    db.update_profile(profile_id, merged)
    return db.get_profile(profile_id)


@app.delete("/api/profiles/{profile_id}", dependencies=[Depends(auth.require_auth)])
def remove_profile(profile_id: str):
    db.delete_profile(profile_id)
    return {"ok": True}


@app.post("/api/profiles/{profile_id}/toggle", dependencies=[Depends(auth.require_auth)])
def toggle(profile_id: str):
    active = db.toggle_profile(profile_id)
    if active is None:
        raise HTTPException(status_code=404, detail="Profil bulunamadı")
    return {"active": active}


@app.post("/api/profiles/{profile_id}/photo", dependencies=[Depends(auth.require_auth)])
async def upload_photo(profile_id: str, file: UploadFile = File(...)):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profil bulunamadı")
    os.makedirs("data/photos", exist_ok=True)
    ext = os.path.splitext(file.filename or "")[1] or ".jpg"
    path = os.path.join("data/photos", f"{profile_id}{ext}")
    with open(path, "wb") as f:
        f.write(await file.read())
    profile["photo_path"] = os.path.abspath(path)
    db.update_profile(profile_id, profile)
    return {"photo_path": path}


# ---------------- Ayarlar ----------------

@app.get("/api/settings", dependencies=[Depends(auth.require_auth)])
def get_settings():
    s = db.get_all_settings()
    # Proxy/CapSolver durumunu (gizli değerleri sızdırmadan) bildir
    s["_proxy_configured"] = bool(settings.proxy_url())
    s["_capsolver_configured"] = bool(settings.CAPSOLVER_API_KEY)
    return s


@app.put("/api/settings", dependencies=[Depends(auth.require_auth)])
def update_settings(body: SettingsBody):
    for k, v in body.model_dump(exclude_none=True).items():
        db.set_setting(k, "true" if v is True else "false" if v is False else v)
    return db.get_all_settings()


# ---------------- Bot kontrol ----------------

@app.post("/api/bot/start", dependencies=[Depends(auth.require_auth)])
def bot_start(body: BotActionBody):
    if body.profile_id:
        ok, msg = manager.start_profile(body.profile_id)
        return {"ok": ok, "message": msg}
    count = manager.start_all()
    return {"ok": True, "message": f"{count} profil başlatıldı"}


@app.post("/api/bot/stop", dependencies=[Depends(auth.require_auth)])
def bot_stop(body: BotActionBody):
    if body.profile_id:
        ok, msg = manager.stop_profile(body.profile_id)
        return {"ok": ok, "message": msg}
    count = manager.stop_all()
    return {"ok": True, "message": f"{count} profil durduruldu"}


@app.get("/api/status", dependencies=[Depends(auth.require_auth)])
def status():
    return {"sessions": manager.status(), "any_running": manager.any_running}


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------- WebSocket: canlı log akışı ----------------

@app.websocket("/ws/logs")
async def ws_logs(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    if not auth.verify_ws_token(token):
        await websocket.close(code=4401)
        return

    await websocket.accept()
    queue = hub.subscribe()
    try:
        # Önce geçmişi gönder
        for event in hub.history():
            await websocket.send_json(event)
        # Sonra canlı akış
        while True:
            event = await queue.get()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug(f"WS hatası: {e}")
    finally:
        hub.unsubscribe(queue)


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
