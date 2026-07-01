import os
import time
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException
)

from bot.browser import human_type, human_delay
from utils.logger import logger
from utils.notification import notify_booking_success, notify_error


def book_appointment(driver, slot, profile, config):
    """Bulunan slota randevu al.

    Args:
        driver: Selenium WebDriver
        slot: {"date": "2024-01-15", "time": "09:00"} formatında slot bilgisi
        profile: Kullanıcı profil bilgileri
        config: Uygulama ayarları
    """
    wait = WebDriverWait(driver, 15)
    logger.info(f"Randevu alınıyor: {slot}")

    try:
        # 1. Tarih seç
        if slot.get("date"):
            _select_date(driver, wait, slot["date"])
            human_delay(1, 2)

        # 2. Saat seç
        if slot.get("time"):
            _select_time(driver, wait, slot["time"])
            human_delay(1, 2)
        else:
            _select_first_available_time(driver, wait)
            human_delay(1, 2)

        # 3. Kişisel bilgileri doldur
        _fill_personal_info(driver, wait, profile)
        human_delay(1, 2)

        # 3.5. Profil fotoğrafı yükle
        _upload_profile_photo(driver, wait, profile)
        human_delay(1, 2)

        # 4. Formu gönder
        _submit_form(driver, wait)
        human_delay(2, 4)

        # 5. Onay kontrolü
        if _verify_booking(driver, wait):
            _save_confirmation_screenshot(driver, profile)
            notify_booking_success(
                config.get("target_city", ""),
                slot.get("date", ""),
                slot.get("time", ""),
                profile.get("name", "Bilinmeyen")
            )
            return True
        else:
            logger.warning("Randevu onayı alınamadı.")
            notify_error("Randevu onay sayfası doğrulanamadı!")
            return False

    except Exception as e:
        logger.error(f"Randevu alma hatası: {e}")
        _save_confirmation_screenshot(driver, profile, prefix="error")
        notify_error(f"Randevu alma hatası: {str(e)[:100]}")
        return False


def _select_date(driver, wait, date_str):
    """Tarih seç."""
    logger.info(f"Tarih seçiliyor: {date_str}")

    # Yöntem 1: app_date input'una doğrudan yaz
    try:
        date_input = driver.find_element(By.ID, "app_date")
        driver.execute_script(
            "arguments[0].removeAttribute('readonly');", date_input
        )
        date_input.clear()
        human_type(date_input, date_str)

        # Değişiklik eventini tetikle
        driver.execute_script("""
            var el = arguments[0];
            el.dispatchEvent(new Event('change', {bubbles: true}));
            el.dispatchEvent(new Event('input', {bubbles: true}));
        """, date_input)
        logger.info(f"Tarih girildi: {date_str}")
        return
    except NoSuchElementException:
        pass

    # Yöntem 2: Datepicker'dan seç
    try:
        date_cells = driver.find_elements(
            By.CSS_SELECTOR,
            f"td[data-date='{date_str}'], "
            f"td.day:not(.disabled)"
        )
        for cell in date_cells:
            cell_date = cell.get_attribute("data-date")
            if cell_date == date_str:
                cell.click()
                logger.info(f"Tarih seçildi (datepicker): {date_str}")
                return

        # Gün numarasıyla eşleştir
        day = str(int(date_str.split("-")[-1]))
        for cell in date_cells:
            if cell.text.strip() == day:
                cell.click()
                logger.info(f"Tarih seçildi (gün): {day}")
                return
    except Exception as e:
        logger.warning(f"Datepicker hatası: {e}")


def _select_time(driver, wait, time_str):
    """Belirli bir saati seç."""
    logger.info(f"Saat seçiliyor: {time_str}")
    try:
        time_select = Select(wait.until(
            EC.presence_of_element_located((By.ID, "app_time"))
        ))
        for option in time_select.options:
            if time_str in option.text:
                time_select.select_by_visible_text(option.text)
                logger.info(f"Saat seçildi: {option.text}")
                return
        # Bulunamazsa ilk müsait saati seç
        _select_first_available_time(driver, wait)
    except (NoSuchElementException, TimeoutException):
        logger.warning("Saat dropdown bulunamadı.")


