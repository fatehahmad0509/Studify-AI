from datetime import date, datetime
from zoneinfo import ZoneInfo

# Günlük kota ve seri (streak) hesapları sunucu saatinden bağımsız, tek bir saat dilimine göre yapılır.
APP_TZ = ZoneInfo("Europe/Istanbul")


def today() -> date:
    return datetime.now(APP_TZ).date()
