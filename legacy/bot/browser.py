import os
import json
import random
import undetected_chromedriver as uc
from selenium.webdriver.support.ui import WebDriverWait
from utils.logger import logger

COOKIES_FILE = "cookies.json"


def create_browser(capsolver_extension_path=None, headless=False):
    """Anti-detection ayarlarıyla Chrome tarayıcı başlat."""
    options = uc.ChromeOptions()

    # CapSolver extension yükle
    if capsolver_extension_path and os.path.exists(capsolver_extension_path):
        options.add_argument(f"--load-extension={os.path.abspath(capsolver_extension_path)}")
        logger.info(f"CapSolver extension yüklendi: {capsolver_extension_path}")

    # Anti-detection ayarları
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-first-run")
    options.add_argument("--no-default-browser-check")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-extensions-except=" + (os.path.abspath(capsolver_extension_path) if capsolver_extension_path else ""))
    options.add_argument("--lang=tr-TR")

    # Rastgele pencere boyutu
    width = random.randint(1200, 1400)
    height = random.randint(800, 950)
    options.add_argument(f"--window-size={width},{height}")

    if headless:
        options.add_argument("--headless=new")

    # Tarayıcıyı başlat
    try:
        driver = uc.Chrome(options=options, use_subprocess=True)
        driver.implicitly_wait(5)
        logger.info("Tarayıcı başarıyla başlatıldı.")
        return driver
    except Exception as e:
        logger.error(f"Tarayıcı başlatma hatası: {e}")
        raise


def save_cookies(driver):
    """Oturum cookie'lerini kaydet."""
    try:
        cookies = driver.get_cookies()
        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=2)
        logger.info("Cookie'ler kaydedildi.")
    except Exception as e:
        logger.error(f"Cookie kaydetme hatası: {e}")


def load_cookies(driver, url):
    """Kaydedilmiş cookie'leri yükle."""
    if not os.path.exists(COOKIES_FILE):
        return False
    try:
        driver.get(url)
        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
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


def close_browser(driver):
    """Tarayıcıyı güvenli şekilde kapat."""
    try:
        if driver:
            save_cookies(driver)
            driver.quit()
            logger.info("Tarayıcı kapatıldı.")
    except Exception as e:
        logger.error(f"Tarayıcı kapatma hatası: {e}")


def human_delay(min_sec=0.5, max_sec=2.0):
    """İnsan benzeri rastgele gecikme."""
    import time
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)


def human_type(element, text, min_delay=0.05, max_delay=0.15):
    """İnsan benzeri yazma simülasyonu."""
    import time
    element.clear()
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(min_delay, max_delay))
