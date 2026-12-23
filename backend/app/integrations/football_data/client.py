from app.core.config import settings
from app.integrations.http_client import ProviderHTTPClient


class FootballDataClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        key = api_key if api_key is not None else settings.football_data_api_key
        headers = {"X-Auth-Token": key} if key else {}
        self.http = ProviderHTTPClient(base_url or settings.football_data_base_url, headers)

    def competition(self) -> dict:
        return self.http.get("competitions/PL")

    def teams(self) -> dict:
        return self.http.get("competitions/PL/teams")

    def matches(self) -> dict:
        return self.http.get("competitions/PL/matches")

    def standings(self) -> dict:
        return self.http.get("competitions/PL/standings")

    def scorers(self) -> dict:
        return self.http.get("competitions/PL/scorers")
