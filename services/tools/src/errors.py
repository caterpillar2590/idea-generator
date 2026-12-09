class ToolError(Exception):
    """Every failure the tool layer can return, with a stable machine-readable code."""

    def __init__(self, code: str, message: str, status: int = 400, **extra):
        super().__init__(message)
        self.code, self.message, self.status, self.extra = code, message, status, extra

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, **self.extra}}
