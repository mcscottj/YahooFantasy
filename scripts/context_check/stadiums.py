"""NFL team → venue city / coordinates / dome flag for weather lookups."""

from __future__ import annotations

from typing import TypedDict


class StadiumInfo(TypedDict):
    city: str
    lat: float
    lon: float
    dome: bool
    name: str


# Stub map: outdoor vs dome used for weather gating; coords for Open-Meteo.
STADIUMS: dict[str, StadiumInfo] = {
    "ARI": {"city": "Glendale", "lat": 33.5276, "lon": -112.2626, "dome": True, "name": "State Farm Stadium"},
    "ATL": {"city": "Atlanta", "lat": 33.7553, "lon": -84.4006, "dome": True, "name": "Mercedes-Benz Stadium"},
    "BAL": {"city": "Baltimore", "lat": 39.2780, "lon": -76.6227, "dome": False, "name": "M&T Bank Stadium"},
    "BUF": {"city": "Orchard Park", "lat": 42.7738, "lon": -78.7870, "dome": False, "name": "Highmark Stadium"},
    "CAR": {"city": "Charlotte", "lat": 35.2258, "lon": -80.8528, "dome": False, "name": "Bank of America Stadium"},
    "CHI": {"city": "Chicago", "lat": 41.8623, "lon": -87.6167, "dome": False, "name": "Soldier Field"},
    "CIN": {"city": "Cincinnati", "lat": 39.0950, "lon": -84.5160, "dome": False, "name": "Paycor Stadium"},
    "CLE": {"city": "Cleveland", "lat": 41.5061, "lon": -81.6995, "dome": False, "name": "Huntington Bank Field"},
    "DAL": {"city": "Arlington", "lat": 32.7473, "lon": -97.0945, "dome": True, "name": "AT&T Stadium"},
    "DEN": {"city": "Denver", "lat": 39.7439, "lon": -105.0201, "dome": False, "name": "Empower Field at Mile High"},
    "DET": {"city": "Detroit", "lat": 42.3400, "lon": -83.0456, "dome": True, "name": "Ford Field"},
    "GB": {"city": "Green Bay", "lat": 44.5013, "lon": -88.0622, "dome": False, "name": "Lambeau Field"},
    "HOU": {"city": "Houston", "lat": 29.6847, "lon": -95.4107, "dome": True, "name": "NRG Stadium"},
    "IND": {"city": "Indianapolis", "lat": 39.7601, "lon": -86.1639, "dome": True, "name": "Lucas Oil Stadium"},
    "JAX": {"city": "Jacksonville", "lat": 30.3239, "lon": -81.6373, "dome": False, "name": "EverBank Stadium"},
    "KC": {"city": "Kansas City", "lat": 39.0489, "lon": -94.4839, "dome": False, "name": "GEHA Field at Arrowhead"},
    "LAC": {"city": "Inglewood", "lat": 33.9535, "lon": -118.3392, "dome": True, "name": "SoFi Stadium"},
    "LAR": {"city": "Inglewood", "lat": 33.9535, "lon": -118.3392, "dome": True, "name": "SoFi Stadium"},
    "LV": {"city": "Las Vegas", "lat": 36.0909, "lon": -115.1833, "dome": True, "name": "Allegiant Stadium"},
    "MIA": {"city": "Miami Gardens", "lat": 25.9580, "lon": -80.2389, "dome": False, "name": "Hard Rock Stadium"},
    "MIN": {"city": "Minneapolis", "lat": 44.9738, "lon": -93.2581, "dome": True, "name": "U.S. Bank Stadium"},
    "NE": {"city": "Foxborough", "lat": 42.0909, "lon": -71.2643, "dome": False, "name": "Gillette Stadium"},
    "NO": {"city": "New Orleans", "lat": 29.9511, "lon": -90.0812, "dome": True, "name": "Caesars Superdome"},
    "NYG": {"city": "East Rutherford", "lat": 40.8128, "lon": -74.0742, "dome": False, "name": "MetLife Stadium"},
    "NYJ": {"city": "East Rutherford", "lat": 40.8128, "lon": -74.0742, "dome": False, "name": "MetLife Stadium"},
    "PHI": {"city": "Philadelphia", "lat": 39.9008, "lon": -75.1675, "dome": False, "name": "Lincoln Financial Field"},
    "PIT": {"city": "Pittsburgh", "lat": 40.4468, "lon": -80.0158, "dome": False, "name": "Acrisure Stadium"},
    "SEA": {"city": "Seattle", "lat": 47.5952, "lon": -122.3316, "dome": False, "name": "Lumen Field"},
    "SF": {"city": "Santa Clara", "lat": 37.4030, "lon": -121.9700, "dome": False, "name": "Levi's Stadium"},
    "TB": {"city": "Tampa", "lat": 27.9759, "lon": -82.5033, "dome": False, "name": "Raymond James Stadium"},
    "TEN": {"city": "Nashville", "lat": 36.1665, "lon": -86.7713, "dome": False, "name": "Nissan Stadium"},
    "WAS": {"city": "Landover", "lat": 38.9077, "lon": -76.8645, "dome": False, "name": "Northwest Stadium"},
}


def get_stadium(nfl_team: str) -> StadiumInfo | None:
    """Return stadium info for an NFL team abbreviation, or None if unknown."""
    return STADIUMS.get(nfl_team.upper())