def _select_first_available_time(driver, wait):
    """İlk müsait saati seç."""
    try:
        time_select = Select(wait.until(
            EC.presence_of_element_located((By.ID, "app_time"))
        ))
        for option in time_select.options:
            value = option.get_attribute("value")
            if value and value.strip():
                time_select.select_by_value(value)
                logger.info(f"İlk müsait saat seçildi: {option.text}")
                return
    except (NoSuchElementException, TimeoutException):
        logger.warning("Saat seçimi yapılamadı.")


def _fill_personal_info(driver, wait, profile):
    """Profil bilgileriyle kişisel bilgi formunu doldur.

    BLS Spain form element ID'leri:
        first_name, last_name, dateOfBirth, passport_no,
        pptIssueDate, pptExpiryDate, pptIssuePalace, passportType
    """
    # BLS element ID -> profil key eşleştirmesi
    field_mapping = {
        "first_name": ["first_name", "FirstName", "fname"],
        "last_name": ["last_name", "LastName", "lname"],
        "dateOfBirth": ["birth_date"],
        "passport_no": ["passport_no", "PassportNo"],
        "pptIssueDate": ["ppt_issue_date"],
        "pptExpiryDate": ["ppt_expiry_date"],
        "pptIssuePalace": ["ppt_issue_place"],
        "Phone": ["phone"],
        "Email": ["email"],
    }

    for element_id, profile_keys in field_mapping.items():
        value = None
        for pk in profile_keys:
            value = profile.get(pk, "")
            if value:
                break
        if not value:
            continue

        try:
            element = driver.find_element(By.ID, element_id)
            if element.is_displayed():
                if element.tag_name == "select":
                    Select(element).select_by_visible_text(value)
                else:
                    driver.execute_script(
                        "arguments[0].removeAttribute('readonly');", element
                    )
                    element.clear()
                    human_type(element, value)
                    # Change event tetikle
                    driver.execute_script("""
                        arguments[0].dispatchEvent(new Event('change', {bubbles: true}));
                        arguments[0].dispatchEvent(new Event('input', {bubbles: true}));
                    """, element)
                logger.info(f"Alan dolduruldu: {element_id}")
        except NoSuchElementException:
            logger.debug(f"Alan bulunamadı: {element_id}")
        except Exception as e:
            logger.debug(f"Alan doldurma hatası ({element_id}): {e}")

    # Pasaport tipi dropdown
    passport_type = profile.get("passport_type", "")
    if passport_type:
        _select_dropdown_by_text(driver, "passportType", passport_type)


def _select_dropdown_by_text(driver, element_id, text):
    """Dropdown'dan metne göre seçim yap."""
    try:
        element = driver.find_element(By.ID, element_id)
        if element.is_displayed() and element.tag_name == "select":
            select = Select(element)
            for opt in select.options:
                if text.lower() in opt.text.lower():
                    select.select_by_visible_text(opt.text)
                    logger.info(f"Dropdown seçildi: {element_id} = {opt.text}")
                    return
    except NoSuchElementException:
        logger.debug(f"Dropdown bulunamadı: {element_id}")


