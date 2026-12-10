# Studify 🚀

Studify, yapay zekâ destekli bir ders çalışma yardımcısıdır: notlardan flashcard ve quiz üretir, içerikleri özetler, fotoğraftaki soruları çözer ve oyunlaştırma (XP, seviye, günlük seri, lider tablosu) ile motivasyonu yüksek tutar.

---

## ✨ Özellikler

*   **Flashcard üretimi:** Metinden veya fotoğraftan (OCR) kartlar üretir. Kartlar sunucuda değil, **tarayıcının `localStorage`'ında** saklanır.
*   **Quiz:** Ders, seviye ve konuya göre çoktan seçmeli test üretir.
*   **Özetleyici:** Metni veya YouTube videosunu (altyazısı üzerinden) özetler.
*   **Soru çözücü:** Fotoğraftaki soruyu adım adım çözer.
*   **AI Koç:** Sohbet tabanlı ders koçu.
*   **Oyunlaştırma:** XP, seviye, günlük seri ve lider tablosu.
*   **Pomodoro zamanlayıcı:** Yalnızca tarayıcıda çalışır; seanslar kaydedilmez.
*   **Günlük kotalar:** FREE/PLUS planlarına göre sınırlar (`backend/quota_service.py`). PLUS'a yükseltme akışı yoktur; plan şimdilik veritabanından (`users.plan_type`) elle değiştirilir.
*   **Kimlik doğrulama:** JWT (bcrypt ile özetlenen parolalar).
*   **PWA:** Ana ekrana eklenebilir. Çevrimdışı mod yoktur.

---

## 🛠 Teknoloji

*   **Backend:** FastAPI (Python 3.11+), SQLAlchemy (async) + `asyncpg`
*   **Veritabanı:** PostgreSQL (Neon ile test edilmiştir)
*   **Yapay zekâ:** Google Gemini (`google-genai`), YouTube altyazıları için `youtube-transcript-api` (1.x)
*   **Kimlik doğrulama:** `python-jose` (JWT), `passlib` + `bcrypt`
*   **Frontend:** Tek dosyalık HTML/CSS/JS (`frontend/index.html`), FastAPI tarafından servis edilir

---

## 📂 Proje yapısı

```text
Studify-AI/
├── backend/
│   ├── main.py                  # Uygulama girişi, güvenlik başlıkları, hata yönetimi
│   ├── config.py                # Ortam değişkenleri (SECRET_KEY zorunlu)
│   ├── database.py, models.py   # Veritabanı bağlantısı ve modeller
│   ├── schemas.py               # İstek/yanıt şemaları ve girdi sınırları
│   ├── auth.py, dependencies.py # JWT ve mevcut kullanıcı
│   ├── quota_service.py         # Atomik günlük kota
│   ├── gamification_service.py  # XP, seviye, seri, lider tablosu
│   ├── gemini_service.py        # Gemini entegrasyonu ve çıktı doğrulama
│   ├── upload_utils.py          # Resim yükleme sınırları
│   ├── rate_limit.py            # Giriş/kayıt sınırlayıcı
│   ├── timeutil.py              # Tek saat dilimi (Europe/Istanbul)
│   └── routes/                  # auth, flashcards, quiz, summary, solver, coach, profile
├── frontend/                    # index.html, manifest.json, sw2.js, icons/
├── tests/                       # pytest testleri
├── changes.md                   # Denetim/değişiklik kaydı
├── pytest.ini
└── .env.example
```

---

## ⚙️ Kurulum

```bash
git clone https://github.com/fatehahmad0509/Studify-AI.git
cd Studify-AI

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cp .env.example .env               # ardından .env dosyasını doldurun
```

`.env` içinde en az şunlar gerekir:

