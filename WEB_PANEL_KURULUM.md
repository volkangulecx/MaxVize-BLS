# BLS Bot — Web Panel Kurulum Rehberi

Bu proje artık iki parçadan oluşuyor:

- **`backend/`** → Railway'de çalışır (FastAPI + Selenium botu + Chrome + proxy)
- **`frontend/`** → Vercel'de çalışır (web panel)

Eski masaüstü uygulaması (`bot/`, `gui/`, `main.py`) **olduğu gibi duruyor**, yedek olarak kullanılabilir.

---

## 0. Ön hazırlık (1 kez)

1. **GitHub'a yükle:** Projeyi bir GitHub reposuna at. `backend/.gitignore` sayesinde `.env`, `data/`, `config.json` gibi gizli dosyalar **commit edilmez** — emin ol.
2. **CapSolver API anahtarını yenile:** Eski anahtar `config.json` içinde açıkta kaldığı için CapSolver panelinden yeni anahtar üretmeni öneririm.
3. **IPRoyal proxy bilgilerini hazırla:** `host`, `port`, `kullanıcı`, `şifre` (sticky session).

---

## 1. Backend → Railway

### 1.1 Servisi oluştur
1. [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo** → repoyu seç.
2. Railway, **Root Directory**'i `backend` olarak ayarla (Settings → Root Directory = `backend`).
3. Railway `Dockerfile`'ı otomatik algılar ve build eder.

### 1.2 Kalıcı disk (volume) ekle
Veritabanı/cookie/foto kalıcı olsun diye:
- Service → **Settings → Volumes → New Volume**
- Mount path: **`/app/data`**

### 1.3 Environment Variables (Settings → Variables)
`backend/.env.example` dosyasındaki tüm değişkenleri buraya gir:

| Değişken | Değer |
|---|---|
| `PANEL_PASSWORD` | Panele giriş şifren (güçlü seç) |
| `JWT_SECRET` | Uzun rastgele string (`openssl rand -hex 32`) |
| `CAPSOLVER_API_KEY` | Yeni CapSolver anahtarın |
| `PROXY_ENABLED` | `true` |
| `PROXY_HOST` | IPRoyal host |
| `PROXY_PORT` | IPRoyal port |
| `PROXY_USER` | IPRoyal kullanıcı |
| `PROXY_PASS` | IPRoyal şifre |
| `USE_VIRTUAL_DISPLAY` | `true` |
| `HEADLESS` | `false` |
| `DB_PATH` | `/app/data/blsbot.db` |
| `ALLOWED_ORIGINS` | Vercel panel adresin (örn. `https://blsbot-panel.vercel.app`) |

> `ALLOWED_ORIGINS`'i ilk başta `*` bırakabilirsin; Vercel adresini aldıktan sonra daralt.

### 1.4 Deploy & adres
- Build bitince Railway bir public URL verir: Settings → **Networking → Generate Domain**.
- Örn: `https://blsbot-backend.up.railway.app`
- Test: tarayıcıda `…/api/health` → `{"status":"ok"}` görmelisin.

---

## 2. Frontend → Vercel

1. `frontend/config.js` dosyasını aç, Railway adresini yaz:
   ```js
   window.BLS_API = "https://blsbot-backend.up.railway.app";
   ```
   (sonunda `/` olmayacak)
2. [vercel.com](https://vercel.com) → **Add New → Project** → GitHub repo'yu seç.
3. **Root Directory = `frontend`**, Framework Preset = **Other** (statik site).
4. Deploy. Vercel sana bir adres verir: `https://blsbot-panel.vercel.app`.
5. Bu adresi Railway'deki `ALLOWED_ORIGINS`'e ekle ve backend'i yeniden deploy et.

---

## 3. Kullanım

1. Vercel panel adresini aç → `PANEL_PASSWORD` ile giriş yap.
2. **Profiller** sekmesi → "Yeni Profil" → kişi bilgileri + fotoğraf ekle.
3. **Ayarlar** sekmesi → proxy ve CapSolver "🟢 Tanımlı" görünmeli; aralık/şehir/auto-book ayarla.
4. **Profiller** → tek tek "Başlat" veya üstten "Hepsini Başlat".
5. **Canlı Monitör** sekmesi → botun ne yaptığını gerçek zamanlı izle.

---

## 4. Önemli notlar & sınırlar

- **Bellek:** Her profil ayrı bir Chrome açar. Railway'in başlangıç planı düşük RAM'lidir; aynı anda **1-2 profilden fazlası** için planı yükseltmen gerekebilir (Chrome RAM canavarıdır).
- **Sticky proxy:** Tek IPRoyal sticky session'ı tüm profiller paylaşır. Profilleri **gerçekten ayrı IP'lerle** çalıştırmak istersen her profile ayrı proxy gerekir (ileride profil bazlı proxy alanı eklenebilir).
- **İlk testte BLS'i izle:** Datacenter şüphesi olursa loglarda "bot algılandı" görürsün. Proxy aktifken sorun olmamalı; olursa IPRoyal'de sticky süresini/lokasyonu kontrol et.
- **Element ID doğrulaması:** BLS arayüzü değişmiş olabilir. İlk canlı testte login ve dropdown adımlarını monitörden takip et; ID değişmişse `bot/login.py` ve `bot/appointment.py` güncellenir.
- **Lokal test:** `backend/` içinde `.env` oluştur (`.env.example`'dan kopyala), `pip install -r requirements.txt`, `python main.py` → `http://localhost:8000`. Frontend'i `config.js`'te `http://localhost:8000` yapıp `frontend/`'i basit bir statik sunucuyla aç.

---

## 5. Maliyet (yaklaşık)

| Servis | Aylık |
|---|---|
| Railway (Hobby, Chrome için) | ~5$ |
| Vercel (Hobby) | Ücretsiz |
| IPRoyal proxy | Senin mevcut aboneliğin |
| CapSolver | Kullanım başına |
