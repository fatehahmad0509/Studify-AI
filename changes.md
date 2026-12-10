# Değişiklik kaydı

## 2026-12-09 — Denetim düzeltmeleri
- BUG-001: Geçersiz (17 baytlık) PWA ikonları gerçek PNG'lerle değiştirildi (`frontend/icons/*`).
- BUG-002: Yanlış şifrede `/auth/*` 401'i artık oturumu kapatmıyor, sunucu mesajı gösteriliyor (`frontend/index.html`).
- BUG-003: `/docs` ve `/redoc` için CDN'e izin veren ayrı CSP (`backend/main.py`).
- SEC-001: `FailureLimiter` bellek sızıntısı için periyodik süpürme (`backend/rate_limit.py`).
- A11Y-001: Viewport'ta zoom engeli kaldırıldı.
- Temizlik: ölü CSS sınıfları, kullanılmayan `SW_VERSION`, yanıltıcı "Plus'a yükseltin" metni ve `API_BASE` yorumu.
- Testler: `tests/test_api.py` içine 2 regresyon testi eklendi. Sonuç: 19 passed.

## 2026-12-09 — Denetim raporu düzeltmeleri
- SEC-C: Çıkışta JWT iptali. `users.token_version` sütunu, JWT'de `tv` talebi, `POST /api/auth/logout`; sürümü uyuşmayan tokenlar 401 alır (`models.py`, `database.py`, `dependencies.py`, `routes/auth_routes.py`, `frontend/index.html`). Not: CSP'deki `script-src 'unsafe-inline'` kaldırılmadı (inline script/onclick'ler yeniden yazılmalı).
- SEC-D: Resim yüklemede magic byte doğrulaması ve bildirilen türle uyum kontrolü (`backend/upload_utils.py`).
- BUG-A: Eski kota satırları 6 saatte bir arka plan görevi ile temizleniyor (`backend/main.py`, `backend/database.py`).
- DOC-001: Boş / yer tutucu `GEMINI_API_KEY` artık demo modu (`backend/gemini_service.py`); README güncellendi.
- Temizlik: `.gitignore`'daki ölü `!env.example`, kullanılmayan 5 HTML `id`.
- Testler: 4 yeni test (logout iptali, tür sahteciliği, magic byte, kota temizliği). Sonuç: 23 passed.

## 2026-12-09 — Doküman/arayüz tutarlılığı
- DOC-001: Kota doldu penceresindeki var olmayan "Plus Plan'a yükseltin" yönlendirmesi kaldırıldı (`frontend/index.html`). README'de yükseltme akışı olmadığı yazıyor.
- Testler: arayüz metni değişikliği; backend testleri etkilenmedi (önceki çalıştırma: 23 passed, bu değişiklikten sonra yeniden çalıştırılmadı).

- SEC-001: `POST /api/auth/register` için IP başına saatlik sınır (varsayılan 5). `TRUSTED_PROXY_HOPS` ile proxy arkasında `X-Forwarded-For` sondan okunur (`backend/rate_limit.py`, `config.py`, `routes/auth_routes.py`). Testler: 2 yeni test, toplam 25 passed.

## 2026-12-10 — Denetim düzeltmeleri (SEC-A/C, BUG-A)
- SEC-A: İstek gövdesi için 6 MB üst sınır; `Content-Length` bunu aşarsa 413 (`backend/main.py`). Not: `Content-Length` göndermeyen (chunked) istekler bu kontrolle yakalanmaz; proxy sınırı da önerilir.
- SEC-C: `POST /api/auth/login` için IP başına 15 dakikada 30 başarısız deneme sınırı eklendi (`backend/rate_limit.py`, `routes/auth_routes.py`). E-posta bazlı kilit korunuyor; bu kilitle hedefli kilitleme (lockout DoS) riski tamamen kalkmadı.
- BUG-A: Çıkışta `local_flashcards` temizleniyor (`frontend/index.html`).
- Temizlik: `gemini_service.py` içinde yanlış yerdeki yorum düzeltildi.
- Açık bırakılanlar: SEC-B (`TRUSTED_PROXY_HOPS` varsayılanı 0; proxy arkasında elle ayarlanmalı), SEC-D (Gemini timeout), SEC-E, SEC-F.
- Testler: 2 yeni test (`tests/test_api.py`). Sonuç: 27 passed.

## 2026-12-10 — Denetim turu 3 (yeni ID'ler: AUD3-*; eski SEC-A/C/D ve BUG-A etiketleri tekrar kullanılmıştı)
- AUD3-001: `GEMINI_API_KEY` eksikken demo moda sessiz düşme artık başlangıçta uyarı logluyor (`backend/gemini_service.py`). Fail-closed yapılmadı: mevcut dağıtımı bozabilir.
- AUD3-002: Gemini çağrılarına 60 sn timeout (`asyncio.wait_for`) (`backend/gemini_service.py`). Önceki "SEC-D (Gemini timeout)" bununla kapandı.
- AUD3-003: `TRUSTED_PROXY_HOPS=0` iken `X-Forwarded-For` görülürse tek seferlik uyarı logu (`backend/rate_limit.py`).
- AUD3-004: `Strict-Transport-Security` başlığı eklendi (`backend/main.py`).
- AUD3-005: Hiç bildirim gönderilmediği halde izin isteyen `Notification.requestPermission` kodu kaldırıldı (`frontend/index.html`).
- AUD3-006: README güvenlik/yapı bölümleri güncellendi (IP login sınırı, timeout, gövde sınırı notu, changes.md/pytest.ini).
- Açık: CSP `unsafe-inline` (satır içi onclick'ler), bağımlılık sabitleme/lockfile, 47 impeccable tasarım bulgusu (kontrast vb.) incelenmedi.

## 2026-12-10 — BUG-001 düzeltmesi (frontend geri yüklendi)
- BUG-001: `635894c` yalnızca bildirim izni kodunu kaldıracakken `frontend/index.html`'den 529 satır silmişti (flashcard, soru çözücü, özet, quiz, koç, OCR, flip kart, `refreshProfile`, `handleQuotaError`, `registerSW`). Dosya `ec4f41f` sürümünden geri yüklendi; yalnızca `Notification.requestPermission` bloğu çıkarıldı. Önceki AUD3-005 kaydı bu silmeyi yanlış tanımlıyordu.
- Testler: JS sözdizimi kontrolü (node --check) PASSED. Frontend için otomatik test yok; tarayıcıda denenmedi (NOT RUN).

## 2026-12-10 — ARCH-001 (proxy varsayılanı) ve bağımlılık sabitleme
- ARCH-001: `TRUSTED_PROXY_HOPS` ayarlanmamışsa Render'da (`RENDER` ortam değişkeni) otomatik 1 oluyor; aksi halde 0. Açıkça verilen değer her zaman önceliklidir. Böylece Render'da tüm kullanıcılar tek IP sayılıp kayıt/giriş sınırlarının siteyi kilitlemesi engellenir (`backend/config.py`, `.env.example`, `README.md`).
- Bağımlılıklar `==` ile sabitlendi; geçişli bağımlılıklar için `backend/requirements.lock` eklendi (Python 3.12.10 ile üretildi).
- Testler: yeni `test_proxy_hops_default_depends_on_render`; sonuç aşağıdaki çalıştırmada doğrulandı.

## 2026-12-10 — Denetim turu 4 (AUD4-*)
- AUD4-001 (MEDIUM): Oturum süresi dolunca (JWT 24 sa) `logout()` `local_flashcards`'ı da siliyordu; kartlar yalnızca tarayıcıda olduğundan kullanıcı kartlarını kaybediyordu. Artık yalnızca kullanıcı çıkışında silinir (`logout(clearCards)`), süre dolumunda korunur (`frontend/index.html`).
- AUD4-002 (MEDIUM): Açılışta `/profile/` herhangi bir hata verince (5xx, ağ, veritabanı cold start) token siliniyordu; kullanıcı gereksiz yere çıkış yapıyordu. Artık yalnızca 401'de çıkış yapılır, diğer hatalarda 3 sn arayla 5 kez tekrar denenir.
- AUD4-003: Hiç izin istenmediği için ölü olan `Notification` dalı Pomodoro'dan kaldırıldı.
- AUD4-004: README'deki yanlış "passlib 1.7.4 uyumu" ifadesi düzeltildi (requirements `passlib==1.9.6` sabitliyor).
- Önceki kayıttaki "sonuç aşağıdaki çalıştırmada doğrulandı" notu: bu turda `pytest` 28 passed.
- Testler: `pytest` 28 passed; `node --check` JS PASSED. Tarayıcıda denenmedi (NOT RUN).

## 2026-12-10 — BUG-005 (markdown çıktısı)
- BUG-005 (MEDIUM): `renderMarkdown` yeniden yazıldı (`frontend/index.html`). Önceden her liste maddesi ayrı `<ul>` + `<br>` üretiyordu, `2 * 3 * 4` gibi çarpma ifadeleri italiğe dönüşüyordu ve numaralı listeler desteklenmiyordu. Artık satır tabanlı ayrıştırma: gruplanmış `<ul>/<ol>`, yalnızca bitişik işaretli `*italik*`, kod aralıkları korunur. Girdi hâlâ önce `esc()` ile kaçışlanır.
- Testler: node ile 5 örnek girdi (liste, çarpma, numaralı liste, satır içi kod, XSS denemesi) PASSED; `node --check` PASSED. `pytest` ve tarayıcı testi NOT RUN.
