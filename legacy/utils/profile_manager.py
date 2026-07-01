import json
import os
import uuid
from utils.logger import logger

PROFILES_FILE = "profiles.json"


def _load_profiles_data():
    """Profil dosyasını oku."""
    if not os.path.exists(PROFILES_FILE):
        return {"profiles": []}
    with open(PROFILES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_profiles_data(data):
    """Profil dosyasına yaz."""
    with open(PROFILES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def get_all_profiles():
    """Tüm profilleri döndür."""
    data = _load_profiles_data()
    return data.get("profiles", [])


def get_active_profiles():
    """Aktif profilleri döndür."""
    return [p for p in get_all_profiles() if p.get("active", True)]


def get_profile_by_id(profile_id):
    """ID'ye göre profil bul."""
    for p in get_all_profiles():
        if p["id"] == profile_id:
            return p
    return None


def add_profile(profile_data):
    """Yeni profil ekle."""
    data = _load_profiles_data()
    profile_data["id"] = str(uuid.uuid4())[:8]
    profile_data["active"] = True
    data["profiles"].append(profile_data)
    _save_profiles_data(data)
    logger.info(f"Profil eklendi: {profile_data.get('name', 'İsimsiz')} ({profile_data['id']})")
    return profile_data


def update_profile(profile_id, updated_data):
    """Profili güncelle."""
    data = _load_profiles_data()
    for i, p in enumerate(data["profiles"]):
        if p["id"] == profile_id:
            updated_data["id"] = profile_id
            data["profiles"][i] = updated_data
            _save_profiles_data(data)
            logger.info(f"Profil güncellendi: {profile_id}")
            return True
    return False


def delete_profile(profile_id):
    """Profili sil."""
    data = _load_profiles_data()
    data["profiles"] = [p for p in data["profiles"] if p["id"] != profile_id]
    _save_profiles_data(data)
    logger.info(f"Profil silindi: {profile_id}")


def toggle_profile_active(profile_id):
    """Profil aktif/pasif durumunu değiştir."""
    data = _load_profiles_data()
    for p in data["profiles"]:
        if p["id"] == profile_id:
            p["active"] = not p.get("active", True)
            _save_profiles_data(data)
            status = "aktif" if p["active"] else "pasif"
            logger.info(f"Profil {status} yapıldı: {profile_id}")
            return p["active"]
    return None
