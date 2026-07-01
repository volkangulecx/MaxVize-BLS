"""
BLS Selector Doctor
===================

Botun bağımlı olduğu TÜM element selector'larını tek bir "sözleşme" (contract)
altında toplar ve canlı sayfaya karşı doğrular. BLS arayüzü değiştiğinde hangi
selector'ın kırıldığını hızlıca gösterir — botun en büyük kırılganlığı budur.

Kullanım:
    # 1) Tarayıcısız self-test (sözleşme tutarlı mı? — CI/lokal için):
    python check_selectors.py --offline

    # 2) Login sayfasını canlı doğrula (auth gerektirmez):
    python check_selectors.py

    # 3) Verify sonrasını da doğrula (gerçek email gerekir):
    set BLS_TEST_EMAIL=ornek@mail.com   &&  python check_selectors.py --verify

Çıktı:
    - Konsolda okunur PASS/FAIL raporu
    - data/selector_report.json (makine tarafından okunabilir sonuç)

Not: Randevu sayfası (appointment) selector'ları giriş yapılmış oturum
gerektirir; bunlar sözleşmede "requires_auth" olarak işaretlidir ve canlı
modda otomatik doğrulanamaz — manuel/oturumlu test için referans listedir.
"""
import os
import sys
import json
import time
import argparse
from datetime import datetime

# Windows konsolu (cp1254) Unicode basamayabilir; UTF-8'e zorla.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ASCII-guvenli isaretler (konsol Unicode desteklemese de calisir)
OK, BAD, DOT = "[OK]", "[X]", "[.]"


# ---------------------------------------------------------------------------
#  SELECTOR SÖZLEŞMESİ — botun kodda gerçekten kullandığı tüm element'ler.
#  Kaynak: bot/login.py, bot/appointment.py, bot/form_filler.py
#  Her giriş: kod hangi selector'a güveniyor + hangi aşamada + auth gerekir mi.
# ---------------------------------------------------------------------------
CONTRACT = {
    "login_page": {
        "url": "https://turkey.blsspainglobal.com/Global/account/login",
        "requires_auth": False,
        "selectors": [
            # (etiket, by, value, zorunlu_mu, not)
            ("email_field_primary", "name", "email", False,
             "Klasik email alanı — BLS rastgele id ürettiği için opsiyonel"),
            ("email_field_by_id", "id", "email", False, "Alternatif email id"),
            ("email_field_type", "css", "input[type='email']", False,
             "type=email input"),
            ("email_field_text", "css", "input[type='text']", True,
             "Anti-bot: tek görünür text input email kabul edilir (bot bu yöntemi kullanır)"),
            ("btn_verify", "id", "btnVerify", True,
             "Email doğrula butonu — CAPTCHA'yı tetikler"),
        ],
    },
    "after_verify": {
        "url": None,  # verify sonrası aynı sayfada oluşur
        "requires_auth": False,
        "requires_email": True,
        "selectors": [
            ("btn_verified", "id", "btnVerified", False,
             "CAPTCHA çözülünce görünür olur"),
            ("btn_submit", "id", "btnSubmit", True,
             "Giriş submit butonu — CAPTCHA sonrası aktifleşir"),
            ("captcha_hint", "source", "hcaptcha|h-captcha|recaptcha|turnstile", True,
             "CAPTCHA çeşidi sayfa kaynağında görünmeli (CapSolver bunu çözecek)"),
        ],
    },
    "appointment_page": {
        "url": "https://turkey.blsspainglobal.com/Global/blsappointment/blsappointmenttime",
        "requires_auth": True,   # giriş yapılmış oturum gerekir
        "selectors": [
            ("dropdown_jurisdiction", "id", "JurisdictionId", True,
             "Şehir/yetki dropdown — appointment.py _select_dropdowns"),
            ("dropdown_category", "id", "category", True,
             "Vize kategorisi dropdown"),
            ("dropdown_visa_type", "id", "VisaTypeId", True,
             "Vize tipi dropdown"),
            ("dropdown_center", "id", "centerId", False,
             "Merkez dropdown (opsiyonel)"),
            ("app_date", "id", "app_date", True,
             "Randevu tarihi input — form_filler _select_date"),
            ("app_time", "id", "app_time", True,
             "Randevu saati dropdown — form_filler _select_time"),
        ],
    },
    "booking_form": {
        "url": None,  # appointment akışının devamı
        "requires_auth": True,
        "selectors": [
            ("first_name", "id", "first_name", True, "Ad"),
            ("last_name", "id", "last_name", True, "Soyad"),
            ("date_of_birth", "id", "dateOfBirth", True, "Doğum tarihi"),
            ("passport_no", "id", "passport_no", True, "Pasaport no"),
            ("ppt_issue_date", "id", "pptIssueDate", False, "Pasaport veriliş"),
            ("ppt_expiry_date", "id", "pptExpiryDate", False, "Pasaport bitiş"),
            ("ppt_issue_place", "id", "pptIssuePalace", False,
             "Pasaport veriliş yeri (BLS'in orijinal yazımı: 'Palace')"),
            ("passport_type", "id", "passportType", False, "Pasaport tipi dropdown"),
            ("photo_input", "css", "input[type='file']", True,
             "Profil fotoğrafı yükleme alanı — form_filler _upload_profile_photo"),
            ("submit_btn", "id", "btnSubmit", True, "Randevu gönder"),
        ],
    },
}


