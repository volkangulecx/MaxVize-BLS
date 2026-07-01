# BLS Bot — Otomatik Vize Randevu Sistemi

BLS Spain Türkiye (`turkey.blsspainglobal.com`) için otomatik randevu takip ve
alma botu. Web panel üzerinden çoklu profil yönetimi, canlı log izleme ve
otomatik randevu (auto-book) desteği vardır.

## Proje yapısı

```
BLSBOT/
├── backend/     → FastAPI + Selenium botu (Railway'de çalışır)
│   ├── bot/         Login, CAPTCHA, randevu tarama, form doldurma
│   ├── utils/       Logger, bildirim
│   ├── main.py      REST API + WebSocket (canlı log)
│   ├── manager.py   Profil bazlı tarayıcı/oturum yönetimi
│   ├── database.py  SQLite (profiller + ayarlar)
│   ├── Dockerfile   Chrome + Xvfb içeren imaj
│   └── .env.example Ortam değişkenleri şablonu
│
├── frontend/    → Statik web panel (Vercel'de çalışır)
│   ├── index.html   Panel arayüzü
│   ├── app.js       İstemci mantığı (auth, profiller, canlı monitör)
│   └── config.js    Backend adresi (deploy sonrası güncellenir)
│
├── capsolver/   → CapSolver Chrome extension (opsiyonel, CAPTCHA otomasyonu)
│
└── legacy/      → Eski masaüstü (tkinter) sürümü — YEDEK, deploy edilmez
```

## Mimari

```mermaid
flowchart LR
    U[Kullanıcı] -->|HTTPS| V[Vercel Panel<br/>frontend/]
    V -->|REST + WebSocket| R[Railway Backend<br/>backend/]
    R --> C[Chrome + undetected-chromedriver]
    C -->|IPRoyal sticky proxy| B[BLS Spain sitesi]
    C -->|CAPTCHA| CS[CapSolver]
    R --> DB[(SQLite<br/>profiller + ayarlar)]
```

## Hızlı başlangıç (lokal)

```bash
cd backend
copy .env.example .env      # değerleri doldur
pip install -r requirements.txt
python main.py              # http://localhost:8000
```

Frontend'i `config.js` lokalde otomatik `http://localhost:8000`'e bağlanır;
`frontend/index.html`'i bir statik sunucuyla (veya doğrudan tarayıcıda) aç.

## Deploy

Detaylı adımlar için **[WEB_PANEL_KURULUM.md](WEB_PANEL_KURULUM.md)**.
Özet: backend → Railway (root `backend`, volume `/app/data`), frontend → Vercel
(root `frontend`).

## Durum / yol haritası

- [x] Backend API (profiller, ayarlar, bot kontrol, canlı log)
- [x] Bot mantığı (login, CAPTCHA, tarama, form doldurma, foto yükleme)
- [x] Web panel (frontend)
- [x] Git reposu + secret hijyeni (.gitignore)
- [ ] GitHub'a push + Railway/Vercel deploy
- [ ] **BLS canlı doğrulama** (element ID'leri sitenin güncel HTML'iyle test edilmeli)
- [ ] Proxy + CapSolver ile uçtan uca canlı test

## Güvenlik notları

- `.env`, `config.json`, `profiles.json`, `data/`, `logs/` **git'e girmez**.
- CapSolver ve proxy bilgileri yalnızca ortam değişkenlerinde tutulur.
- Panel tek şifre + JWT ile korunur; deploy'da güçlü `PANEL_PASSWORD` ve
  `JWT_SECRET` kullan.
