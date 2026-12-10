from datetime import date, datetime
from zoneinfo import ZoneInfo

# Daily quota and streak calculations use a single time zone, independent of the server clock.
APP_TZ = ZoneInfo("Europe/Istanbul")


def today() -> date:
    return datetime.now(APP_TZ).date()
