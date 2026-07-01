"""Gerçek email ile Verify sonrası durumu incele (CAPTCHA çözMEDEN).
Email'i BLS_TEST_EMAIL env'inden okur."""
import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from bot.browser import create_browser, close_browser
from bot.login import _find_email_field, _click_verify_button
from bot.captcha_solver import detect_captcha_type, get_site_key

URL = "https://turkey.blsspainglobal.com/Global/account/login"


def run():
    email = os.getenv("BLS_TEST_EMAIL", "").strip()
    if not email:
        print("!!! BLS_TEST_EMAIL env tanımlı değil."); return

    driver = create_browser()
    wait = WebDriverWait(driver, 30)
    try:
        driver.get(URL)
        time.sleep(6)

        field = _find_email_field(driver, wait)
        print("Email alanı:", field.get_attribute("id") if field else None)
        if not field:
            return
        field.clear()
        for ch in email:
            field.send_keys(ch); time.sleep(0.04)
        print(f">>> Gerçek email yazıldı: {email[:3]}***")
        time.sleep(1)

        print(">>> Verify'a basılıyor...")
        _click_verify_button(driver, wait)
        time.sleep(9)

        print("\n=== VERIFY SONRASI ===")
        print("URL:", driver.current_url)
        print("CAPTCHA tipi:", detect_captcha_type(driver))
        print("CAPTCHA site key:", get_site_key(driver))

        print("\n=== Görünür inputlar (şifre alanı var mı?) ===")
        for el in driver.find_elements(By.TAG_NAME, "input"):
            try:
                if el.is_displayed():
                    print(f"  type='{el.get_attribute('type')}' id='{el.get_attribute('id')}' "
                          f"placeholder='{el.get_attribute('placeholder')}'")
            except Exception:
                pass

        print("\n=== IFRAME'ler ===")
        for el in driver.find_elements(By.TAG_NAME, "iframe"):
            print(f"  id='{el.get_attribute('id')}' title='{el.get_attribute('title')}' "
                  f"src='{(el.get_attribute('src') or '')[:90]}'")

        print("\n=== Görünür butonlar ===")
        for el in driver.find_elements(By.CSS_SELECTOR, "button"):
            try:
                if el.is_displayed():
                    print(f"  id='{el.get_attribute('id')}' text='{(el.text or '').strip()[:30]}'")
            except Exception:
                pass

        print("\n=== Anahtar kelimeler ===")
        src = driver.page_source.lower()
        for kw in ["hcaptcha", "h-captcha", "recaptcha", "g-recaptcha", "turnstile",
                   "data-sitekey", "password", "şifre", "sifre", "otp", "invalid", "captcha"]:
            if kw in src:
                print(f"  {kw}")

        driver.save_screenshot("data/screenshots/bls_real_verify.png")
        print("\n>>> Ekran: data/screenshots/bls_real_verify.png  (15 sn açık)")
        time.sleep(15)
    finally:
        close_browser(driver)


if __name__ == "__main__":
    run()
