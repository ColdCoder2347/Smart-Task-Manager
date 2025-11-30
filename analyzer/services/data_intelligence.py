"""
analyzer/services/data_intelligence.py

Provides working-day / holiday-aware utilities used by scoring.py.
Safe to use even if external holiday providers are unavailable.
"""

import datetime
import json
from functools import lru_cache

# Try importing requests and google libs but degrade gracefully
try:
    import requests
except Exception:
    requests = None

try:
    from googleapiclient.discovery import build
    from google.oauth2 import service_account
except Exception:
    build = None
    service_account = None

# -------------------------
# Weekends and defaults
# -------------------------
WEEKENDS = {5, 6}  # Saturday=5, Sunday=6

# You may override by providing a JSON holidays file (see JSONHolidayProvider)
DEFAULT_JSON_PATH = "holidays.json"


# -------------------------
# Providers
# -------------------------
class JSONHolidayProvider:
    def __init__(self, path=DEFAULT_JSON_PATH):
        self.path = path

    def get_holidays(self):
        try:
            with open(self.path, "r", encoding="utf8") as fh:
                data = json.load(fh)
            year = str(datetime.date.today().year)
            dates = data.get(year, []) if isinstance(data, dict) else data
            return {
                datetime.datetime.strptime(d, "%Y-%m-%d").date()
                for d in dates
            }
        except FileNotFoundError:
            return set()
        except Exception:
            return set()


class PublicHolidayAPIProvider:
    """
    Uses Nager.Date public holiday API when 'requests' is available.
    If requests is missing or call fails, returns empty set.
    """
    def __init__(self, country_code="IN"):
        self.country_code = country_code

    def get_holidays(self):
        if not requests:
            return set()
        try:
            year = datetime.date.today().year
            url = f"https://date.nager.at/api/v3/PublicHolidays/{year}/{self.country_code}"
            resp = requests.get(url, timeout=5)
            if resp.status_code != 200:
                return set()
            data = resp.json()
            return {datetime.datetime.strptime(h["date"], "%Y-%m-%d").date() for h in data}
        except Exception:
            return set()


class GoogleCalendarHolidayProvider:
    """
    Fetches from Google Calendar holidays. Requires service account JSON.
    If google libs or credentials are missing, returns empty set.
    """
    def __init__(self, creds_path="calendar_creds.json",
                 calendar_id="en.indian#holiday@group.v.calendar.google.com"):
        self.creds_path = creds_path
        self.calendar_id = calendar_id

    def get_holidays(self):
        if build is None or service_account is None:
            return set()
        try:
            SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
            creds = service_account.Credentials.from_service_account_file(self.creds_path, scopes=SCOPES)
            service = build("calendar", "v3", credentials=creds)

            now = datetime.datetime.utcnow().isoformat() + "Z"
            next_year = (datetime.datetime.utcnow().replace(year=datetime.datetime.utcnow().year + 1)
                         .isoformat() + "Z")

            events = service.events().list(
                calendarId=self.calendar_id,
                timeMin=now,
                timeMax=next_year,
                singleEvents=True,
                orderBy="startTime"
            ).execute()

            holidays = set()
            for ev in events.get("items", []):
                date_str = ev.get("start", {}).get("date")
                if date_str:
                    holidays.add(datetime.datetime.strptime(date_str, "%Y-%m-%d").date())
            return holidays
        except Exception:
            return set()


# -------------------------
# Combined provider (cached)
# -------------------------
class CombinedHolidayProvider:
    def __init__(self, providers=None):
        if providers is None:
            providers = [
                JSONHolidayProvider(),
                PublicHolidayAPIProvider(),
                GoogleCalendarHolidayProvider()
            ]
        self.providers = providers

    @lru_cache(maxsize=1)
    def get_holidays(self):
        holidays = set()
        for p in self.providers:
            try:
                holidays |= p.get_holidays()
            except Exception:
                # provider failure shouldn't break everything
                continue
        return holidays


_holiday_provider = CombinedHolidayProvider()


# -------------------------
# Core helpers (exported)
# -------------------------
def is_non_working_day(date_obj: datetime.date) -> bool:
    """True if weekend or holiday."""
    if date_obj is None:
        return False
    holidays = _holiday_provider.get_holidays()
    return date_obj.weekday() in WEEKENDS or date_obj in holidays


def next_working_day(date_obj: datetime.date) -> datetime.date:
    """Return the next working day (including date_obj if working)."""
    if date_obj is None:
        return None
    d = date_obj
    # Move forward until a working day is found
    while is_non_working_day(d):
        d = d + datetime.timedelta(days=1)
    return d


def working_days_between(start: datetime.date, end: datetime.date) -> int:
    """Count working days from start (inclusive) to end (inclusive)."""
    if start is None or end is None:
        return 0
    if start > end:
        return 0
    days = 0
    cur = start
    while cur <= end:
        if not is_non_working_day(cur):
            days += 1
        cur = cur + datetime.timedelta(days=1)
    return days


def calculate_urgency(deadline: datetime.date) -> float:
    """
    Returns an urgency measure scaled 0..100 (higher = more urgent).
    Overdue returns 100. No deadline returns 0.
    Uses working days (skips weekends/holidays).
    """
    if deadline is None:
        return 0.0

    today = datetime.date.today()
    adjusted_deadline = next_working_day(deadline)

    if adjusted_deadline < today:
        return 100.0

    days_left = working_days_between(today, adjusted_deadline)

    # Simple mapping: fewer working days → higher urgency
    if days_left <= 0:
        return 95.0
    if days_left == 1:
        return 90.0
    if days_left <= 3:
        return 75.0
    if days_left <= 5:
        return 55.0

    # otherwise scale down gently
    score = max(5.0, 100.0 - days_left * 4.0)
    return round(score, 2)


# Exported names
__all__ = [
    "is_non_working_day",
    "next_working_day",
    "working_days_between",
    "calculate_urgency",
]
