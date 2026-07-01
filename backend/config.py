"""
Backend yapılandırması — tüm gizli değerler environment variable'lardan okunur.
Railway'de bu değişkenler dashboard'dan girilir; lokalde .env dosyasından.
"""
import os

try:
    # Lokal geliştirmede .env yükle (Railway'de gerek yok ama zararsız)
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


def _get_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on", "evet")


class Settings:
    # --- Panel güvenliği ---
    # Panele giriş şifresi (web panelden bu şifreyle login olunur)
    PANEL_PASSWORD = os.getenv("PANEL_PASSWORD", "")
    # JWT imzalama anahtarı — uzun rastgele bir değer ver
    JWT_SECRET = os.getenv("JWT_SECRET", "change-me-please-use-a-long-random-string")
    JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "12"))

    # --- CapSolver ---
    CAPSOLVER_API_KEY = os.getenv("CAPSOLVER_API_KEY", "")

    # --- IPRoyal Proxy (sticky session, host:port:user:pass) ---
    PROXY_HOST = os.getenv("PROXY_HOST", "")
    PROXY_PORT = os.getenv("PROXY_PORT", "")
    PROXY_USER = os.getenv("PROXY_USER", "")
    PROXY_PASS = os.getenv("PROXY_PASS", "")
    PROXY_ENABLED = _get_bool("PROXY_ENABLED", True)

    # --- Tarayıcı ---
    # Sunucuda gerçek (headless olmayan) Chrome'u sanal ekranda çalıştırmak
    # tespit riskini düşürür. USE_VIRTUAL_DISPLAY=true ise pyvirtualdisplay kullanılır.
    USE_VIRTUAL_DISPLAY = _get_bool("USE_VIRTUAL_DISPLAY", True)
    HEADLESS = _get_bool("HEADLESS", False)
    # CapSolver tarayıcı extension yolu (boşsa sadece API yöntemi kullanılır)
    CAPSOLVER_EXTENSION_PATH = os.getenv("CAPSOLVER_EXTENSION_PATH", "")
    # Yüklü Chrome ana sürümü (örn. 149). Boşsa uc otomatik algılar — ama
    # otomatik algılama yanlış sürücü indirirse buraya elle yaz.
    _cvm = os.getenv("CHROME_VERSION_MAIN", "").strip()
    CHROME_VERSION_MAIN = int(_cvm) if _cvm.isdigit() else None

    # --- Bot davranışı (varsayılanlar; DB'deki ayarlar bunları ezebilir) ---
    CHECK_INTERVAL_SECONDS = int(os.getenv("CHECK_INTERVAL_SECONDS", "15"))
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

    # --- CORS: Vercel frontend domain'i ---
    # Virgülle ayrılmış izinli origin listesi. "*" tüm origin'lere izin verir (önerilmez).
    ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*")

    # --- Veritabanı ---
    DB_PATH = os.getenv("DB_PATH", "data/blsbot.db")

    @classmethod
    def proxy_url(cls):
        """selenium-wire için http://user:pass@host:port formatında proxy URL'i döndürür."""
        if not (cls.PROXY_ENABLED and cls.PROXY_HOST and cls.PROXY_PORT):
            return None
        if cls.PROXY_USER and cls.PROXY_PASS:
            return f"http://{cls.PROXY_USER}:{cls.PROXY_PASS}@{cls.PROXY_HOST}:{cls.PROXY_PORT}"
        return f"http://{cls.PROXY_HOST}:{cls.PROXY_PORT}"

    @classmethod
    def allowed_origins_list(cls):
        if cls.ALLOWED_ORIGINS.strip() == "*":
            return ["*"]
        return [o.strip() for o in cls.ALLOWED_ORIGINS.split(",") if o.strip()]


settings = Settings()
