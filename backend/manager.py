"""
BotManager — her aktif profil için tarayıcı + AppointmentMonitor yaşam
döngüsünü yönetir. Tarayıcı başlatma yavaş/bloklayıcı olduğundan ayrı
thread'de yapılır; API çağrıları anında döner.

NOT: Her profil ayrı bir Chrome örneği açar. Railway'de bellek sınırlıdır;
aynı anda 1-2 profilden fazlası için planı yükseltmek gerekebilir.
"""
import threading

from config import settings
from utils.logger import logger
from loghub import hub
import database as db

from bot.browser import create_browser, close_browser
from bot.appointment import AppointmentMonitor
from bot.form_filler import book_appointment


class Session:
    def __init__(self, profile):
        self.profile = profile
        self.profile_id = profile["id"]
        self.driver = None
        self.monitor = None
        self.status = "Başlatılıyor"
        self._starting = False

    def _set_status(self, status):
        self.status = status
        hub.status(self.profile_id, self.profile.get("name", ""), status)

    def start(self):
        if self._starting or (self.monitor and self.monitor.is_running):
            return
        self._starting = True
        threading.Thread(target=self._boot, daemon=True).start()

    def _boot(self):
        config = db.get_config_dict()
        try:
            self._set_status("Tarayıcı açılıyor")
            self.driver = create_browser()

            self.monitor = AppointmentMonitor(
                driver=self.driver,
                config=config,
                profile=self.profile,
                on_slot_found=self._on_slot_found,
                on_status_change=self._set_status,
                on_log=lambda m: hub.log(m, profile=self.profile.get("name", "")),
            )
            self.monitor.start()
        except Exception as e:
            logger.error(f"[{self.profile.get('name')}] Başlatma hatası: {e}")
            self._set_status(f"Hata: {e}")
            self._cleanup()
        finally:
            self._starting = False

    def _on_slot_found(self, slots):
        config = db.get_config_dict()
        hub.slot(self.profile_id, self.profile.get("name", ""), slots)
        if config.get("auto_book") and slots:
            try:
                self._set_status("Randevu alınıyor")
                ok = book_appointment(self.driver, slots[0], self.profile, config)
                self._set_status("Randevu ALINDI ✅" if ok else "Randevu başarısız")
            except Exception as e:
                logger.error(f"[{self.profile.get('name')}] Randevu hatası: {e}")
                self._set_status(f"Randevu hatası: {e}")

    def stop(self):
        try:
            if self.monitor:
                self.monitor.stop()
        except Exception as e:
            logger.error(f"Monitor durdurma hatası: {e}")
        self._cleanup()
        self._set_status("Durduruldu")

    def _cleanup(self):
        if self.driver:
            close_browser(self.driver, self.profile_id)
            self.driver = None

    @property
    def is_running(self):
        return bool(self.monitor and self.monitor.is_running) or self._starting


class BotManager:
    def __init__(self):
        self._sessions = {}   # profile_id -> Session
        self._lock = threading.Lock()

    def start_profile(self, profile_id):
        profile = db.get_profile(profile_id)
        if not profile:
            return False, "Profil bulunamadı"
        with self._lock:
            sess = self._sessions.get(profile_id)
            if sess and sess.is_running:
                return False, "Zaten çalışıyor"
            sess = Session(profile)
            self._sessions[profile_id] = sess
        sess.start()
        return True, "Başlatıldı"

    def stop_profile(self, profile_id):
        with self._lock:
            sess = self._sessions.get(profile_id)
        if not sess:
            return False, "Çalışmıyor"
        sess.stop()
        return True, "Durduruldu"

    def start_all(self):
        started = 0
        for p in db.get_active_profiles():
            ok, _ = self.start_profile(p["id"])
            if ok:
                started += 1
        return started

    def stop_all(self):
        with self._lock:
            ids = list(self._sessions.keys())
        for pid in ids:
            self.stop_profile(pid)
        return len(ids)

    def status(self):
        with self._lock:
            sessions = dict(self._sessions)
        out = {}
        for pid, sess in sessions.items():
            out[pid] = {
                "name": sess.profile.get("name", ""),
                "status": sess.status,
                "running": sess.is_running,
            }
        return out

    @property
    def any_running(self):
        return any(s.is_running for s in self._sessions.values())


manager = BotManager()
