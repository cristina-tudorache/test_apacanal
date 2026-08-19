from __future__ import annotations
from dataclasses import dataclass
from datetime import date

@dataclass(slots=True, frozen=True)
class ClientInfo:
    id_client: int
    client_code: str
    client_name: str
    balance: float

@dataclass(slots=True, frozen=True)
class Invoice:
    number: str
    issue_date: date
    due_date: date
    value: float
    remaining: float
    invoice_id: str | None = None
    invoice_document_type: int = 1
    statement_document_type: int = 2

    @property
    def paid(self) -> bool:
        return self.remaining <= 0.005