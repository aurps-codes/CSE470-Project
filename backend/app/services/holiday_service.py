"""Public holidays from NagerAPI (F18), the third-party API of this feature.

NagerAPI is free and needs no key:
    GET https://date.nager.at/api/v3/PublicHolidays/{year}/{countryCode}
It answers with a JSON list like
    [{"date": "2027-02-21", "localName": "...", "name": "Language Martyrs' Day", "global": true, ...}]

Like email_service and ai_service, this file talks to an outside service and never
raises: if NagerAPI cannot be reached, scheduling still works, just without holidays.
Answers are saved in the public_holidays collection and reused for a few days.
"""

import json
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from app import config
from app.models import public_holiday as holiday_model
from app.models.public_holiday import PublicHolidayList

# When NagerAPI cannot be reached, wait this long before trying again,
# so pages do not keep waiting for a slow or broken connection
RETRY_AFTER = timedelta(minutes=10)
_last_failure = {}   # (country, year) -> time of the last failed call


def _ask_nager(year, country):
    """Return the holiday list from NagerAPI, or None if the call failed.
    An empty list means NagerAPI answered but has no holidays for this country and year."""
    url = config.NAGER_API_URL.format(year=year, country=country)
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "TutorNest/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=config.NAGER_TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return []        # NagerAPI does not cover this country or year
        print("NagerAPI request failed:", error)
        return None
    except Exception as error:
        print("NagerAPI request failed:", error)
        return None

    if body.strip() == "":
        return []            # 204 No Content: no holidays for this year

    holidays = []
    for item in json.loads(body):
        # Keep holidays for the whole country. Regional ones list the regions in "counties".
        if item.get("global") is False:
            continue
        holidays.append({"date": item["date"], "name": item["name"], "local_name": item.get("localName") or item["name"]})
    return holidays


def get_holidays(year, country=None):
    """Holidays of one year: (list, source).
    source is "nager" (just asked NagerAPI), "saved" (saved answer) or "unavailable"."""
    country = (country or config.HOLIDAY_COUNTRY).upper()
    saved = holiday_model.find(country, year)

    if saved is not None:
        age = datetime.now(timezone.utc) - saved["fetched_at"]
        if age < timedelta(days=config.HOLIDAY_CACHE_DAYS):
            return saved["holidays"], "saved"

    now = datetime.now(timezone.utc)
    failed_at = _last_failure.get((country, year))
    recently_failed = failed_at is not None and now - failed_at < RETRY_AFTER

    holidays = None if recently_failed else _ask_nager(year, country)
    if holidays is None:
        if not recently_failed:
            _last_failure[(country, year)] = now
        # NagerAPI is down: use the old saved answer if there is one
        if saved is not None:
            return saved["holidays"], "saved"
        return [], "unavailable"

    _last_failure.pop((country, year), None)

    holiday_model.save(PublicHolidayList(country, year, holidays))
    return holidays, "nager"


def holidays_between(first_date, last_date):
    """Holidays between two dates (both included), and where they came from.
    If one of the years could not be loaded, the source is "unavailable"."""
    items, sources = [], []
    for year in range(first_date.year, last_date.year + 1):
        holidays, source = get_holidays(year)
        sources.append(source)
        items += [h for h in holidays if first_date.isoformat() <= h["date"] <= last_date.isoformat()]

    for weakest in ("unavailable", "saved"):
        if weakest in sources:
            return items, weakest
    return items, "nager"


def holidays_by_date(first_date, last_date):
    """({"YYYY-MM-DD": "Holiday name"}, source) for the holidays between the two dates."""
    items, source = holidays_between(first_date, last_date)
    by_date = {}
    for holiday in items:
        if holiday["date"] in by_date:
            by_date[holiday["date"]] += ", " + holiday["name"]   # two holidays on one day
        else:
            by_date[holiday["date"]] = holiday["name"]
    return by_date, source