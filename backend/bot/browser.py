"""
Anti-detection tarayıcı — sunucu sürümü.

Proxy yöntemi: selenium-wire YERİNE dinamik bir MV3 "proxy-auth" Chrome
extension'ı üretilir. Bu yöntem:
  - TLS trafiğine dokunmaz (selenium-wire mitm'in aksine — BLS sahte sertifika
    görmez), daha az tespit riski,
  - şifreli (user:pass) IPRoyal proxy'sini sorunsuz yönetir,
  - daha hafif ve güvenilirdir.

Ayrıca pyvirtualdisplay (Xvfb) ile sunucuda headless-olmayan Chrome.
"""
import os
import json
import random
import time

import undetected_chromedriver as uc

from config import settings
from utils.logger import logger

COOKIES_DIR = "data/cookies"
PROXY_EXT_DIR = "data/proxy_ext"

_virtual_display = None


def _start_virtual_display():
    """Sunucuda Xvfb sanal ekranı başlat (yalnızca bir kez)."""
    global _virtual_display
    if _virtual_display is not None or not settings.USE_VIRTUAL_DISPLAY:
        return
    try:
        from pyvirtualdisplay import Display
        _virtual_display = Display(visible=0, size=(1400, 950))
        _virtual_display.start()
        logger.info("Sanal ekran (Xvfb) başlatıldı.")
    except Exception as e:
        logger.warning(f"Sanal ekran başlatılamadı ({e}); headless'e düşülüyor.")


def _build_proxy_extension(host, port, user, password):
    """Şifreli proxy için MV3 auth extension'ı üret, klasör yolunu döndür."""
    os.makedirs(PROXY_EXT_DIR, exist_ok=True)

    manifest = {
        "name": "Proxy Auth",
        "version": "1.0.0",
        "manifest_version": 3,
        "permissions": ["proxy", "webRequest", "webRequestAuthProvider", "storage"],
        "host_permissions": ["<all_urls>"],
        "background": {"service_worker": "background.js"},
        "minimum_chrome_version": "108",
    }

    background = f"""
const config = {{
  mode: "fixed_servers",
  rules: {{
    singleProxy: {{ scheme: "http", host: "{host}", port: parseInt("{port}") }},
    bypassList: ["localhost", "127.0.0.1"]
  }}
}};
chrome.proxy.settings.set({{ value: config, scope: "regular" }}, () => {{}});

chrome.webRequest.onAuthRequired.addListener(
  (details) => {{
    return {{ authCredentials: {{ username: "{user}", password: "{password}" }} }};
  }},
  {{ urls: ["<all_urls>"] }},
  ["blocking"]
);
"""

    with open(os.path.join(PROXY_EXT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    with open(os.path.join(PROXY_EXT_DIR, "background.js"), "w", encoding="utf-8") as f:
        f.write(background)

    return os.path.abspath(PROXY_EXT_DIR)


def create_browser():
    """Anti-detection + proxy ayarlarıyla Chrome başlat."""
    _start_virtual_display()

    options = uc.ChromeOptions()

    # Yüklenecek extension klasörleri
    extension_dirs = []

    # Proxy auth extension
    if settings.PROXY_ENABLED and settings.PROXY_HOST and settings.PROXY_PORT:
        ext = _build_proxy_extension(
            settings.PROXY_HOST, settings.PROXY_PORT,
            settings.PROXY_USER, settings.PROXY_PASS,
        )
        extension_dirs.append(ext)
        logger.info(f"Proxy aktif: {settings.PROXY_HOST}:{settings.PROXY_PORT} (sticky, auth-ext)")
    else:
        logger.warning("Proxy YOK! Datacenter IP ile çalışılıyor — BLS bloklayabilir.")

    # CapSolver extension (opsiyonel)
    cap_ext = settings.CAPSOLVER_EXTENSION_PATH
    if cap_ext and os.path.exists(cap_ext):
        extension_dirs.append(os.path.abspath(cap_ext))
        logger.info(f"CapSolver extension yüklendi: {cap_ext}")

    if extension_dirs:
        options.add_argument("--load-extension=" + ",".join(extension_dirs))

    # Anti-detection
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--lang=tr-TR")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")

    width = random.randint(1200, 1400)
    height = random.randint(800, 950)
    options.add_argument(f"--window-size={width},{height}")

    # Sanal ekran yoksa ve sunucudaysak headless'e düş
    if settings.HEADLESS or (settings.USE_VIRTUAL_DISPLAY and _virtual_display is None):
        # Not: extension yüklüyken headless=new gerekir
        options.add_argument("--headless=new")
        logger.info("Headless modda çalışılıyor.")

    uc_kwargs = dict(options=options, use_subprocess=True)
    if settings.CHROME_VERSION_MAIN:
        uc_kwargs["version_main"] = settings.CHROME_VERSION_MAIN
        logger.info(f"Chrome ana sürümü sabitlendi: {settings.CHROME_VERSION_MAIN}")

    try:
        driver = uc.Chrome(**uc_kwargs)
        driver.implicitly_wait(5)
        logger.info("Tarayıcı başarıyla başlatıldı.")
        return driver
    except Exception as e:
        logger.error(f"Tarayıcı başlatma hatası: {e}")
        raise


# ---------------- Cookie yönetimi (profil bazlı) ----------------

def _cookie_path(profile_id):
    os.makedirs(COOKIES_DIR, exist_ok=True)
    return os.path.join(COOKIES_DIR, f"{profile_id or 'default'}.json")


def save_cookies(driver, profile_id=None):
    try:
        with open(_cookie_path(profile_id), "w", encoding="utf-8") as f:
            json.dump(driver.get_cookies(), f, indent=2)
        logger.info("Cookie'ler kaydedildi.")
    except Exception as e:
        logger.error(f"Cookie kaydetme hatası: {e}")


def load_cookies(driver, url, profile_id=None):
    path = _cookie_path(profile_id)
    if not os.path.exists(path):
        return False
    try:
        driver.get(url)
        with open(path, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception:
                pass
        logger.info("Cookie'ler yüklendi.")
        return True
    except Exception as e:
        logger.error(f"Cookie yükleme hatası: {e}")
        return False


def close_browser(driver, profile_id=None):
    try:
        if driver:
            save_cookies(driver, profile_id)
            driver.quit()
            logger.info("Tarayıcı kapatıldı.")
    except Exception as e:
        logger.error(f"Tarayıcı kapatma hatası: {e}")


# ---------------- İnsan benzeri davranış ----------------

def human_delay(min_sec=0.5, max_sec=2.0):
    time.sleep(random.uniform(min_sec, max_sec))


def human_type(element, text, min_delay=0.05, max_delay=0.15):
    element.clear()
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(min_delay, max_delay))
