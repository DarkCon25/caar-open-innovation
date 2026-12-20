"""Local stand-in for a legacy insurance core; not a CAAR system connection."""
import time
from datetime import date
from uuid import uuid4

from app.core.config import settings


class SimulatedLegacyCore:
    def calculate_quote(self, internal: dict) -> dict:
        if settings.simulated_core_mode == "slow":
            time.sleep(settings.core_request_timeout_seconds * 3)
        if settings.simulated_core_mode == "unavailable":
            raise ConnectionError("Simulated Legacy Core unavailable")
        vehicle = internal["vehicle"]
        coverage = internal["coverage"]
        premium = 45000.0 + max(0, vehicle["fiscal_power"] - 6) * 2500
        if coverage == "TOUS_RISQUES": premium += 30000.0
        driver = internal["driver"]
        today = date.today()
        birth = date.fromisoformat(driver["birth_date"])
        licence = date.fromisoformat(driver["license_date"])
        age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        licensed_years = today.year - licence.year - ((today.month, today.day) < (licence.month, licence.day))
        if age < 25: premium += 5000.0
        if licensed_years < 2: premium += 3000.0
        return {"quote_id": str(uuid4()), "annual_premium": premium, "currency": "DZD"}
