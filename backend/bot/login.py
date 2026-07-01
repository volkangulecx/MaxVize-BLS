import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from bot.browser import human_type, human_delay
from bot.captcha_solver import (
    solve_captcha_api, inject_captcha_token,
    detect_captcha_type, get_site_key
)
from utils.logger import logger

BLS_LOGIN_URL = "https://turkey.blsspainglobal.com/Global/account/login"


def login(driver, email, capsolver_api_key, max_retries=3):
    """BLS sitesine giriş yap.

    Akış: Email gir → btnVerify tıkla → CAPTCHA çöz → btnSubmit tıkla
    """
    wait = WebDriverWait(driver, 30)

    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Giriş denemesi {attempt}/{max_retries}...")

            driver.get(BLS_LOGIN_URL)
            human_delay(2, 4)

            # Bot detection sayfasına yönlendirildi mi?
            if "bot" in driver.current_url.lower():
                logger.warning("Bot algılandı! Sayfa yenileniyor...")
                human_delay(5, 10)
                continue

            # Email alanını bul ve doldur
            email_field = _find_email_field(driver, wait)
            if not email_field:
                logger.error("Email alanı bulunamadı!")
                continue

            human_type(email_field, email)
            human_delay(1, 2)

            # Verify butonuna tıkla (CAPTCHA tetikler)
            _click_verify_button(driver, wait)
            human_delay(2, 4)

            # CAPTCHA çözümünü bekle
            captcha_solved = _wait_for_captcha_solution(driver, wait, capsolver_api_key)

            if not captcha_solved:
                logger.warning("CAPTCHA çözülemedi, yeniden deneniyor...")
                continue

            # Submit butonuna tıkla
            _click_submit_button(driver, wait)
            human_delay(2, 3)

            # Başarılı giriş kontrolü
            if _verify_login_success(driver, wait):
                logger.info("Giriş başarılı!")
                return True

            # Bot sayfasına yönlendirildi mi?
            if "bot" in driver.current_url.lower():
                logger.warning("Bot algılandı, tekrar deneniyor...")
                human_delay(10, 20)
                continue

        except TimeoutException:
            logger.error(f"Deneme {attempt}: Zaman aşımı hatası.")
        except Exception as e:
            logger.error(f"Deneme {attempt}: Giriş hatası: {e}")

        human_delay(3, 5)

    logger.error(f"{max_retries} deneme sonrası giriş başarısız!")
    return False


def _find_email_field(driver, wait):
    """Email giriş alanını bul.

    BLS login formu anti-bot için alan id/name'lerini her yüklemede
    RASTGELE üretir ve çok sayıda gizli decoy (honeypot) input ekler.
    Bu yüzden sabit id/name'e güvenmek yerine TEK GÖRÜNÜR text input'u
    seçeriz; gizli decoy'lara asla dokunmayız.
    """
    # Önce klasik (eski) selector'lar — site değişirse diye
    for by, value in [(By.NAME, "email"), (By.ID, "email"),
                      (By.CSS_SELECTOR, "input[type='email']")]:
        try:
            field = driver.find_element(by, value)
            if field.is_displayed():
                return field
        except NoSuchElementException:
            continue

    # Asıl yöntem: görünür text input'ları topla, honeypot'ları ele
    try:
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='text']")))
    except TimeoutException:
        return None

    visible = []
    for el in driver.find_elements(By.CSS_SELECTOR, "input[type='text']"):
        try:
            if el.is_displayed() and el.size.get("height", 0) > 0:
                visible.append(el)
        except Exception:
            continue

    if len(visible) == 1:
        logger.info(f"Email alanı bulundu (tek görünür input): id='{visible[0].get_attribute('id')}'")
        return visible[0]
    elif len(visible) > 1:
        # Birden fazla görünür varsa: 'mail' ipucu taşıyanı, yoksa ilkini al
        for el in visible:
            attrs = " ".join(filter(None, [
                el.get_attribute("id"), el.get_attribute("name"),
                el.get_attribute("placeholder"), el.get_attribute("autocomplete"),
            ])).lower()
            if "mail" in attrs or "user" in attrs:
                return el
        return visible[0]

    return None


