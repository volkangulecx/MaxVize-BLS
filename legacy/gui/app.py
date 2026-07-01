import customtkinter as ctk
from gui.profile_tab import ProfileTab
from gui.monitor_tab import MonitorTab
from gui.settings_tab import SettingsTab
from utils.logger import logger


class BLSBotApp(ctk.CTk):
    """BLS Randevu Botu ana penceresi."""

    def __init__(self):
        super().__init__()

        # Pencere ayarları
        self.title("BLS Spain - Randevu Botu")
        self.geometry("1000x720")
        self.minsize(900, 600)

        # Tema
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Uygulama ikonu (varsa)
        try:
            self.iconbitmap("assets/icon.ico")
        except Exception:
            pass

        self._create_widgets()

        # Pencere kapatma olayı
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        logger.info("Uygulama başlatıldı.")

    def _create_widgets(self):
        """Ana widget'ları oluştur."""
        # Başlık
        header = ctk.CTkFrame(self, height=60, corner_radius=0)
        header.pack(fill="x", padx=0, pady=0)
        header.pack_propagate(False)

        title_label = ctk.CTkLabel(
            header,
            text="BLS Spain - Randevu Botu",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        title_label.pack(pady=15)

        # Tab View
        self.tabview = ctk.CTkTabview(self, corner_radius=10)
        self.tabview.pack(fill="both", expand=True, padx=15, pady=(5, 15))

        # Sekmeler
        self.tabview.add("Randevu Takip")
        self.tabview.add("Profiller")
        self.tabview.add("Ayarlar")

        # Sekme içerikleri
        self.monitor_tab = MonitorTab(self.tabview.tab("Randevu Takip"))
        self.profile_tab = ProfileTab(self.tabview.tab("Profiller"))
        self.settings_tab = SettingsTab(self.tabview.tab("Ayarlar"))

        # Varsayılan sekme
        self.tabview.set("Randevu Takip")

    def _on_closing(self):
        """Pencere kapatılırken temizlik yap."""
        logger.info("Uygulama kapatılıyor...")

        # Monitoring durdur
        if hasattr(self.monitor_tab, 'stop_monitoring'):
            self.monitor_tab.stop_monitoring()

        self.destroy()
