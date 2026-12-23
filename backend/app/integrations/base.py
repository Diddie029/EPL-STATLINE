class ProviderError(RuntimeError):
    pass


class ProviderAuthenticationError(ProviderError):
    pass


class ProviderUnavailableError(ProviderError):
    pass


class ProviderNotFoundError(ProviderUnavailableError):
    pass


class ProviderRateLimitError(ProviderError):
    pass
