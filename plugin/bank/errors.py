class Invalid(ValueError):
    """Public errors contain only controlled text, never raw request values."""

    def __init__(self, code: str, message: str, suggestions: list[str] | None = None):
        super().__init__(code)
        self.detail = {
            "code": code,
            "message": message,
            "suggestions": suggestions or [],
        }


def require(
    condition,
    code="INVALID_FILTER",
    message="Check supported fields and values with describe_dataset.",
    suggestions: list[str] | None = None,
):
    if not condition:
        raise Invalid(code, message, suggestions)