| Değişken | Açıklama |
|---|---|
| `SECRET_KEY` | **Zorunlu**, en az 32 karakter. `python -c "import secrets; print(secrets.token_urlsafe(48))"` ile üretin. Zayıf/eksik değerle uygulama başlamaz. |
| `DATABASE_URL` | `postgresql+asyncpg://kullanici:parola@host/veritabani` (`postgres://` ve `postgresql://` da kabul edilir; `?sslmode=...` gibi parametreler yok sayılır). |
| `DATABASE_SSL` | Varsayılan `true`. Yerel SSL'siz PostgreSQL için `false` yapın. |
| `GEMINI_API_KEY` | Boş, `DUMMY_KEY` veya `your_gemini_api_key` bırakılırsa uygulama demo yanıtları döndürür. |
| `TRUSTED_PROXY_HOPS` | İsteğe bağlı. Ayarlanmazsa Render'da (`RENDER` değişkeni varsa) otomatik `1`, başka yerde `0`. Uygulamanın önündeki reverse proxy sayısı; kayıt sınırı için gerçek istemci IP'sini `X-Forwarded-For` üzerinden bulur. |
| `REGISTER_MAX_PER_HOUR` | İsteğe bağlı, varsayılan `5`. IP başına saatlik kayıt denemesi sınırı. |
| `CORS_ORIGINS` | İsteğe bağlı. Frontend başka bir origin'den servis edilecekse JSON listesi olarak verin; varsayılan: CORS kapalı. |

Çalıştırma (**repo kök dizininden**):

```bash
uvicorn backend.main:app --reload
```

Uygulama `http://127.0.0.1:8000` adresinde açılır. API dokümanı: `/docs`.

---

## 🧪 Testler

```bash
pip install -r backend/requirements-dev.txt
pytest
```

Testler geçici bir SQLite veritabanı ve demo Gemini modu kullanır; gerçek ağ çağrısı yapmaz.

---

## 🔒 Güvenlik notları

*   Giriş denemeleri e-posta başına 15 dakikada 10, IP başına 15 dakikada 30 başarısız deneme ile sınırlıdır. Sınırlayıcı bellek içidir (tek süreç); birden fazla instance varsa IP bazlı sınırlamayı reverse proxy'de yapın.
*   JWT, tarayıcıda `localStorage`'da tutulur ve 24 saat geçerlidir. "Çıkış" düğmesi `POST /api/auth/logout` ile kullanıcının tüm mevcut tokenlarını sunucuda geçersiz kılar (`users.token_version`); tek tek token iptali veya parola değişiminde otomatik iptal yoktur.
*   Yüklenen resimlerin türü yalnızca `Content-Type` başlığına göre değil, dosya başlığındaki magic byte'lara göre de doğrulanır (JPEG, PNG, WEBP, HEIC/HEIF).
*   Gemini çağrıları 60 sn ile sınırlıdır. İstek gövdesi sınırı (6 MB) yalnızca `Content-Length` olan isteklerde uygulanır; chunked istekler için reverse proxy'de de sınır koyun.
*   `GEMINI_API_KEY` yoksa uygulama demo modda açılır ve başlangıçta uyarı loglar; production'da gerçek anahtar verin.
*   Eski günlük kota satırları açılışta ve her 6 saatte bir silinir.
*   Kayıt denemeleri IP başına saatte 5 ile sınırlıdır (`REGISTER_MAX_PER_HOUR`); sınırlayıcı bellek içidir. Render dışında bir reverse proxy arkasındaysanız `TRUSTED_PROXY_HOPS` değerini proxy sayısına ayarlayın (Render'da otomatik `1`); aksi halde tüm kullanıcılar proxy IP'si altında tek sayılır.
*   Kayıt sırasında e-posta kullanımda ise 400 döner (e-posta doğrulaması yoktur).
*   `backend/requirements.txt` içinde `bcrypt==3.2.0` sabitlenmiştir (`passlib` ile uyumlu sürüm; yükseltmeden önce parola doğrulamasını test edin).
*   Şema değişiklikleri için migration aracı yoktur; `init_db` yalnızca eksik tabloları ve `users` sütunlarını ekler (mevcut veritabanlarında `token_version` sütunu açılışta otomatik eklenir; yalnızca PostgreSQL).

---

## ⚖️ Lisans

[PolyForm Noncommercial License 1.0.0](LICENSE). Kodu ticari olmayan amaçlarla okuyabilir, öğrenebilir ve kullanabilirsiniz; ticari kullanım yasaktır.
