from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class LLMError(Exception):
    provider: str
    message: str
    status_code: Optional[int] = None
    code: Optional[str] = None
    raw_response: Optional[Any] = None

    def __str__(self) -> str:
        base = f"[{self.provider}] {self.message}"
        if self.status_code is not None:
            base += f" (status={self.status_code})"
        if self.code:
            base += f" code={self.code}"
        return base
