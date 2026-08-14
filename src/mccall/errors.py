from __future__ import annotations


class McCallError(Exception):
    def __init__(self, code: str, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def to_dict(self) -> dict[str, str]:
        value = {"code": self.code, "message": self.message}
        if self.hint:
            value["hint"] = self.hint
        return value
