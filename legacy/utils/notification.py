import threading
from utils.logger import logger

try:
    from plyer import notification as plyer_notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False

try:
    from playsound import playsound
    PLAYSOUND_AVAILABLE = True
except ImportError:
    PLAYSOUND_AVAILABLE = False


def send_desktop_notification(title, message, timeout=10):
    """Windows masaüstü bildirimi gönder."""
    if not PLYER_AVAILABLE:
        logger.warning("plyer yüklü değil, masaüstü bildirimi gönderilemedi.")
        return
    try:
        plyer_notification.notify(
            title=title,
            message=message,
            app_name="BLS Randevu Botu",
            timeout=timeout,
        )
        logger.info(f"Bildirim gönderildi: {title}")
    except Exception as e:
        logger.error(f"Bildirim hatası: {e}")


def play_alert_sound(sound_path="assets/alert.mp3"):
    """Uyarı sesi çal (arka plan thread'inde)."""
    if not PLAYSOUND_AVAILABLE:
        logger.warning("playsound yüklü değil, ses çalınamadı.")
        return

    def _play():
        try:
            playsound(sound_path)
        except Exception as e:
            logger.error(f"Ses çalma hatası: {e}")

    threading.Thread(target=_play, daemon=True).start()


def notify_slot_found(city, date, time_slot=None, sound_enabled=True):
    """Randevu slotu bulunduğunda bildirim gönder."""
    time_info = f" - Saat: {time_slot}" if time_slot else ""
    message = f"{city} için müsait randevu bulundu!\nTarih: {date}{time_info}"

    send_desktop_notification("🎯 Randevu Bulundu!", message)

    if sound_enabled:
        play_alert_sound()

    logger.info(f"SLOT BULUNDU: {message}")


def notify_booking_success(city, date, time_slot, profile_name):
    """Randevu başarıyla alındığında bildirim gönder."""
    message = f"{profile_name} için randevu alındı!\n{city} - {date} {time_slot}"

    send_desktop_notification("✅ Randevu Alındı!", message, timeout=30)
    play_alert_sound()

    logger.info(f"RANDEVU ALINDI: {message}")


def notify_error(error_message):
    """Hata durumunda bildirim gönder."""
    send_desktop_notification("⚠️ BLS Bot Hatası", error_message)
    logger.error(f"HATA BİLDİRİMİ: {error_message}")
