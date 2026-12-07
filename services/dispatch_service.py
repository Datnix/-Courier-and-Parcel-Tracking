from uuid import uuid4

from database.connection import get_connection

from models.parcel import Parcel

from repositories.parcel_repository import ParcelRepository
from repositories.courier_repository import CourierRepository
from repositories.customer_repository import CustomerRepository

from services.pricing_service import PricingService


class DispatchService:
    @staticmethod
    def generate_tracking_number():

        return f"TRK-{uuid4().hex.upper()}"

    @staticmethod
    def create_parcel(
        customer_id,
        zone_id,
        receiver_name,
        receiver_phone,
        delivery_address,
        weight,
        service_type="standard",
        is_fragile=False,
    ):

        weight = PricingService.validate_weight(weight)

        service_type = PricingService.validate_service_type(service_type)

        if not receiver_name.strip():
            raise ValueError("Receiver name is required!")

        if not receiver_phone.strip():
            raise ValueError("Receiver phone is required!")

        if not delivery_address.strip():
            raise ValueError("Delivery address is required!")

        with get_connection() as conn:
            customer_repo = CustomerRepository(conn)
            parcel_repo = ParcelRepository(conn)

            customer = customer_repo.get_by_id(customer_id)

            if customer is None:
                raise ValueError("Customer not found!")

            zone = parcel_repo.get_zone_prices(zone_id)

            if zone is None:
                raise ValueError("Shipping zone not found!")

            price = PricingService.calculate_price(
                weight=weight,
                base_price=zone["base_price"],
                rate_per_kg=zone["rate_per_kg"],
                service_type=service_type,
            )

            parcel = Parcel(
                tracking_number=DispatchService.generate_tracking_number(),
                customer_id=customer_id,
                zone_id=zone_id,
                receiver_name=receiver_name.strip(),
                receiver_phone=receiver_phone.strip(),
                delivery_address=delivery_address.strip(),
                weight=weight,
                price=price,
                service_type=service_type,
                is_fragile=is_fragile,
            )

            return parcel_repo.create(parcel)

    @staticmethod
    def assign_courier(parcel_id, courier_id):

        with get_connection() as conn:
            parcel_repo = ParcelRepository(conn)
            courier_repo = CourierRepository(conn)

            parcel = parcel_repo.get_by_id(parcel_id, lock=True)

            if parcel is None:
                raise ValueError("Parcel not found!")

            if parcel.current_status != "created":
                raise ValueError("Parcel cannot be assigned!")

            if parcel.is_assigned():
                raise ValueError("Parcel already assigned!")

            courier = courier_repo.get_by_id(courier_id, lock=True)

            if courier is None:
                raise ValueError("Courier not found!")

            if not courier.is_active:
                raise ValueError("Courier is not active!")

            if courier.zone_id != parcel.zone_id:
                raise ValueError("Courier and parcel zones do not match!")

            active_parcels = courier_repo.count_active_parcels(courier_id)

            if active_parcels >= 10:
                raise ValueError("Courier has reached maximum capacity!")

            assigned = parcel_repo.assign_courier(parcel_id, courier_id)

            if not assigned:
                raise ValueError("Assignment failed!")

            return parcel_repo.get_by_id(parcel_id)

    @staticmethod
    def get_available_couriers(zone_id):

        with get_connection() as conn:
            courier_repo = CourierRepository(conn)

            couriers = courier_repo.get_by_zone(zone_id)

            available = []

            for courier in couriers:
                active_parcels = courier_repo.count_active_parcels(courier.courier_id)

                if courier.can_accept_parcel(zone_id, active_parcels):
                    available.append(
                        {
                            "courier_id": courier.courier_id,
                            "name": courier.full_name,
                            "active_parcels": active_parcels,
                            "available_capacity": 10 - active_parcels,
                        }
                    )

            return sorted(available, key=lambda courier: courier["active_parcels"])

    @staticmethod
    def get_pending_parcels():

        with get_connection() as conn:
            parcel_repo = ParcelRepository(conn)

            return parcel_repo.get_unassigned()

    @staticmethod
    def auto_assign_courier(parcel_id):

        with get_connection() as conn:
            parcel_repo = ParcelRepository(conn)

            parcel = parcel_repo.get_by_id(parcel_id)

            if parcel is None:
                raise ValueError("Parcel not found!")

            zone_id = parcel.zone_id

        couriers = DispatchService.get_available_couriers(zone_id)

        if not couriers:
            raise ValueError("No available couriers in this zone!")

        selected_courier = couriers[0]

        return DispatchService.assign_courier(parcel_id, selected_courier["courier_id"])
