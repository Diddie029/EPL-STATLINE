from app.core.config import settings
from app.integrations.http_client import ProviderHTTPClient


class FPLClient:
    def __init__(self, base_url: str | None = None):
        self.http = ProviderHTTPClient(base_url or settings.fpl_base_url)

    def bootstrap(self) -> dict:
        return self.http.get("bootstrap-static/")

    def fixtures(self, gameweek_id: int | None = None) -> list[dict]:
        params = {"event": gameweek_id} if gameweek_id is not None else None
        return self.http.get("fixtures/", params=params)

    def player_summary(self, player_id: int) -> dict:
        return self.http.get(f"element-summary/{player_id}/")

    def gameweek_live(self, gameweek_id: int) -> dict:
        return self.http.get(f"event/{gameweek_id}/live/")

    def manager(self, manager_id: int) -> dict:
        return self.http.get(f"entry/{manager_id}/")

    def manager_history(self, manager_id: int) -> dict:
        return self.http.get(f"entry/{manager_id}/history/")

    def manager_picks(self, manager_id: int, gameweek_id: int) -> dict:
        return self.http.get(f"entry/{manager_id}/event/{gameweek_id}/picks/")

    def manager_transfers(self, manager_id: int) -> list[dict]:
        return self.http.get(f"entry/{manager_id}/transfers/")
