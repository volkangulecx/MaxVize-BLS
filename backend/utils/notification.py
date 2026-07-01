"""
Bildirimler — sunucuda masaüstü/ses bildirimi yoktur; bunun yerine
loglanır (panel WebSocket üzerinden görür). İleride e-posta/Telegram
entegrasyonu buraya eklenebilir.
"""
from utils.logger import logger


def notify_slot_found(city, date, time_str, sound=False):
    logger.info(f"🟢 SLOT BULUNDU! Şehir: {city} | Tarih: {date} | Saat: {time_str or '-'}")


def notify_booking_success(city, date, time_str, name="Bilinmeyen"):
    logger.info(f"✅ RANDEVU ALINDI! {name} | {city} | {date} {time_str or ''}")


def notify_error(message):
    logger.error(f"⚠️ {message}")
