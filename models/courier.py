from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Courier:
    full_name: str
    phone: str
    zone_id: int

    is_active: bool = True
    courier_id: Optional[int] = None
    created_at: Optional[datetime] = None

    # التحقق من إمكانية استلام شحنة ؟
    def can_accept_parcel(self, parcel_zone_id: int, active_parcels: int) -> bool:
        return (
            self.is_active
            and self.zone_id == parcel_zone_id
            and 0 <= active_parcels < 10
        )

    # حساب عدد الشحنات الإضافية التي يستطيع المندوب حملها
    def available_capacity(self, active_parcels: int) -> int:
        return max(0, 10 - active_parcels)
