import re
import json
import time
import threading
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    StaleElementReferenceException, WebDriverException
)

from bot.browser import human_delay
from bot.login import login, is_session_valid
from utils.logger import logger
from utils.notification import notify_slot_found, notify_error

BLS_APPOINTMENT_URL = "https://turkey.blsspainglobal.com/Global/blsappointment/blsappointmenttime"


class AppointmentMonitor:
    """BLS randevu slotlarını izleyen ana sınıf."""

    def __init__(self, driver, config, profile, on_slot_found=None, on_status_change=None, on_log=None):
        self.driver = driver
        self.config = config
        self.profile = profile
        self.on_slot_found = on_slot_found
        self.on_status_change = on_status_change
        self.on_log = on_log

        self._monitoring = False
        self._thread = None
        self._stop_event = threading.Event()

    def start(self):
        """Monitoring döngüsünü başlat."""
        if self._monitoring:
            logger.warning("Monitoring zaten çalışıyor.")
            return

        self._monitoring = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        self._update_status("Tarıyor")
        self._log("Randevu tarama başlatıldı.")

    def stop(self):
        """Monitoring döngüsünü durdur."""
        self._monitoring = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=10)
        self._update_status("Durduruldu")
        self._log("Randevu tarama durduruldu.")

    @property
    def is_running(self):
        return self._monitoring

    def _monitor_loop(self):
        """Ana monitoring döngüsü."""
        check_count = 0
        consecutive_errors = 0

        while self._monitoring and not self._stop_event.is_set():
            try:
                # Oturum geçerli mi?
                if not is_session_valid(self.driver):
                    self._log("Oturum süresi doldu, yeniden giriş yapılıyor...")
                    self._update_status("Yeniden giriş")
                    success = login(
                        self.driver,
                        self.profile.get("email", ""),
                        self.config.get("capsolver_api_key", ""),
                        max_retries=self.config.get("max_retries", 3)
                    )
                    if not success:
                        self._log("Giriş başarısız! 60 saniye bekleniyor...")
                        notify_error("BLS giriş başarısız!")
                        self._stop_event.wait(60)
                        continue

                # Randevu kontrol
                check_count += 1
                self._log(f"Kontrol #{check_count}...")
                self._update_status("Tarıyor")

                available_slots = self._check_appointment()

                if available_slots:
                    consecutive_errors = 0
                    self._log(f"SLOT BULUNDU! {len(available_slots)} müsait tarih!")
                    self._update_status("Slot Bulundu!")

                    # Bildirim
                    city = self.config.get("target_city", "")
                    for slot in available_slots:
                        notify_slot_found(
                            city, slot.get("date", ""),
                            slot.get("time", ""),
                            self.config.get("notification_sound", True)
                        )

                    # Callback
                    if self.on_slot_found:
                        self.on_slot_found(available_slots)

                    # Otomatik randevu al
                    if self.config.get("auto_book", False):
                        self._log("Otomatik randevu alınıyor...")
                        break  # form_filler tarafından devam edecek
                else:
                    consecutive_errors = 0
                    self._log(f"Kontrol #{check_count}: Müsait slot yok.")

            except WebDriverException as e:
                consecutive_errors += 1
                self._log(f"Tarayıcı hatası: {e}")
                if consecutive_errors >= 5:
                    self._log("Çok fazla hata, durduruluyor.")
                    notify_error("Tarayıcı hatası - bot durduruldu!")
                    break
            except Exception as e:
                consecutive_errors += 1
                self._log(f"Hata: {e}")

            # Bekleme
            interval = self.config.get("check_interval_seconds", 15)
            self._stop_event.wait(interval)

        self._monitoring = False
        self._update_status("Durduruldu")

    def _check_appointment(self):
        """Müsait randevu slotlarını kontrol et."""
        try:
            # Randevu sayfasına git
            self.driver.get(BLS_APPOINTMENT_URL)
            human_delay(2, 4)

            wait = WebDriverWait(self.driver, 15)

            # Dropdown'ları doldur
            self._select_dropdowns(wait)
            human_delay(2, 3)

            # Müsait tarihleri kontrol et
            return self._find_available_slots()

        except TimeoutException:
            self._log("Sayfa yükleme zaman aşımı.")
            return None
        except Exception as e:
            self._log(f"Kontrol hatası: {e}")
            return None

    def _select_dropdowns(self, wait):
        """Randevu formundaki dropdown'ları seç."""
        dropdown_mapping = {
            "JurisdictionId": self.config.get("target_city", ""),
            "category": self.profile.get("visa_category", ""),
            "VisaTypeId": self.profile.get("visa_type", ""),
        }

        for dropdown_id, value in dropdown_mapping.items():
            if not value:
                continue
            try:
                element = wait.until(
                    EC.presence_of_element_located((By.ID, dropdown_id))
                )
                select = Select(element)

                # Değer ile eşleştir
                matched = False
                for option in select.options:
                    option_text = option.text.strip().lower()
                    option_value = option.get_attribute("value").strip().lower()
                    if value.lower() in option_text or value.lower() in option_value:
                        select.select_by_visible_text(option.text)
                        matched = True
                        self._log(f"{dropdown_id}: '{option.text}' seçildi.")
                        break

                if not matched:
                    # İlk boş olmayan seçeneği seç
                    for option in select.options:
                        if option.get_attribute("value"):
                            select.select_by_value(option.get_attribute("value"))
                            self._log(f"{dropdown_id}: '{option.text}' seçildi (varsayılan).")
                            break

                human_delay(1, 2)

            except (TimeoutException, NoSuchElementException):
                self._log(f"Dropdown bulunamadı: {dropdown_id}")
            except Exception as e:
                self._log(f"Dropdown hatası ({dropdown_id}): {e}")

        # Center dropdown'u (varsa)
        try:
            center_el = self.driver.find_element(By.ID, "centerId")
            center_select = Select(center_el)
            if len(center_select.options) > 1:
                center_select.select_by_index(1)
                human_delay(1, 2)
        except NoSuchElementException:
            pass

    def _find_available_slots(self):
        """Sayfadan müsait randevu slotlarını çıkar."""
        available_slots = []

        try:
            page_source = self.driver.page_source

            # Yöntem 1: JavaScript'ten available_dates çıkar
            try:
                dates_script = self.driver.execute_script("""
                    if (typeof available_dates !== 'undefined') return JSON.stringify(available_dates);
                    return null;
                """)
                if dates_script:
                    dates = json.loads(dates_script)
                    for date in dates:
                        available_slots.append({"date": date, "time": None})
                    return available_slots if available_slots else None
            except Exception:
                pass

            # Yöntem 2: Sayfa kaynağında available_dates arama
            available_match = re.findall(r'"available_dates"\s*:\s*\[(.*?)\]', page_source)
            if available_match:
                for match in available_match:
                    dates = re.findall(r'"(\d{4}-\d{2}-\d{2})"', match)
                    for date in dates:
                        available_slots.append({"date": date, "time": None})

            if available_slots:
                return available_slots

            # Yöntem 3: Tarih picker'ında aktif günleri bul
            try:
                date_elements = self.driver.find_elements(
                    By.CSS_SELECTOR,
                    "td.day:not(.disabled):not(.old):not(.new), "
                    "td[data-date]:not(.disabled), "
                    ".datepicker td.active, "
                    ".available-date"
                )
                for el in date_elements:
                    date_val = el.get_attribute("data-date") or el.text.strip()
                    if date_val:
                        available_slots.append({"date": date_val, "time": None})
            except Exception:
                pass

            # Yöntem 4: app_time dropdown kontrolü
            try:
                time_select = Select(self.driver.find_element(By.ID, "app_time"))
                time_options = [
                    opt for opt in time_select.options
                    if opt.get_attribute("value") and opt.get_attribute("value") != ""
                ]
                if time_options:
                    for opt in time_options:
                        available_slots.append({
                            "date": None,
                            "time": opt.text.strip()
                        })
            except NoSuchElementException:
                pass

            # "fullCapicity" kontrolü (dolu mu?)
            if "fullcapicity" in page_source.lower() or "full capacity" in page_source.lower():
                if not available_slots:
                    return None

            return available_slots if available_slots else None

        except Exception as e:
            self._log(f"Slot arama hatası: {e}")
            return None

    def _update_status(self, status):
        """GUI'ye durum güncelleme gönder."""
        if self.on_status_change:
            self.on_status_change(status)

    def _log(self, message):
        """Hem logger'a hem GUI'ye log gönder."""
        logger.info(message)
        if self.on_log:
            self.on_log(message)