# ---------------------------------------------------------------------------
#  Offline self-test — tarayıcı GEREKTİRMEZ.
#  Sözleşmenin yapısal tutarlılığını kontrol eder (CI için ideal).
# ---------------------------------------------------------------------------
def run_offline():
    print("=" * 60)
    print("SELECTOR DOCTOR — OFFLINE SELF-TEST (tarayıcısız)")
    print("=" * 60)
    problems = []
    total = 0
    valid_by = {"id", "name", "css", "xpath", "source"}

    for page, spec in CONTRACT.items():
        req = "AUTH GEREKLİ" if spec.get("requires_auth") else "auth'suz"
        print(f"\n[{page}]  ({req})")
        seen = set()
        for entry in spec["selectors"]:
            total += 1
            if len(entry) < 4:
                problems.append(f"{page}: eksik alan -> {entry}")
                continue
            label, by, value = entry[0], entry[1], entry[2]
            required = entry[3]
            if by not in valid_by:
                problems.append(f"{page}.{label}: geçersiz 'by' = {by}")
            if not value:
                problems.append(f"{page}.{label}: boş value")
            if label in seen:
                problems.append(f"{page}.{label}: tekrarlanan etiket")
            seen.add(label)
            flag = "zorunlu" if required else "opsiyonel"
            print(f"  {OK} {label:24s} {by:6s} '{value}'  [{flag}]")

    print("\n" + "-" * 60)
    print(f"Toplam selector: {total}")
    if problems:
        print(f"SORUN ({len(problems)}):")
        for p in problems:
            print("  " + BAD + " " + p)
        print("\nSONUÇ: FAIL")
        return 1
    print("Sozlesme tutarli. " + OK)
    print("SONUÇ: PASS")
    return 0


# ---------------------------------------------------------------------------
#  Canlı doğrulama — Selenium ile.
# ---------------------------------------------------------------------------
def _check_selector(driver, by, value):
    from selenium.webdriver.common.by import By
    mapping = {
        "id": By.ID, "name": By.NAME,
        "css": By.CSS_SELECTOR, "xpath": By.XPATH,
    }
    if by == "source":
        src = driver.page_source.lower()
        return any(tok in src for tok in value.split("|"))
    try:
        el = driver.find_element(mapping[by], value)
        return el.is_displayed()
    except Exception:
        return False


def _report_page(driver, page, spec, results):
    print(f"\n[{page}]  {spec.get('url') or '(aynı sayfa)'}")
    page_res = []
    for entry in spec["selectors"]:
        label, by, value, required = entry[0], entry[1], entry[2], entry[3]
        found = _check_selector(driver, by, value)
        status = "PASS" if found else ("FAIL" if required else "yok(ops)")
        mark = OK if found else (BAD if required else DOT)
        print(f"  {mark} {label:24s} [{status}]")
        page_res.append({"label": label, "by": by, "value": value,
                         "required": required, "found": found})
    results[page] = page_res


