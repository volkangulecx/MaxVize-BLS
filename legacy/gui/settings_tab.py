import json
import os
import customtkinter as ctk
from tkinter import messagebox
from utils.logger import logger

CONFIG_FILE = "config.json"


class SettingsTab:
    """Ayarlar sekmesi."""

    def __init__(self, parent):
        self.parent = parent
        self.config = self._load_config()
        self._create_widgets()

    def _load_config(self):
        """Config dosyasını yükle."""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "capsolver_api_key": "",
            "check_interval_seconds": 15,
            "target_city": "Istanbul",
            "notification_sound": True,
            "auto_book": True,
            "max_retries": 3,
            "headless_mode": False,
        }

    def _save_config(self):
        """Config dosyasına kaydet."""
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=4, ensure_ascii=False)

    def _create_widgets(self):
        """Widget'ları oluştur."""
        # Scrollable frame
        scroll_frame = ctk.CTkScrollableFrame(self.parent)
        scroll_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # CapSolver Ayarları
        self._create_section(scroll_frame, "CapSolver Ayarları")

        api_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        api_frame.pack(fill="x", padx=20, pady=5)

        ctk.CTkLabel(api_frame, text="API Key:", anchor="w").pack(fill="x")
        self.api_key_entry = ctk.CTkEntry(
            api_frame, placeholder_text="CapSolver API Key girin...",
            show="*", width=400
        )
        self.api_key_entry.pack(fill="x", pady=(0, 5))
        if self.config.get("capsolver_api_key"):
            self.api_key_entry.insert(0, self.config["capsolver_api_key"])

        show_key_btn = ctk.CTkButton(
            api_frame, text="Göster/Gizle", width=100, height=25,
            font=ctk.CTkFont(size=11),
            command=self._toggle_api_key_visibility
        )
        show_key_btn.pack(anchor="w")

        # Tarama Ayarları
        self._create_section(scroll_frame, "Tarama Ayarları")

        scan_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        scan_frame.pack(fill="x", padx=20, pady=5)

        # Kontrol aralığı
        interval_row = ctk.CTkFrame(scan_frame, fg_color="transparent")
        interval_row.pack(fill="x", pady=3)

        ctk.CTkLabel(interval_row, text="Kontrol Aralığı (saniye):", width=200, anchor="w").pack(side="left")
        self.interval_entry = ctk.CTkEntry(interval_row, width=80)
        self.interval_entry.pack(side="left")
        self.interval_entry.insert(0, str(self.config.get("check_interval_seconds", 15)))

        # Max retry
        retry_row = ctk.CTkFrame(scan_frame, fg_color="transparent")
        retry_row.pack(fill="x", pady=3)

        ctk.CTkLabel(retry_row, text="Maksimum Deneme:", width=200, anchor="w").pack(side="left")
        self.retry_entry = ctk.CTkEntry(retry_row, width=80)
        self.retry_entry.pack(side="left")
        self.retry_entry.insert(0, str(self.config.get("max_retries", 3)))

        # Hedef şehir
        city_row = ctk.CTkFrame(scan_frame, fg_color="transparent")
        city_row.pack(fill="x", pady=3)

        ctk.CTkLabel(city_row, text="Hedef Şehir:", width=200, anchor="w").pack(side="left")
        self.city_var = ctk.StringVar(value=self.config.get("target_city", "Istanbul"))
        self.city_menu = ctk.CTkOptionMenu(
            city_row,
            values=["Istanbul", "Ankara", "Izmir", "Antalya"],
            variable=self.city_var,
            width=150
        )
        self.city_menu.pack(side="left")

        # Toggle Ayarları
        self._create_section(scroll_frame, "Genel Ayarlar")

        toggle_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        toggle_frame.pack(fill="x", padx=20, pady=5)

        # Otomatik randevu
        self.auto_book_var = ctk.BooleanVar(value=self.config.get("auto_book", True))
        auto_book_switch = ctk.CTkSwitch(
            toggle_frame, text="Otomatik Randevu Alma",
            variable=self.auto_book_var,
            onvalue=True, offvalue=False
        )
        auto_book_switch.pack(fill="x", pady=5)

        # Ses bildirimi
        self.sound_var = ctk.BooleanVar(value=self.config.get("notification_sound", True))
        sound_switch = ctk.CTkSwitch(
            toggle_frame, text="Ses Bildirimi",
            variable=self.sound_var,
            onvalue=True, offvalue=False
        )
        sound_switch.pack(fill="x", pady=5)

        # Headless mod
        self.headless_var = ctk.BooleanVar(value=self.config.get("headless_mode", False))
        headless_switch = ctk.CTkSwitch(
            toggle_frame, text="Headless Mod (Tarayıcı gizli)",
            variable=self.headless_var,
            onvalue=True, offvalue=False
        )
        headless_switch.pack(fill="x", pady=5)

        # Kaydet butonu
        save_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        save_frame.pack(fill="x", padx=20, pady=20)

        save_btn = ctk.CTkButton(
            save_frame, text="Ayarları Kaydet",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=40,
            fg_color="#28a745", hover_color="#218838",
            command=self._save_settings
        )
        save_btn.pack(fill="x")

    def _create_section(self, parent, title):
        """Bölüm başlığı oluştur."""
        section_label = ctk.CTkLabel(
            parent, text=title,
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w"
        )
        section_label.pack(fill="x", padx=10, pady=(15, 5))

        separator = ctk.CTkFrame(parent, height=2, fg_color="#444444")
        separator.pack(fill="x", padx=10, pady=(0, 5))

    def _toggle_api_key_visibility(self):
        """API key göster/gizle."""
        current = self.api_key_entry.cget("show")
        self.api_key_entry.configure(show="" if current == "*" else "*")

    def _save_settings(self):
        """Ayarları kaydet."""
        try:
            interval = int(self.interval_entry.get())
            if interval < 5:
                messagebox.showwarning("Uyarı", "Kontrol aralığı en az 5 saniye olmalıdır!")
                return
        except ValueError:
            messagebox.showerror("Hata", "Kontrol aralığı sayısal olmalıdır!")
            return

        try:
            max_retries = int(self.retry_entry.get())
        except ValueError:
            messagebox.showerror("Hata", "Maksimum deneme sayısal olmalıdır!")
            return

        self.config["capsolver_api_key"] = self.api_key_entry.get().strip()
        self.config["check_interval_seconds"] = interval
        self.config["max_retries"] = max_retries
        self.config["target_city"] = self.city_var.get()
        self.config["auto_book"] = self.auto_book_var.get()
        self.config["notification_sound"] = self.sound_var.get()
        self.config["headless_mode"] = self.headless_var.get()

        self._save_config()
        messagebox.showinfo("Başarılı", "Ayarlar kaydedildi!")
        logger.info("Ayarlar güncellendi.")
