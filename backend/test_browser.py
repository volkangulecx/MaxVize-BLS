"""
Kontrollü tarayıcı testi — gerçek hesap/CapSolver harcamadan:
  1. Proxy üzerinden Chrome aç
  2. Tarayıcının IP'sini doğrula (proxy gerçekten aktif mi?)
  3. BLS login sayfasını yükle
  4. Email alanı + Verify butonu + CAPTCHA var mı kontrol et
  5. Ekran görüntüsü al
"""
import os
import time
from selenium.webdriver.common.by import By

from bot.browser import create_browser, close_browser
from bot.captcha_solver import detect_captcha_type, get_site_key

BLS_LOGIN_URL = "https://turkey.blsspainglobal.com/Global/account/login"


def run():
    print(">>> Tarayıcı başlatılıyor (proxy ile)...")
    driver = create_browser()
    try:
        # 1. IP doğrulama
        print(">>> IP kontrol ediliyor (ipinfo.io)...")
        driver.get("https://ipinfo.io/json")
        time.sleep(2)
        body = driver.find_element(By.TAG_NAME, "body").text
        print("--- Tarayıcı IP bilgisi ---")
        print(body[:400])
        print("---------------------------")

        # 2. BLS login sayfası
        print(">>> BLS login sayfası yükleniyor...")
        driver.get(BLS_LOGIN_URL)
        time.sleep(6)
        print("URL:", driver.current_url)
        print("Başlık:", driver.title)

        # Bot bloğu kontrolü
        src = driver.page_source.lower()
        if "access denied" in src or "request blocked" in src or "captcha-delivery" in src:
            print("!!! UYARI: BLS sayfası engellemiş olabilir (access denied/blocked).")

        # 3. Element kontrolü
        def exists(by, val):
            try:
                return driver.find_element(by, val).is_displayed()
            except Exception:
                return False

        print("\n--- Element ID Kontrolü ---")
        print("email alanı (name=email):", exists(By.NAME, "email"))
        print("email alanı (id=email):  ", exists(By.ID, "email"))
        print("type=email input:        ", exists(By.CSS_SELECTOR, "input[type='email']"))
        print("btnVerify:               ", exists(By.ID, "btnVerify"))
        print("btnSubmit:               ", exists(By.ID, "btnSubmit"))
        print("CAPTCHA tipi:            ", detect_captcha_type(driver))
        print("CAPTCHA site key:        ", get_site_key(driver))
        print("---------------------------\n")

        # 4. Ekran görüntüsü
        os.makedirs("data/screenshots", exist_ok=True)
        shot = "data/screenshots/bls_login_test.png"
        driver.save_screenshot(shot)
        print(f">>> Ekran görüntüsü kaydedildi: {shot}")

        print("\n>>> Tarayıcı 15 saniye açık kalacak, gözle inceleyebilirsin...")
        time.sleep(15)

    finally:
        close_browser(driver)
        print(">>> Test bitti, tarayıcı kapatıldı.")


if __name__ == "__main__":
    run()