def _upload_profile_photo(driver, wait, profile):
    """Profil fotoğrafını BLS formuna yükle."""
    photo_path = profile.get("photo_path", "")
    if not photo_path or not os.path.exists(photo_path):
        logger.info("Profil fotoğrafı bulunamadı, atlanıyor.")
        return

    abs_photo_path = os.path.abspath(photo_path)
    logger.info(f"Fotoğraf yükleniyor: {abs_photo_path}")

    # Yöntem 1: Standart file input (type="file") bul ve fotoğrafı gönder
    file_input_selectors = [
        (By.CSS_SELECTOR, "input[type='file']"),
        (By.CSS_SELECTOR, "input[accept*='image']"),
        (By.ID, "profileImage"),
        (By.ID, "photo"),
        (By.ID, "uploadPhoto"),
        (By.NAME, "profileImage"),
        (By.NAME, "photo"),
        (By.NAME, "file"),
    ]

    for by, value in file_input_selectors:
        try:
            file_input = driver.find_element(by, value)
            # Gizli input'u görünür yap
            driver.execute_script("""
                arguments[0].style.display = 'block';
                arguments[0].style.visibility = 'visible';
                arguments[0].style.opacity = '1';
                arguments[0].style.height = 'auto';
                arguments[0].style.width = 'auto';
                arguments[0].style.position = 'relative';
            """, file_input)
            human_delay(0.5, 1)
            file_input.send_keys(abs_photo_path)
            logger.info(f"Fotoğraf yüklendi (file input: {value})")
            human_delay(2, 3)
            return
        except NoSuchElementException:
            continue
        except Exception as e:
            logger.debug(f"File input hatası ({value}): {e}")

    # Yöntem 2: Upload butonu varsa tıkla ve file input'u tetikle
    upload_btn_selectors = [
        (By.CSS_SELECTOR, "[class*='upload']"),
        (By.CSS_SELECTOR, "[class*='photo']"),
        (By.CSS_SELECTOR, "button[onclick*='upload']"),
        (By.XPATH, "//button[contains(text(), 'Upload')]"),
        (By.XPATH, "//button[contains(text(), 'Photo')]"),
        (By.XPATH, "//a[contains(text(), 'Upload')]"),
        (By.XPATH, "//*[contains(@class, 'profile-image')]"),
    ]

    for by, value in upload_btn_selectors:
        try:
            btn = driver.find_element(by, value)
            if btn.is_displayed():
                btn.click()
                human_delay(1, 2)
                # Tıkladıktan sonra ortaya çıkan file input'u bul
                try:
                    file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    driver.execute_script(
                        "arguments[0].style.display='block';arguments[0].style.visibility='visible';",
                        file_input
                    )
                    file_input.send_keys(abs_photo_path)
                    logger.info(f"Fotoğraf yüklendi (upload button: {value})")
                    human_delay(2, 3)
                    return
                except NoSuchElementException:
                    pass
        except NoSuchElementException:
            continue

    # Yöntem 3: AJAX ile doğrudan upload endpoint'ine gönder
    try:
        driver.execute_script("""
            var formData = new FormData();
            var fileInput = document.querySelector('input[type="file"]');
            if (fileInput && fileInput.files.length > 0) {
                formData.append('file', fileInput.files[0]);
                var xhr = new XMLHttpRequest();
                xhr.open('POST', '/Global/query/UploadProfileImage', true);
                xhr.send(formData);
            }
        """)
        logger.info("AJAX upload tetiklendi.")
    except Exception as e:
        logger.debug(f"AJAX upload hatası: {e}")

    logger.warning("Fotoğraf yükleme alanı bulunamadı, manuel yükleme gerekebilir.")


def _submit_form(driver, wait):
    """Randevu formunu gönder."""
    submit_selectors = [
        (By.ID, "btnSubmit"),
        (By.ID, "submitBtn"),
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.CSS_SELECTOR, "input[type='submit']"),
        (By.CSS_SELECTOR, ".btn-primary[type='submit']"),
        (By.XPATH, "//button[contains(text(), 'Submit')]"),
        (By.XPATH, "//button[contains(text(), 'Book')]"),
        (By.XPATH, "//button[contains(text(), 'Confirm')]"),
    ]

    for by, value in submit_selectors:
        try:
            btn = driver.find_element(by, value)
            if btn.is_displayed() and btn.is_enabled():
                # Scroll to element
                driver.execute_script("arguments[0].scrollIntoView(true);", btn)
                human_delay(0.5, 1)
                btn.click()
                logger.info(f"Form gönderildi ({value}).")
                return
        except (NoSuchElementException, ElementClickInterceptedException):
            continue

    logger.warning("Submit butonu bulunamadı!")


def _verify_booking(driver, wait, timeout=15):
    """Randevu onay sayfasını doğrula."""
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: any(keyword in d.page_source.lower()
                         for keyword in [
                             "confirmation", "confirmed", "success",
                             "appointment letter", "onay", "başarılı",
                             "booking reference", "reference number"
                         ])
        )
        logger.info("Randevu onayı doğrulandı!")
        return True
    except TimeoutException:
        return False


def _save_confirmation_screenshot(driver, profile, prefix="booking"):
    """Onay sayfasının ekran görüntüsünü kaydet."""
    try:
        screenshots_dir = "screenshots"
        os.makedirs(screenshots_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = profile.get("name", "unknown").replace(" ", "_")
        filename = f"{prefix}_{name}_{timestamp}.png"
        filepath = os.path.join(screenshots_dir, filename)

        driver.save_screenshot(filepath)
        logger.info(f"Ekran görüntüsü kaydedildi: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"Ekran görüntüsü kaydetme hatası: {e}")
        return None
