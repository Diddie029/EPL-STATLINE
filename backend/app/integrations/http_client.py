import time
from typing import Any

import httpx

from app.core.config import settings
from app.integrations.base import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderNotFoundError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)


class ProviderHTTPClient:
    def __init__(self, base_url: str, headers: dict[str, str] | None = None):
        self.base_url = base_url.rstrip("/") + "/"
        self.headers = headers or {}

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        last_error: Exception | None = None
        for attempt in range(settings.integration_retry_limit):
            try:
                with httpx.Client(
                    timeout=settings.integration_timeout_seconds,
                    headers=self.headers,
                ) as client:
                    response = client.get(
                        self.base_url + path.lstrip("/"),
                        params=params,
                    )
                if response.status_code in (401, 403):
                    raise ProviderAuthenticationError(
                        f"Provider authentication failed with HTTP {response.status_code}"
                    )
                if response.status_code == 429:
                    raise ProviderRateLimitError("Provider rate limit exceeded")
                if response.status_code == 404:
                    raise ProviderNotFoundError("Provider resource not found")
                if response.status_code >= 500:
                    raise ProviderUnavailableError(
                        f"Provider unavailable with HTTP {response.status_code}"
                    )
                if response.status_code >= 400:
                    raise ProviderError(
                        f"Provider request failed with HTTP {response.status_code}"
                    )
                try:
                    return response.json()
                except ValueError as exc:
                    raise ProviderError("Provider returned invalid JSON") from exc
            except httpx.TimeoutException as exc:
                last_error = exc
            except httpx.RequestError as exc:
                last_error = exc
            except (ProviderRateLimitError, ProviderUnavailableError, ProviderAuthenticationError):
                raise
            if attempt < settings.integration_retry_limit - 1:
                time.sleep(settings.integration_retry_backoff_seconds * (2**attempt))
        raise ProviderUnavailableError("Provider request timed out or could not connect") from last_error
