from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class StatusEntry:
    parcel_id: int
    status: str

    courier_id: Optional[int] = None
    notes: Optional[str] = None
    log_id: Optional[int] = None
    status_time: Optional[datetime] = None

    def is_final_status(self) -> bool:
        return self.status in ("delivered", "returned")

    def to_dict(self) -> dict:
        return {
            "log_id": self.log_id,
            "parcel_id": self.parcel_id,
            "courier_id": self.courier_id,
            "status": self.status,
            "notes": self.notes,
            "status_time": self.status_time,
        }
