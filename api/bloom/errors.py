class ResumeError(Exception):
    """A safe, client-facing failure. Arguments survive worker serialization."""

    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(code, message, status)
        self.code = code
        self.message = message
        self.status = status
