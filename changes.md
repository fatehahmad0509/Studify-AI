# Değişiklik kaydı

## 2026-12-09 — Denetim düzeltmeleri
- BUG-001: Geçersiz (17 baytlık) PWA ikonları gerçek PNG'lerle değiştirildi (`frontend/icons/*`).
- BUG-002: Yanlış şifrede `/auth/*` 401'i artık oturumu kapatmıyor, sunucu mesajı gösteriliyor (`frontend/index.html`).
- BUG-003: `/docs` ve `/redoc` için CDN'e izin veren ayrı CSP (`backend/main.py`).
- SEC-001: `FailureLimiter` bellek sızıntısı için periyodik süpürme (`backend/rate_limit.py`).
- A11Y-001: Viewport'ta zoom engeli kaldırıldı.
- Temizlik: ölü CSS sınıfları, kullanılmayan `SW_VERSION`, yanıltıcı "Plus'a yükseltin" metni ve `API_BASE` yorumu.
- Testler: `tests/test_api.py` içine 2 regresyon testi eklendi. Sonuç: 19 passed.
