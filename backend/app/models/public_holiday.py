from datetime import datetime, timezone

from app.models.database import public_holidays_collection


class PublicHolidayList:
    """The public holidays of one country for one year, as NagerAPI returned them (F18).

    They are saved so the app does not call NagerAPI on every page load,
    and still knows the holidays if NagerAPI is down for a while."""

    def __init__(self, country, year, holidays):
        self.country = country          # e.g. "BD"
        self.year = year                # e.g. 2027
        self.holidays = holidays        # [{"date": "2027-02-21", "name": "...", "local_name": "..."}]
        self.fetched_at = datetime.now(timezone.utc)

    def to_document(self):
        return {
            "country": self.country,
            "year": self.year,
            "holidays": self.holidays,
            "fetched_at": self.fetched_at,
        }


# Database operations for saved holidays

def find(country, year):
    return public_holidays_collection.find_one({"country": country, "year": year})


def save(holiday_list):
    # Replace the old answer for this country and year (or add it the first time)
    public_holidays_collection.replace_one(
        {"country": holiday_list.country, "year": holiday_list.year},
        holiday_list.to_document(),
        upsert=True,
    )