def run_live(do_verify):
    # bot modüllerini import et (backend dizininde çalışmalı)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from bot.browser import create_browser, close_browser

    results = {}
    print("=" * 60)
    print("SELECTOR DOCTOR — CANLI DOĞRULAMA")
    print("=" * 60)
    print(">>> Tarayıcı başlatılıyor (proxy + anti-detection)...")
    driver = create_browser()
    try:
        # 1) Proxy IP doğrulama
        try:
            from selenium.webdriver.common.by import By
            driver.get("https://ipinfo.io/json")
            time.sleep(2)
            ip_info = driver.find_element(By.TAG_NAME, "body").text[:300]
            print("\n--- Tarayıcı IP (proxy aktif mi?) ---")
            print(ip_info)
        except Exception as e:
            print(f"IP kontrolü başarısız: {e}")

        # 2) Login sayfası
        login = CONTRACT["login_page"]
        driver.get(login["url"])
        time.sleep(6)
        print("\nURL:", driver.current_url)
        if any(k in driver.page_source.lower()
               for k in ["access denied", "request blocked", "captcha-delivery"]):
            print("!!! UYARI: BLS engelleme sayfası görünüyor (proxy/IP sorunu olabil)")
        _report_page(driver, "login_page", login, results)

        # 3) Verify sonrası (opsiyonel, email gerekir)
        if do_verify:
            email = os.getenv("BLS_TEST_EMAIL", "").strip()
            if not email:
                print("\n[after_verify] atlandı: BLS_TEST_EMAIL tanımlı değil.")
            else:
                from bot.login import _find_email_field, _click_verify_button
                from selenium.webdriver.support.ui import WebDriverWait
                wait = WebDriverWait(driver, 30)
                field = _find_email_field(driver, wait)
                if field:
                    field.clear()
                    for ch in email:
                        field.send_keys(ch); time.sleep(0.04)
                    _click_verify_button(driver, wait)
                    time.sleep(9)
                    _report_page(driver, "after_verify", CONTRACT["after_verify"], results)
                else:
                    print("\n[after_verify] email alanı bulunamadı, atlandı.")

        # 4) Auth gerektiren sayfalar — referans olarak listelenir
        print("\n[appointment_page & booking_form]  → giriş yapılmış oturum gerektirir.")
        print("  Bu selector'lar ancak gerçek hesapla login sonrası doğrulanabilir.")
        print("  Referans liste için: python check_selectors.py --offline")

        # 5) Ekran görüntüsü
        os.makedirs("data/screenshots", exist_ok=True)
        shot = "data/screenshots/selector_doctor.png"
        driver.save_screenshot(shot)
        print(f"\n>>> Ekran görüntüsü: {shot}")

    finally:
        close_browser(driver)

    # Rapor yaz
    os.makedirs("data", exist_ok=True)
    report = {
        "timestamp": datetime.now().isoformat(),
        "results": results,
    }
    with open("data/selector_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(">>> Rapor: data/selector_report.json")

    # Zorunlu FAIL sayısı
    fails = sum(
        1 for page in results.values() for r in page
        if r["required"] and not r["found"]
    )
    print("\n" + "-" * 60)
    print(f"Zorunlu selector hatası: {fails}")
    print("SONUÇ:", "FAIL" if fails else "PASS")
    return 1 if fails else 0


def main():
    parser = argparse.ArgumentParser(description="BLS Selector Doctor")
    parser.add_argument("--offline", action="store_true",
                        help="Tarayıcısız sözleşme self-testi")
    parser.add_argument("--verify", action="store_true",
                        help="Verify sonrasını da doğrula (BLS_TEST_EMAIL gerekir)")
    args = parser.parse_args()

    if args.offline:
        sys.exit(run_offline())
    sys.exit(run_live(args.verify))


if __name__ == "__main__":
    main()
