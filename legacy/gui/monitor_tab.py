import json
import threading
from datetime import datetime
import customtkinter as ctk
from tkinter import messagebox

from bot.browser import create_browser, close_browser
from bot.captcha_solver import configure_capsolver_extension
from bot.login import login
from bot.appointment import AppointmentMonitor
from bot.form_filler import book_appointment
from utils.profile_manager import get_active_profiles
from utils.logger import logger


class MonitorTab:
    """Randevu takip sekmesi."""

    def __init__(self, parent):
        self.parent = parent
        self.driver = None
        self.monitor = None
        self._is_running = False

        self._create_widgets()

    def _create_widgets(self):
        """Widget'ları oluştur."""
        # Üst panel - Kontrol
        control_frame = ctk.CTkFrame(self.parent)
        control_frame.pack(fill="x", padx=10, pady=(10, 5))

        # Sol: Profil seçimi
        profile_frame = ctk.CTkFrame(control_frame, fg_color="transparent")
        profile_frame.pack(side="left", fill="x", expand=True, padx=10, pady=10)

        profile_label = ctk.CTkLabel(
            profile_frame, text="Aktif Profil:",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        profile_label.pack(side="left", padx=(0, 10))

        self.profile_var = ctk.StringVar(value="Profil Seçin")
        self.profile_menu = ctk.CTkOptionMenu(
            profile_frame,
            values=["Profil Seçin"],
            variable=self.profile_var,
            width=200
        )
        self.profile_menu.pack(side="left")

        refresh_btn = ctk.CTkButton(
            profile_frame, text="Yenile", width=70,
            command=self._refresh_profiles
        )
        refresh_btn.pack(side="left", padx=5)

        # Sağ: Başlat/Durdur butonu
        self.start_btn = ctk.CTkButton(
            control_frame, text="Taramayı Başlat",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=160, height=40,
            fg_color="#28a745", hover_color="#218838",
            command=self._toggle_monitoring
        )
        self.start_btn.pack(side="right", padx=10, pady=10)

        # Orta panel - Durum
        status_frame = ctk.CTkFrame(self.parent)
        status_frame.pack(fill="x", padx=10, pady=5)

        # Durum göstergesi
        status_inner = ctk.CTkFrame(status_frame, fg_color="transparent")
        status_inner.pack(fill="x", padx=15, pady=8)

        ctk.CTkLabel(
            status_inner, text="Durum:",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            status_inner, text="Bekleniyor",
            font=ctk.CTkFont(size=13),
            text_color="#ffc107"
        )
        self.status_label.pack(side="left", padx=10)

        # Son kontrol zamanı
        ctk.CTkLabel(
            status_inner, text="Son Kontrol:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(30, 0))

        self.last_check_label = ctk.CTkLabel(
            status_inner, text="-",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.last_check_label.pack(side="left", padx=5)

        # Kontrol sayacı
        ctk.CTkLabel(
            status_inner, text="Kontrol:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(30, 0))

        self.check_count_label = ctk.CTkLabel(
            status_inner, text="0",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.check_count_label.pack(side="left", padx=5)

        # Alt panel - Log
        log_frame = ctk.CTkFrame(self.parent)
        log_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        log_header = ctk.CTkFrame(log_frame, fg_color="transparent")
        log_header.pack(fill="x", padx=10, pady=(8, 0))

        ctk.CTkLabel(
            log_header, text="Canlı Log",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left")

        clear_log_btn = ctk.CTkButton(
            log_header, text="Temizle", width=70, height=25,
            font=ctk.CTkFont(size=11),
            fg_color="#6c757d", hover_color="#5a6268",
            command=self._clear_log
        )
        clear_log_btn.pack(side="right")

        self.log_textbox = ctk.CTkTextbox(
            log_frame,
            font=ctk.CTkFont(family="Consolas", size=12),
            state="disabled"
        )
        self.log_textbox.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        # İlk profil yükleme
        self._refresh_profiles()
        self._check_count = 0

    def _refresh_profiles(self):
        """Aktif profil listesini yenile."""
        profiles = get_active_profiles()
        if profiles:
            names = [f"{p['name']} ({p['id']})" for p in profiles]
            self.profile_menu.configure(values=names)
            self.profile_var.set(names[0])
        else:
            self.profile_menu.configure(values=["Profil bulunamadı"])
            self.profile_var.set("Profil bulunamadı")

    def _toggle_monitoring(self):
        """Monitoring başlat/durdur toggle."""
        if self._is_running:
            self.stop_monitoring()
        else:
            self._start_monitoring()

    def _start_monitoring(self):
        """Monitoring başlat."""
        # Profil kontrolü
        selected = self.profile_var.get()
        if "bulunamadı" in selected or "Seçin" in selected:
            messagebox.showwarning("Uyarı", "Lütfen bir profil seçin!")
            return

        # Config yükle
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
        except FileNotFoundError:
            messagebox.showerror("Hata", "config.json bulunamadı!")
            return

        # API key kontrolü
        if not config.get("capsolver_api_key"):
            messagebox.showwarning("Uyarı", "Ayarlar sekmesinden CapSolver API Key girin!")
            return

        # Profil bul
        profile_id = selected.split("(")[-1].rstrip(")")
        from utils.profile_manager import get_profile_by_id
        profile = get_profile_by_id(profile_id)

        if not profile:
            messagebox.showerror("Hata", "Profil bulunamadı!")
            return

        self._log("Tarayıcı başlatılıyor...")
        self._update_status("Başlatılıyor", "#ffc107")

        # Arka plan thread'inde başlat
        threading.Thread(
            target=self._run_bot,
            args=(config, profile),
            daemon=True
        ).start()

    def _run_bot(self, config, profile):
        """Bot'u arka plan thread'inde çalıştır."""
        try:
            # CapSolver extension konfigüre et
            capsolver_path = "capsolver/extension"
            configure_capsolver_extension(capsolver_path, config["capsolver_api_key"])

            # Tarayıcı başlat
            self.driver = create_browser(
                capsolver_extension_path=capsolver_path,
                headless=config.get("headless_mode", False)
            )

            self._log("Tarayıcı başlatıldı. Giriş yapılıyor...")
            self._update_status("Giriş yapılıyor", "#17a2b8")

            # Login
            success = login(
                self.driver,
                profile.get("email", ""),
                config.get("capsolver_api_key", ""),
                max_retries=config.get("max_retries", 3)
            )

            if not success:
                self._log("Giriş başarısız!")
                self._update_status("Giriş Başarısız", "#dc3545")
                self.parent.after(0, lambda: messagebox.showerror("Hata", "BLS giriş başarısız!"))
                return

            self._log("Giriş başarılı! Randevu taraması başlıyor...")
            self._is_running = True
            self.parent.after(0, lambda: self.start_btn.configure(
                text="Taramayı Durdur",
                fg_color="#dc3545",
                hover_color="#c82333"
            ))

            # Monitoring başlat
            self.monitor = AppointmentMonitor(
                driver=self.driver,
                config=config,
                profile=profile,
                on_slot_found=lambda slots: self._on_slot_found(slots, config, profile),
                on_status_change=lambda s: self._update_status(s),
                on_log=self._log
            )
            self.monitor.start()

        except Exception as e:
            self._log(f"Bot hatası: {e}")
            self._update_status("Hata", "#dc3545")
            logger.error(f"Bot başlatma hatası: {e}")

    def _on_slot_found(self, slots, config, profile):
        """Slot bulunduğunda çağrılır."""
        self._check_count = 0
        self._log(f"{'='*40}")
        self._log(f"RANDEVU SLOTU BULUNDU!")
        for slot in slots:
            self._log(f"  Tarih: {slot.get('date', '-')} | Saat: {slot.get('time', '-')}")
        self._log(f"{'='*40}")

        if config.get("auto_book", False) and slots:
            self._log("Otomatik randevu alma başlatılıyor...")
            book_appointment(self.driver, slots[0], profile, config)

    def stop_monitoring(self):
        """Monitoring durdur."""
        self._is_running = False

        if self.monitor:
            self.monitor.stop()
            self.monitor = None

        if self.driver:
            close_browser(self.driver)
            self.driver = None

        self.start_btn.configure(
            text="Taramayı Başlat",
            fg_color="#28a745",
            hover_color="#218838"
        )
        self._update_status("Durduruldu", "#6c757d")
        self._log("Tarama durduruldu.")

    def _log(self, message):
        """Log mesajı ekle (thread-safe)."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_line = f"[{timestamp}] {message}\n"

        self._check_count += 1

        def _update():
            self.log_textbox.configure(state="normal")
            self.log_textbox.insert("end", log_line)
            self.log_textbox.see("end")
            self.log_textbox.configure(state="disabled")
            self.last_check_label.configure(text=timestamp)
            self.check_count_label.configure(text=str(self._check_count))

        self.parent.after(0, _update)

    def _update_status(self, status, color=None):
        """Durum etiketini güncelle (thread-safe)."""
        color_map = {
            "Bekleniyor": "#ffc107",
            "Başlatılıyor": "#ffc107",
            "Tarıyor": "#17a2b8",
            "Giriş yapılıyor": "#17a2b8",
            "Yeniden giriş": "#fd7e14",
            "Slot Bulundu!": "#28a745",
            "Randevu Alındı!": "#28a745",
            "Durduruldu": "#6c757d",
            "Hata": "#dc3545",
            "Giriş Başarısız": "#dc3545",
        }
        if not color:
            color = color_map.get(status, "#ffc107")

        def _update():
            self.status_label.configure(text=status, text_color=color)

        self.parent.after(0, _update)

    def _clear_log(self):
        """Log alanını temizle."""
        self.log_textbox.configure(state="normal")
        self.log_textbox.delete("1.0", "end")
        self.log_textbox.configure(state="disabled")
        self._check_count = 0
        self.check_count_label.configure(text="0")
