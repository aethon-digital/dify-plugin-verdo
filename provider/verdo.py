from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from utils.client import VerdoClient, VerdoError


class VerdoProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        """Check the key with GET /api/zapier/auth/test, which changes nothing in Verdo."""
        try:
            VerdoClient(credentials.get("api_key", "")).request("GET", "/zapier/auth/test")
        except VerdoError as e:
            if e.status == 401:
                raise ToolProviderCredentialValidationError("Verdo rejected this API key.") from None
            if e.status == 403:
                raise ToolProviderCredentialValidationError(
                    "This Verdo workspace's plan has lapsed. Reactivate it in Verdo under Settings > Billing."
                ) from None
            if e.status is None or e.status >= 500 or e.status == 429:
                raise ToolProviderCredentialValidationError(
                    f"Could not check the key with Verdo: {e.message}"
                ) from None
            raise ToolProviderCredentialValidationError("Verdo rejected this API key.") from None
