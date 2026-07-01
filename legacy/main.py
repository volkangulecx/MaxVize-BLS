"""
BLS Spain Türkiye - Otomatik Randevu Botu
==========================================

Bu uygulama BLS Spain Türkiye sitesinden otomatik olarak
vize randevusu takip edip, müsait slot bulunduğunda
randevu almayı sağlar.

Kullanım:
    python main.py
"""

import sys
import os

# Proje kök dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.app import BLSBotApp
from utils.logger import logger


def main():
    logger.info("=" * 50)
    logger.info("BLS Spain Randevu Botu başlatılıyor...")
    logger.info("=" * 50)

    # Gerekli klasörleri oluştur
    for directory in ["logs", "screenshots", "capsolver/extension/assets"]:
        os.makedirs(directory, exist_ok=True)

    # Config dosyası yoksa oluştur
    if not os.path.exists("config.json"):
        import json
        default_config = {
            "capsolver_api_key": "",
            "check_interval_seconds": 15,
            "target_city": "Istanbul",
            "target_category": "",
            "target_visa_type": "",
            "notification_sound": True,
            "auto_book": True,
            "max_retries": 3,
            "headless_mode": False,
            "bls_login_url": "https://turkey.blsspainglobal.com/Global/account/login",
            "bls_appointment_url": "https://turkey.blsspainglobal.com/Global/blsappointment/blsappointmenttime"
        }
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(default_config, f, indent=4, ensure_ascii=False)
        logger.info("Varsayılan config.json oluşturuldu.")

    # Profiles dosyası yoksa oluştur
    if not os.path.exists("profiles.json"):
        import json
        with open("profiles.json", "w", encoding="utf-8") as f:
            json.dump({"profiles": []}, f, indent=4)

    # Uygulamayı başlat
    app = BLSBotApp()
    app.mainloop()


if __name__ == "__main__":
    main()
