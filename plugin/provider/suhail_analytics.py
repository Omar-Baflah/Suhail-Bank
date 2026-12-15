from dify_plugin import ToolProvider


class SuhailProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict) -> None:
        if credentials:
            raise ValueError("This local provider needs no credentials")
