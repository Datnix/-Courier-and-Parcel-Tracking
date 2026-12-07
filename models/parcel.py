from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime
from typing import Optional


@dataclass
class Parcel:
    tracking_number: str
    customer_id: int
    zone_id: int
    receiver_name: str
    receiver_phone: str
    delivery_address: str
    weight: Decimal
    price: Decimal

    service_type: str = "standard"
    is_fragile: bool = False
    current_status: str = "created"

    parcel_id: Optional[int] = None
    courier_id: Optional[int] = None
    created_at: Optional[datetime] = None

    # هل الشحنه سريعة ؟
    def is_express(self) -> bool:
        return self.service_type == "express"

    # هل الشحنة انتهت ؟
    def is_completed(self) -> bool:
        return self.current_status in ("delivered", "returned")

    # هل تم تعيين مندوب ؟
    def is_assigned(self) -> bool:
        return self.courier_id is not None

    # هل الشحنة تحتاج توقيعًا ؟
    def requires_signature(self) -> bool:
        return self.is_fragile
