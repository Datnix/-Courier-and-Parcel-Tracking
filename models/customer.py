from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Customer:
    full_name: str
    phone: str
    address: str

    email: Optional[str] = None
    customer_id: Optional[int] = None
    created_at: Optional[datetime] = None

    # إرجاع بيانات التواصل مع العميل
    def get_contact_info(self) -> dict:
        return {
            "full_name": self.full_name,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
        }

    # التحقق من وجود بريد إلكتروني
    def has_email(self) -> bool:
        return bool(self.email)
