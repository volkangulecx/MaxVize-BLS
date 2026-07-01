"""BLS login sayfasındaki gerçek input/button/iframe yapısını dök."""
import time
from selenium.webdriver.common.by import By
from bot.browser import create_browser, close_browser

URL = "https://turkey.blsspainglobal.com/Global/account/login"


def run():
    driver = create_browser()
    try:
        driver.get(URL)
        time.sleep(7)
        print("URL:", driver.current_url)

        print("\n=== INPUT alanları ===")
        for el in driver.find_elements(By.TAG_NAME, "input"):
            try:
                print(f"  id='{el.get_attribute('id')}' name='{el.get_attribute('name')}' "
                      f"type='{el.get_attribute('type')}' placeholder='{el.get_attribute('placeholder')}' "
                      f"görünür={el.is_displayed()}")
            except Exception:
                pass

        print("\n=== BUTTON / submit alanları ===")
        for el in driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit'], a.btn"):
            try:
                txt = (el.text or el.get_attribute('value') or '').strip()[:40]
                print(f"  tag={el.tag_name} id='{el.get_attribute('id')}' text='{txt}' görünür={el.is_displayed()}")
            except Exception:
                pass

        print("\n=== IFRAME'ler (captcha olabilir) ===")
        for el in driver.find_elements(By.TAG_NAME, "iframe"):
            try:
                print(f"  id='{el.get_attribute('id')}' src='{(el.get_attribute('src') or '')[:80]}'")
            except Exception:
                pass

        print("\n=== CAPTCHA ipuçları (sayfa kaynağında) ===")
        src = driver.page_source.lower()
        for kw in ["hcaptcha", "h-captcha", "recaptcha", "g-recaptcha", "turnstile", "data-sitekey", "cf-"]:
            if kw in src:
                print(f"  bulundu: {kw}")

    finally:
        close_browser(driver)


if __name__ == "__main__":
    run()
