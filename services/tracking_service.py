from database.connection import get_connection

from models.status_entry import StatusEntry

from repositories.parcel_repository import ParcelRepository


class TrackingService:
    ALLOWED_TRANSITIONS = {
        "created": ["picked"],
        "picked": ["in_transit"],
        "in_transit": ["delivered", "returned"],
        "delivered": [],
        "returned": [],
    }

    @staticmethod
    def track_parcel(tracking_number):

        with get_connection() as conn:
            repository = ParcelRepository(conn)

            parcel = repository.get_by_tracking(tracking_number.strip().upper())

            if parcel is None:
                raise ValueError("Tracking number not found!")

            history = repository.get_history(parcel.parcel_id)

            return {"parcel": parcel, "history": history}

    @staticmethod
    def validate_transition(current_status, new_status):

        allowed = TrackingService.ALLOWED_TRANSITIONS.get(current_status, [])

        return new_status in allowed

    @staticmethod
    def _save_transition(repository, parcel, new_status, notes):

        if not TrackingService.validate_transition(parcel.current_status, new_status):
            raise ValueError(
                f"Cannot change status from {parcel.current_status} to {new_status}!"
            )

        updated = repository.update_status(
            parcel.parcel_id, parcel.current_status, new_status
        )

        if not updated:
            raise ValueError("Status update failed!")

        repository.add_status(
            StatusEntry(
                parcel_id=parcel.parcel_id,
                courier_id=parcel.courier_id,
                status=new_status,
                notes=notes,
            )
        )

        return repository.get_by_id(parcel.parcel_id)

    @staticmethod
    def update_status(parcel_id, courier_id, new_status, notes=None):

        new_status = new_status.strip().lower()

        if new_status not in ("picked", "in_transit"):
            raise ValueError("Use delivery attempt service for final statuses!")

        with get_connection() as conn:
            repository = ParcelRepository(conn)

            parcel = repository.get_by_id(parcel_id, lock=True)

            if parcel is None:
                raise ValueError("Parcel not found!")

            if parcel.courier_id is None:
                raise ValueError("Parcel has no assigned courier!")

            if parcel.courier_id != courier_id:
                raise ValueError("This courier is not assigned to the parcel!")

            return TrackingService._save_transition(
                repository, parcel, new_status, notes
            )

    @staticmethod
    def record_delivery_attempt(
        parcel_id, courier_id, is_successful, signature=None, failure_reason=None
    ):

        with get_connection() as conn:
            repository = ParcelRepository(conn)

            parcel = repository.get_by_id(parcel_id, lock=True)

            if parcel is None:
                raise ValueError("Parcel not found!")

            if parcel.courier_id != courier_id:
                raise ValueError("Invalid courier!")

            if parcel.current_status != "in_transit":
                raise ValueError("Parcel must be in transit!")

            attempts = repository.get_delivery_attempts(parcel_id)

            attempt_number = len(attempts) + 1

            if attempt_number > 2:
                raise ValueError("Maximum delivery attempts exceeded!")

            if is_successful:
                if parcel.is_fragile:
                    if not signature or not signature.strip():
                        raise ValueError("Signature is required for fragile parcels!")

            else:
                if not failure_reason or not failure_reason.strip():
                    raise ValueError("Failure reason is required!")

            attempt = repository.record_delivery_attempt(
                parcel_id=parcel_id,
                courier_id=courier_id,
                attempt_number=attempt_number,
                is_successful=is_successful,
                signature=signature if is_successful else None,
                failure_reason=failure_reason if not is_successful else None,
            )

            if is_successful:
                parcel = TrackingService._save_transition(
                    repository, parcel, "delivered", "Parcel delivered successfully"
                )

            elif attempt_number == 2:
                parcel = TrackingService._save_transition(
                    repository,
                    parcel,
                    "returned",
                    "Returned after two failed delivery attempts",
                )

            return {
                "parcel_id": parcel_id,
                "attempt_number": attempt_number,
                "is_successful": is_successful,
                "current_status": parcel.current_status,
                "attempt": attempt,
            }

    @staticmethod
    def get_parcel_history(parcel_id):

        with get_connection() as conn:
            repository = ParcelRepository(conn)

            return repository.get_history(parcel_id)
