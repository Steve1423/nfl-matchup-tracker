"""NFL stadium coordinates, timezones, and roof metadata for weather lookups."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class StadiumInfo:
    name: str
    city: str
    state: str
    country: str
    lat: float
    lon: float
    timezone: str
    roof: str  # "Outdoor", "Dome", or "Retractable"


# Keyed by ESPN home team abbreviation (and fallback venue name aliases)
TEAM_STADIUMS: dict[str, StadiumInfo] = {
    "ARI": StadiumInfo("State Farm Stadium", "Glendale", "AZ", "USA", 33.5276, -112.2626, "America/Phoenix", "Retractable"),
    "ATL": StadiumInfo("Mercedes-Benz Stadium", "Atlanta", "GA", "USA", 33.7554, -84.4008, "America/New_York", "Retractable"),
    "BAL": StadiumInfo("M&T Bank Stadium", "Baltimore", "MD", "USA", 39.2780, -76.6227, "America/New_York", "Outdoor"),
    "BUF": StadiumInfo("Highmark Stadium", "Orchard Park", "NY", "USA", 42.7738, -78.7870, "America/New_York", "Outdoor"),
    "CAR": StadiumInfo("Bank of America Stadium", "Charlotte", "NC", "USA", 35.2258, -80.8528, "America/New_York", "Outdoor"),
    "CHI": StadiumInfo("Soldier Field", "Chicago", "IL", "USA", 41.8623, -87.6167, "America/Chicago", "Outdoor"),
    "CIN": StadiumInfo("Paycor Stadium", "Cincinnati", "OH", "USA", 39.0955, -84.5161, "America/New_York", "Outdoor"),
    "CLE": StadiumInfo("Huntington Bank Field", "Cleveland", "OH", "USA", 41.5061, -81.6995, "America/New_York", "Outdoor"),
    "DAL": StadiumInfo("AT&T Stadium", "Arlington", "TX", "USA", 32.7473, -97.0945, "America/Chicago", "Retractable"),
    "DEN": StadiumInfo("Empower Field at Mile High", "Denver", "CO", "USA", 39.7439, -105.0201, "America/Denver", "Outdoor"),
    "DET": StadiumInfo("Ford Field", "Detroit", "MI", "USA", 42.3400, -83.0456, "America/Detroit", "Dome"),
    "GB":  StadiumInfo("Lambeau Field", "Green Bay", "WI", "USA", 44.5013, -88.0622, "America/Chicago", "Outdoor"),
    "HOU": StadiumInfo("NRG Stadium", "Houston", "TX", "USA", 29.6847, -95.4107, "America/Chicago", "Retractable"),
    "IND": StadiumInfo("Lucas Oil Stadium", "Indianapolis", "IN", "USA", 39.7601, -86.1639, "America/Indiana/Indianapolis", "Retractable"),
    "JAX": StadiumInfo("EverBank Stadium", "Jacksonville", "FL", "USA", 30.3239, -81.6373, "America/New_York", "Outdoor"),
    "KC":  StadiumInfo("GEHA Field at Arrowhead Stadium", "Kansas City", "MO", "USA", 39.0489, -94.4839, "America/Chicago", "Outdoor"),
    "LV":  StadiumInfo("Allegiant Stadium", "Las Vegas", "NV", "USA", 36.0909, -115.1833, "America/Los_Angeles", "Dome"),
    "LAC": StadiumInfo("SoFi Stadium", "Inglewood", "CA", "USA", 33.9535, -118.3392, "America/Los_Angeles", "Dome"),
    "LAR": StadiumInfo("SoFi Stadium", "Inglewood", "CA", "USA", 33.9535, -118.3392, "America/Los_Angeles", "Dome"),
    "MIA": StadiumInfo("Hard Rock Stadium", "Miami Gardens", "FL", "USA", 25.9580, -80.2389, "America/New_York", "Outdoor"),
    "MIN": StadiumInfo("U.S. Bank Stadium", "Minneapolis", "MN", "USA", 44.9735, -93.2575, "America/Chicago", "Dome"),
    "NE":  StadiumInfo("Gillette Stadium", "Foxborough", "MA", "USA", 42.0909, -71.2643, "America/New_York", "Outdoor"),
    "NO":  StadiumInfo("Caesars Superdome", "New Orleans", "LA", "USA", 29.9511, -90.0812, "America/Chicago", "Dome"),
    "NYG": StadiumInfo("MetLife Stadium", "East Rutherford", "NJ", "USA", 40.8135, -74.0745, "America/New_York", "Outdoor"),
    "NYJ": StadiumInfo("MetLife Stadium", "East Rutherford", "NJ", "USA", 40.8135, -74.0745, "America/New_York", "Outdoor"),
    "PHI": StadiumInfo("Lincoln Financial Field", "Philadelphia", "PA", "USA", 39.9008, -75.1675, "America/New_York", "Outdoor"),
    "PIT": StadiumInfo("Acrisure Stadium", "Pittsburgh", "PA", "USA", 40.4468, -80.0158, "America/New_York", "Outdoor"),
    "SF":  StadiumInfo("Levi's Stadium", "Santa Clara", "CA", "USA", 37.4033, -121.9694, "America/Los_Angeles", "Outdoor"),
    "SEA": StadiumInfo("Lumen Field", "Seattle", "WA", "USA", 47.5952, -122.3316, "America/Los_Angeles", "Outdoor"),
    "TB":  StadiumInfo("Raymond James Stadium", "Tampa", "FL", "USA", 27.9759, -82.5033, "America/New_York", "Outdoor"),
    "TEN": StadiumInfo("Nissan Stadium", "Nashville", "TN", "USA", 36.1665, -86.7713, "America/Chicago", "Outdoor"),
    "WSH": StadiumInfo("Northwest Stadium", "Landover", "MD", "USA", 38.9076, -76.8645, "America/New_York", "Outdoor"),
}

# Neutral / international venues matched by substring on venue fullName or city
NEUTRAL_VENUES: dict[str, StadiumInfo] = {
    "wembley": StadiumInfo("Wembley Stadium", "London", "", "UK", 51.5560, -0.2795, "Europe/London", "Outdoor"),
    "tottenham": StadiumInfo("Tottenham Hotspur Stadium", "London", "", "UK", 51.6042, -0.0662, "Europe/London", "Outdoor"),
    "allianz arena": StadiumInfo("Allianz Arena", "Munich", "", "Germany", 48.2188, 11.6247, "Europe/Berlin", "Outdoor"),
    "deutsche bank": StadiumInfo("Deutsche Bank Park", "Frankfurt", "", "Germany", 50.0686, 8.6454, "Europe/Berlin", "Retractable"),
    "olympiastadion": StadiumInfo("Olympiastadion", "Berlin", "", "Germany", 52.5147, 13.2395, "Europe/Berlin", "Outdoor"),
    "bernabeu": StadiumInfo("Santiago Bernabeu", "Madrid", "", "Spain", 40.4530, -3.6883, "Europe/Madrid", "Retractable"),
    "azteca": StadiumInfo("Estadio Azteca", "Mexico City", "", "Mexico", 19.3029, -99.1505, "America/Mexico_City", "Outdoor"),
    "corinthians": StadiumInfo("Arena Corinthians", "Sao Paulo", "", "Brazil", -23.5453, -46.4742, "America/Sao_Paulo", "Outdoor"),
    "maracana": StadiumInfo("Estadio do Maracana", "Rio de Janeiro", "", "Brazil", -22.9121, -43.2302, "America/Sao_Paulo", "Outdoor"),
    "croke": StadiumInfo("Croke Park", "Dublin", "", "Ireland", 53.3607, -6.2512, "Europe/Dublin", "Outdoor"),
    "mcg": StadiumInfo("Melbourne Cricket Ground", "Melbourne", "", "Australia", -37.8200, 144.9834, "Australia/Melbourne", "Outdoor"),
}


def resolve_stadium(
    home_abbr: str,
    venue_name: str = "",
    venue_indoor: Optional[bool] = None,
) -> Optional[StadiumInfo]:
    """Resolve stadium metadata using neutral venue match first, then home team."""
    lower_venue = (venue_name or "").lower()
    for key, info in NEUTRAL_VENUES.items():
        if key in lower_venue:
            return info

    stadium = TEAM_STADIUMS.get(home_abbr.upper())
    if stadium and venue_indoor is True and stadium.roof == "Outdoor":
        return StadiumInfo(
            stadium.name,
            stadium.city,
            stadium.state,
            stadium.country,
            stadium.lat,
            stadium.lon,
            stadium.timezone,
            "Dome",
        )
    return stadium
