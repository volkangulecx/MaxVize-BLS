"""Email bul → yaz → Verify'a bas → çıkan CAPTCHA'yı incele (çözmeden)."""
import time
from selenium.webdriver.common.by import By
from bot.browser import create_browser, close_browser
from bot.login import _find_email_field, _click_verify_button
from bot.captcha_solver import detect_captcha_type, get_site_key
from selenium.webdriver.support.ui import WebDriverWait

URL = "https://turkey.blsspainglobal.com/Global/account/login"


def run():
    driver = create_browser()
    wait = WebDriverWait(driver, 30)
    try:
        driver.get(URL)
        time.sleep(6)

        email = _find_email_field(driver, wait)
        print("Email alanı bulundu mu?:", bool(email),
              "| id:", email.get_attribute("id") if email else None)
        if not email:
            print("!!! Email alanı bulunamadı, çıkılıyor.")
            return

        # Test email yaz (sahte — sadece akışı görmek için)
        email.clear()
        for ch in "test.kullanici@gmail.com":
            email.send_keys(ch); time.sleep(0.05)
        print(">>> Test email yazıldı.")
        time.sleep(1)

        print(">>> Verify'a basılıyor...")
        _click_verify_button(driver, wait)
        time.sleep(8)

        print("\n=== Verify SONRASI durum ===")
        print("URL:", driver.current_url)
        print("CAPTCHA tipi:", detect_captcha_type(driver))
        print("CAPTCHA site key:", get_site_key(driver))

        print("\n=== IFRAME'ler ===")
        for el in driver.find_elements(By.TAG_NAME, "iframe"):
            print(f"  id='{el.get_attribute('id')}' title='{el.get_attribute('title')}' "
                  f"src='{(el.get_attribute('src') or '')[:90]}'")

        print("\n=== CAPTCHA / hata ipuçları ===")
        src = driver.page_source.lower()
        for kw in ["hcaptcha", "h-captcha", "recaptcha", "g-recaptcha", "turnstile",
                   "data-sitekey", "btnverified", "btnsubmit", "invalid", "not registered",
                   "does not exist", "kayıtlı değil"]:
            if kw in src:
                print(f"  bulundu: {kw}")

        # Görünür butonlar (verify sonrası)
        print("\n=== Görünür butonlar ===")
        for el in driver.find_elements(By.CSS_SELECTOR, "button"):
            try:
                if el.is_displayed():
                    print(f"  id='{el.get_attribute('id')}' text='{(el.text or '').strip()[:30]}'")
            except Exception:
                pass

        driver.save_screenshot("data/screenshots/bls_after_verify.png")
        print("\n>>> Ekran görüntüsü: data/screenshots/bls_after_verify.png")
        print(">>> 12 sn açık kalıyor...")
        time.sleep(12)
    finally:
        close_browser(driver)


if __name__ == "__main__":
    run()