def _click_verify_button(driver, wait):
    """Verify butonuna tıkla."""
    try:
        btn = wait.until(EC.element_to_be_clickable((By.ID, "btnVerify")))
        btn.click()
        logger.info("Verify butonuna tıklandı.")
    except TimeoutException:
        # Alternatif selector dene
        try:
            btn = driver.find_element(By.CSS_SELECTOR, "button[id*='erify']")
            btn.click()
            logger.info("Verify butonuna tıklandı (alternatif).")
        except NoSuchElementException:
            logger.warning("Verify butonu bulunamadı.")


def _wait_for_captcha_solution(driver, wait, api_key, timeout=120):
    """CapSolver extension'ın CAPTCHA'yı çözmesini veya API fallback bekle."""
    logger.info("CAPTCHA çözümü bekleniyor...")

    start_time = time.time()

    # Önce extension'ın otomatik çözmesini bekle
    while time.time() - start_time < timeout:
        try:
            # btnVerified görünür olduysa CAPTCHA çözülmüş demektir
            verified_btn = driver.find_element(By.ID, "btnVerified")
            if verified_btn.is_displayed():
                logger.info("CAPTCHA extension tarafından çözüldü!")
                return True
        except NoSuchElementException:
            pass

        # Submit butonu aktif mi?
        try:
            submit_btn = driver.find_element(By.ID, "btnSubmit")
            if submit_btn.is_displayed() and submit_btn.is_enabled():
                logger.info("Submit butonu aktif, CAPTCHA çözülmüş olabilir.")
                return True
        except NoSuchElementException:
            pass

        # 30 saniye sonra API fallback dene
        if time.time() - start_time > 30 and api_key:
            logger.info("Extension çözemedi, API fallback deneniyor...")
            captcha_type = detect_captcha_type(driver)
            site_key = get_site_key(driver)

            if captcha_type and site_key:
                token = solve_captcha_api(
                    api_key, site_key,
                    driver.current_url, captcha_type
                )
                if token:
                    inject_captcha_token(driver, token)
                    human_delay(1, 2)

                    # Callback tetikle
                    driver.execute_script("""
                        if (typeof hcaptcha !== 'undefined') {
                            hcaptcha.execute();
                        }
                    """)
                    return True

        time.sleep(2)

    return False


def _click_submit_button(driver, wait):
    """Submit butonuna tıkla."""
    try:
        # Önce btnVerified tıkla
        try:
            verified_btn = driver.find_element(By.ID, "btnVerified")
            if verified_btn.is_displayed():
                verified_btn.click()
                human_delay(1, 2)
        except NoSuchElementException:
            pass

        # Sonra btnSubmit tıkla
        btn = wait.until(EC.element_to_be_clickable((By.ID, "btnSubmit")))
        btn.click()
        logger.info("Submit butonuna tıklandı.")
    except TimeoutException:
        # Alternatif selector
        try:
            btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            btn.click()
            logger.info("Submit butonuna tıklandı (alternatif).")
        except NoSuchElementException:
            logger.error("Submit butonu bulunamadı!")


def _verify_login_success(driver, wait, timeout=15):
    """Giriş başarılı mı kontrol et."""
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: any(keyword in d.current_url.lower()
                         for keyword in ["appointment", "dashboard", "home", "blsappointment"])
        )
        return True
    except TimeoutException:
        # Sayfa içeriğinden kontrol
        try:
            page_source = driver.page_source.lower()
            if any(word in page_source for word in ["my appointment", "randevu", "book appointment", "logout"]):
                return True
        except Exception:
            pass
        return False


def is_session_valid(driver):
    """Mevcut oturumun hala geçerli olup olmadığını kontrol et."""
    try:
        current_url = driver.current_url.lower()
        if "login" in current_url or "account" in current_url:
            return False

        page_source = driver.page_source.lower()
        if "login" in page_source and "email" in page_source and "verify" in page_source:
            return False

        return True
    except Exception:
        return False
