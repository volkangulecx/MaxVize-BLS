import os
import shutil
import webbrowser
import customtkinter as ctk
from tkinter import messagebox, filedialog
from PIL import Image
from utils.profile_manager import (
    get_all_profiles, add_profile, delete_profile,
    toggle_profile_active, update_profile
)
from utils.logger import logger

PHOTOS_DIR = "photos"

BLS_REGISTER_URL = "https://turkey.blsspainglobal.com/Global/account/RegisterUser"


class ProfileTab:
    """Profil yönetim sekmesi."""

    def __init__(self, parent):
        self.parent = parent
        self._create_widgets()
        self._refresh_profile_list()

    def _create_widgets(self):
        """Widget'ları oluştur."""
        # Ana çerçeve - sol: form, sağ: liste
        main_frame = ctk.CTkFrame(self.parent, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=5, pady=5)

        # Sol panel - Form (scrollable)
        form_outer = ctk.CTkFrame(main_frame, width=380)
        form_outer.pack(side="left", fill="y", padx=(0, 10), pady=0)
        form_outer.pack_propagate(False)

        form_title = ctk.CTkLabel(
            form_outer, text="Yeni Profil Ekle",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        form_title.pack(pady=(10, 5))

        form_frame = ctk.CTkScrollableFrame(form_outer)
        form_frame.pack(fill="both", expand=True, padx=5, pady=(0, 5))

        # Uyarı notu
        warning_frame = ctk.CTkFrame(form_frame, fg_color="#2b2b00", corner_radius=8)
        warning_frame.pack(fill="x", padx=10, pady=(5, 5))

        warning_label = ctk.CTkLabel(
            warning_frame,
            text="Bu email ile BLS hesabinizin onceden\nolusturulmus olmasi gerekir!",
            text_color="#ffc107",
            font=ctk.CTkFont(size=11),
            justify="left"
        )
        warning_label.pack(padx=10, pady=(8, 4))

        register_btn = ctk.CTkButton(
            warning_frame,
            text="BLS Hesap Olustur",
            width=180, height=28,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#0d6efd", hover_color="#0b5ed7",
            command=lambda: webbrowser.open(BLS_REGISTER_URL)
        )
        register_btn.pack(padx=10, pady=(0, 8))

        # Form alanları - Kişisel Bilgiler
        self._create_form_section(form_frame, "Kişisel Bilgiler")

        self.entries = {}
        personal_fields = [
            ("first_name", "Ad"),
            ("last_name", "Soyad"),
            ("email", "Email"),
            ("phone", "Telefon"),
            ("birth_date", "Doğum Tarihi (YYYY-MM-DD)"),
        ]

        for key, label in personal_fields:
            lbl = ctk.CTkLabel(form_frame, text=label, anchor="w")
            lbl.pack(fill="x", padx=15, pady=(3, 0))
            entry = ctk.CTkEntry(form_frame, placeholder_text=label)
            entry.pack(fill="x", padx=15, pady=(0, 3))
            self.entries[key] = entry

        # Pasaport Bilgileri
        self._create_form_section(form_frame, "Pasaport Bilgileri")

        passport_fields = [
            ("passport_no", "Pasaport No"),
            ("ppt_issue_date", "Pasaport Veriliş Tarihi (YYYY-MM-DD)"),
            ("ppt_expiry_date", "Pasaport Bitiş Tarihi (YYYY-MM-DD)"),
            ("ppt_issue_place", "Pasaport Veriliş Yeri"),
        ]

        for key, label in passport_fields:
            lbl = ctk.CTkLabel(form_frame, text=label, anchor="w")
            lbl.pack(fill="x", padx=15, pady=(3, 0))
            entry = ctk.CTkEntry(form_frame, placeholder_text=label)
            entry.pack(fill="x", padx=15, pady=(0, 3))
            self.entries[key] = entry

        # Pasaport tipi dropdown
        ppt_type_label = ctk.CTkLabel(form_frame, text="Pasaport Tipi", anchor="w")
        ppt_type_label.pack(fill="x", padx=15, pady=(3, 0))
        self.passport_type_var = ctk.StringVar(value="Ordinary")
        self.passport_type_menu = ctk.CTkOptionMenu(
            form_frame,
            values=["Ordinary", "Diplomatic", "Service", "Special"],
            variable=self.passport_type_var
        )
        self.passport_type_menu.pack(fill="x", padx=15, pady=(0, 3))

        # Fotoğraf
        self._create_form_section(form_frame, "Profil Fotoğrafı")

        self.photo_path_var = ctk.StringVar(value="")

        photo_info = ctk.CTkLabel(
            form_frame,
            text="BLS randevu formunda istenen vesikalik\nfotograf (JPG/PNG, max 2MB)",
            text_color="gray",
            font=ctk.CTkFont(size=10),
            justify="left"
        )
        photo_info.pack(fill="x", padx=15, pady=(0, 3))

        photo_btn_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
        photo_btn_frame.pack(fill="x", padx=15, pady=(0, 3))

        self.photo_select_btn = ctk.CTkButton(
            photo_btn_frame,
            text="Fotograf Sec",
            width=140, height=28,
            font=ctk.CTkFont(size=11),
            fg_color="#0d6efd", hover_color="#0b5ed7",
            command=self._select_photo
        )
        self.photo_select_btn.pack(side="left", padx=(0, 5))

        self.photo_status_label = ctk.CTkLabel(
            photo_btn_frame,
            text="Secilmedi",
            text_color="gray",
            font=ctk.CTkFont(size=11),
            anchor="w"
        )
        self.photo_status_label.pack(side="left", fill="x", expand=True)

        # Fotoğraf önizleme
        self.photo_preview_label = ctk.CTkLabel(
            form_frame, text="",
            width=120, height=150
        )
        self.photo_preview_label.pack(padx=15, pady=(3, 5))

        # Randevu Bilgileri
        self._create_form_section(form_frame, "Randevu Bilgileri")

        # Vize kategorisi dropdown
        cat_label = ctk.CTkLabel(form_frame, text="Vize Kategorisi", anchor="w")
        cat_label.pack(fill="x", padx=15, pady=(3, 0))
        self.category_var = ctk.StringVar(value="Short Term")
        self.category_menu = ctk.CTkOptionMenu(
            form_frame,
            values=["Short Term", "Long Term", "National Visa"],
            variable=self.category_var
        )
        self.category_menu.pack(fill="x", padx=15, pady=(0, 3))

        # Vize tipi dropdown
        type_label = ctk.CTkLabel(form_frame, text="Vize Tipi", anchor="w")
        type_label.pack(fill="x", padx=15, pady=(3, 0))
        self.visa_type_var = ctk.StringVar(value="Tourism")
        self.visa_type_menu = ctk.CTkOptionMenu(
            form_frame,
            values=["Tourism", "Business", "Study", "Work", "Family", "Transit"],
            variable=self.visa_type_var
        )
        self.visa_type_menu.pack(fill="x", padx=15, pady=(0, 3))

        # Hedef şehir dropdown
        city_label = ctk.CTkLabel(form_frame, text="Hedef Şehir", anchor="w")
        city_label.pack(fill="x", padx=15, pady=(3, 0))
        self.city_var = ctk.StringVar(value="Istanbul")
        self.city_menu = ctk.CTkOptionMenu(
            form_frame,
            values=["Istanbul", "Ankara", "Izmir", "Antalya"],
            variable=self.city_var
        )
        self.city_menu.pack(fill="x", padx=15, pady=(0, 5))

        # Butonlar
        btn_frame = ctk.CTkFrame(form_outer, fg_color="transparent")
        btn_frame.pack(fill="x", padx=15, pady=10)

        self.add_btn = ctk.CTkButton(
            btn_frame, text="Profil Ekle",
            command=self._add_profile,
            fg_color="#28a745", hover_color="#218838"
        )
        self.add_btn.pack(fill="x", pady=2)

        self.clear_btn = ctk.CTkButton(
            btn_frame, text="Formu Temizle",
            command=self._clear_form,
            fg_color="#6c757d", hover_color="#5a6268"
        )
        self.clear_btn.pack(fill="x", pady=2)

        # Sağ panel - Profil listesi
        list_frame = ctk.CTkFrame(main_frame)
        list_frame.pack(side="right", fill="both", expand=True)

        list_title = ctk.CTkLabel(
            list_frame, text="Kayıtlı Profiller",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        list_title.pack(pady=(10, 5))

        # Scrollable profil listesi
        self.profile_list_frame = ctk.CTkScrollableFrame(list_frame)
        self.profile_list_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _select_photo(self):
        """Dosyadan fotoğraf seç."""
        file_path = filedialog.askopenfilename(
            title="Profil Fotoğrafı Seç",
            filetypes=[
                ("Resim Dosyaları", "*.jpg *.jpeg *.png *.bmp"),
                ("JPEG", "*.jpg *.jpeg"),
                ("PNG", "*.png"),
            ]
        )
        if not file_path:
            return

        # Dosya boyutu kontrolü (max 2MB)
        file_size = os.path.getsize(file_path) / (1024 * 1024)
        if file_size > 2:
            messagebox.showwarning("Uyarı", f"Fotoğraf boyutu {file_size:.1f}MB. Maksimum 2MB olmalıdır!")
            return

        self.photo_path_var.set(file_path)
        filename = os.path.basename(file_path)
        self.photo_status_label.configure(text=filename, text_color="#28a745")

        # Önizleme göster
        try:
            pil_image = Image.open(file_path)
            pil_image.thumbnail((120, 150))
            ctk_image = ctk.CTkImage(light_image=pil_image, dark_image=pil_image, size=pil_image.size)
            self.photo_preview_label.configure(image=ctk_image, text="")
            self.photo_preview_label._ctk_image = ctk_image  # Referans tut
        except Exception as e:
            logger.warning(f"Fotoğraf önizleme hatası: {e}")

    def _save_photo(self, profile_id, source_path):
        """Fotoğrafı photos/ klasörüne kopyala."""
        os.makedirs(PHOTOS_DIR, exist_ok=True)
        ext = os.path.splitext(source_path)[1]
        dest_path = os.path.join(PHOTOS_DIR, f"{profile_id}{ext}")
        shutil.copy2(source_path, dest_path)
        return dest_path

    def _create_form_section(self, parent, title):
        """Form bölüm başlığı oluştur."""
        label = ctk.CTkLabel(
            parent, text=title,
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w"
        )
        label.pack(fill="x", padx=15, pady=(10, 2))
        sep = ctk.CTkFrame(parent, height=1, fg_color="#555555")
        sep.pack(fill="x", padx=15, pady=(0, 5))

    def _add_profile(self):
        """Yeni profil ekle."""
        # Zorunlu alan kontrolü
        first_name = self.entries["first_name"].get().strip()
        last_name = self.entries["last_name"].get().strip()
        email = self.entries["email"].get().strip()

        if not first_name or not last_name or not email:
            messagebox.showwarning("Uyarı", "Ad, Soyad ve Email zorunludur!")
            return

        profile_data = {
            "name": f"{first_name} {last_name}",
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "phone": self.entries["phone"].get().strip(),
            "birth_date": self.entries["birth_date"].get().strip(),
            "passport_no": self.entries["passport_no"].get().strip(),
            "ppt_issue_date": self.entries["ppt_issue_date"].get().strip(),
            "ppt_expiry_date": self.entries["ppt_expiry_date"].get().strip(),
            "ppt_issue_place": self.entries["ppt_issue_place"].get().strip(),
            "passport_type": self.passport_type_var.get(),
            "visa_category": self.category_var.get(),
            "visa_type": self.visa_type_var.get(),
            "target_city": self.city_var.get(),
        }

        profile = add_profile(profile_data)

        # Fotoğraf kaydet
        photo_path = self.photo_path_var.get()
        if photo_path and os.path.exists(photo_path):
            saved_path = self._save_photo(profile["id"], photo_path)
            profile["photo_path"] = saved_path
            update_profile(profile["id"], profile)

        self._clear_form()
        self._refresh_profile_list()
        messagebox.showinfo("Başarılı", f"{first_name} {last_name} profili eklendi!")

    def _clear_form(self):
        """Form alanlarını temizle."""
        for entry in self.entries.values():
            entry.delete(0, "end")
        self.passport_type_var.set("Ordinary")
        self.category_var.set("Short Term")
        self.visa_type_var.set("Tourism")
        self.city_var.set("Istanbul")
        self.photo_path_var.set("")
        self.photo_status_label.configure(text="Secilmedi", text_color="gray")
        self.photo_preview_label.configure(image=None, text="")

    def _refresh_profile_list(self):
        """Profil listesini yenile."""
        # Mevcut widget'ları temizle
        for widget in self.profile_list_frame.winfo_children():
            widget.destroy()

        profiles = get_all_profiles()

        if not profiles:
            empty_label = ctk.CTkLabel(
                self.profile_list_frame,
                text="Henüz profil eklenmemiş.\nSol panelden yeni profil ekleyebilirsiniz.",
                text_color="gray"
            )
            empty_label.pack(pady=30)
            return

        for profile in profiles:
            self._create_profile_card(profile)

    def _create_profile_card(self, profile):
        """Profil kartı oluştur."""
        is_active = profile.get("active", True)
        border_color = "#28a745" if is_active else "#6c757d"

        card = ctk.CTkFrame(
            self.profile_list_frame,
            border_width=2,
            border_color=border_color,
            corner_radius=8
        )
        card.pack(fill="x", pady=4, padx=2)

        # Üst satır: İsim + durum
        top_row = ctk.CTkFrame(card, fg_color="transparent")
        top_row.pack(fill="x", padx=10, pady=(8, 2))

        name_label = ctk.CTkLabel(
            top_row,
            text=profile.get("name", "İsimsiz"),
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w"
        )
        name_label.pack(side="left")

        status_text = "Aktif" if is_active else "Pasif"
        status_color = "#28a745" if is_active else "#dc3545"
        status_label = ctk.CTkLabel(
            top_row, text=status_text,
            text_color=status_color,
            font=ctk.CTkFont(size=12)
        )
        status_label.pack(side="right")

        # Fotoğraf durumu
        has_photo = profile.get("photo_path") and os.path.exists(profile.get("photo_path", ""))
        photo_indicator = ctk.CTkLabel(
            top_row,
            text="Foto: OK" if has_photo else "Foto: YOK",
            text_color="#28a745" if has_photo else "#ffc107",
            font=ctk.CTkFont(size=10)
        )
        photo_indicator.pack(side="right", padx=(0, 10))

        # Alt satır: Detaylar
        info_text = f"{profile.get('email', '')} | {profile.get('target_city', '')} | {profile.get('visa_type', '')}"
        info_label = ctk.CTkLabel(
            card, text=info_text,
            text_color="gray", anchor="w",
            font=ctk.CTkFont(size=11)
        )
        info_label.pack(fill="x", padx=10, pady=(0, 2))

        # Butonlar
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=10, pady=(0, 8))

        toggle_text = "Pasif Yap" if is_active else "Aktif Yap"
        toggle_btn = ctk.CTkButton(
            btn_row, text=toggle_text, width=80, height=28,
            font=ctk.CTkFont(size=11),
            command=lambda pid=profile["id"]: self._toggle_profile(pid)
        )
        toggle_btn.pack(side="left", padx=(0, 5))

        delete_btn = ctk.CTkButton(
            btn_row, text="Sil", width=60, height=28,
            font=ctk.CTkFont(size=11),
            fg_color="#dc3545", hover_color="#c82333",
            command=lambda pid=profile["id"], pname=profile.get("name", ""): self._delete_profile(pid, pname)
        )
        delete_btn.pack(side="left")

    def _toggle_profile(self, profile_id):
        """Profil aktif/pasif durumunu değiştir."""
        toggle_profile_active(profile_id)
        self._refresh_profile_list()

    def _delete_profile(self, profile_id, name):
        """Profili sil."""
        if messagebox.askyesno("Onay", f"{name} profilini silmek istediğinize emin misiniz?"):
            delete_profile(profile_id)
            self._refresh_profile_list()
