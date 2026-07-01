"""
Basit panel kimlik doğrulama — tek şifre + JWT token.
Panel internette açık olduğundan bu katman zorunlu.
"""
import time
import hmac
import hashlib

import jwt
from fastapi import Header, HTTPException, Query

from config import settings


def verify_password(password: str) -> bool:
    """Panel şifresini sabit zamanlı karşılaştırma ile doğrula."""
    if not settings.PANEL_PASSWORD:
        # Şifre tanımlanmamışsa güvenlik için girişi reddet
        return False
    return hmac.compare_digest(password.encode(), settings.PANEL_PASSWORD.encode())


def create_token() -> str:
    payload = {
        "sub": "panel-user",
        "iat": int(time.time()),
        "exp": int(time.time()) + settings.JWT_EXPIRE_HOURS * 3600,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def _decode(token: str):
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def require_auth(authorization: str = Header(default="")):
    """REST endpoint'leri için Bearer token doğrulama (FastAPI dependency)."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Yetkilendirme gerekli")
    token = authorization.split(" ", 1)[1]
    if _decode(token) is None:
        raise HTTPException(status_code=401, detail="Geçersiz veya süresi dolmuş token")
    return True


def verify_ws_token(token: str = Query(default="")) -> bool:
    """WebSocket için token doğrulama (header gönderilemediğinden query param)."""
    return _decode(token) is not None
