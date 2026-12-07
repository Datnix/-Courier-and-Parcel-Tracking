from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from database.connection import get_connection
from repositories.parcel_repository import ParcelRepository


class PricingService:
    MAX_WEIGHT = Decimal("30.00")
    EXPRESS_MULTIPLIER = Decimal("1.50")

    @staticmethod
    def validate_weight(weight):

        try:
            weight = Decimal(str(weight))

        except (InvalidOperation, ValueError, TypeError):
            raise ValueError("Invalid weight!")

        if not weight.is_finite():
            raise ValueError("Invalid weight!")

        if weight <= 0:
            raise ValueError("Weight must be greater than zero!")

        if weight > PricingService.MAX_WEIGHT:
            raise ValueError("Maximum weight is 30 KG!")

        rounded_weight = weight.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        if rounded_weight != weight:
            raise ValueError("Weight must have at most 2 decimal places!")

        return rounded_weight

    @staticmethod
    def validate_service_type(service_type):

        service_type = service_type.strip().lower()

        if service_type not in ("standard", "express"):
            raise ValueError("Invalid service type!")

        return service_type

    @staticmethod
    def calculate_price(weight, base_price, rate_per_kg, service_type="standard"):

        weight = PricingService.validate_weight(weight)

        service_type = PricingService.validate_service_type(service_type)

        base_price = Decimal(str(base_price))
        rate_per_kg = Decimal(str(rate_per_kg))

        price = base_price + (weight * rate_per_kg)

        if service_type == "express":
            price *= PricingService.EXPRESS_MULTIPLIER

        return price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def get_shipping_price(zone_id, weight, service_type="standard"):

        with get_connection() as conn:
            repository = ParcelRepository(conn)

            zone = repository.get_zone_prices(zone_id)

            if zone is None:
                raise ValueError("Shipping zone not found!")

            return PricingService.calculate_price(
                weight=weight,
                base_price=zone["base_price"],
                rate_per_kg=zone["rate_per_kg"],
                service_type=service_type,
            )
