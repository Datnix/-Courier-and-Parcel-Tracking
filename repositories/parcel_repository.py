from psycopg.rows import dict_row

from models.parcel import Parcel
from models.status_entry import StatusEntry


class ParcelRepository:
    def __init__(self, conn):

        self.conn = conn

    # Create New Parcel
    def create(self, parcel: Parcel):

        query = """
            INSERT INTO parcels (
                tracking_number,
                customer_id,
                zone_id,
                receiver_name,
                receiver_phone,
                delivery_address,
                weight,
                price,
                service_type,
                is_fragile
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            RETURNING *;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                query,
                (
                    parcel.tracking_number,
                    parcel.customer_id,
                    parcel.zone_id,
                    parcel.receiver_name,
                    parcel.receiver_phone,
                    parcel.delivery_address,
                    parcel.weight,
                    parcel.price,
                    parcel.service_type,
                    parcel.is_fragile,
                ),
            )

            new_parcel = Parcel(**cursor.fetchone())

        self.add_status(
            StatusEntry(
                parcel_id=new_parcel.parcel_id,
                status="created",
                notes="Parcel created successfully",
            )
        )

        return new_parcel

    # Get All Parcels
    def get_all(self):

        query = """
            SELECT *
            FROM parcels
            ORDER BY created_at DESC;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)

            return [Parcel(**row) for row in cursor.fetchall()]

    # Get Parcel By ID
    def get_by_id(self, parcel_id: int, lock=False):

        query = """
            SELECT *
            FROM parcels
            WHERE parcel_id = %s
        """

        if lock:
            query += " FOR UPDATE"

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (parcel_id,))

            row = cursor.fetchone()

            return Parcel(**row) if row else None

    # Get Parcel By Tracking Number
    def get_by_tracking(self, tracking_number: str):

        query = """
            SELECT *
            FROM parcels
            WHERE tracking_number = %s;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (tracking_number,))

            row = cursor.fetchone()

            return Parcel(**row) if row else None

    # Get Parcels By Status
    def get_by_status(self, status: str):

        query = """
            SELECT *
            FROM parcels
            WHERE current_status = %s
            ORDER BY created_at DESC;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (status,))

            return [Parcel(**row) for row in cursor.fetchall()]

    # Get Parcels By Customer
    def get_by_customer(self, customer_id: int):

        query = """
            SELECT *
            FROM parcels
            WHERE customer_id = %s
            ORDER BY created_at DESC;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (customer_id,))

            return [Parcel(**row) for row in cursor.fetchall()]

    # Get Unassigned Parcels
    def get_unassigned(self):

        query = """
            SELECT *
            FROM parcels
            WHERE courier_id IS NULL
              AND current_status = 'created'
            ORDER BY
                CASE
                    WHEN service_type = 'express'
                    THEN 1
                    ELSE 2
                END,
                created_at;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)

            return [Parcel(**row) for row in cursor.fetchall()]

    # Assign Courier
    def assign_courier(self, parcel_id: int, courier_id: int):

        query = """
            UPDATE parcels
            SET courier_id = %s
            WHERE parcel_id = %s
              AND courier_id IS NULL
              AND current_status = 'created';
        """

        with self.conn.cursor() as cursor:
            cursor.execute(query, (courier_id, parcel_id))

            return cursor.rowcount > 0

    # Update Parcel Status
    def update_status(self, parcel_id: int, old_status: str, new_status: str):

        query = """
            UPDATE parcels
            SET current_status = %s
            WHERE parcel_id = %s
              AND current_status = %s;
        """

        with self.conn.cursor() as cursor:
            cursor.execute(query, (new_status, parcel_id, old_status))

            return cursor.rowcount > 0

    # Add Status Log
    def add_status(self, entry: StatusEntry):

        query = """
            INSERT INTO status_log (
                parcel_id,
                courier_id,
                status,
                notes
            )
            VALUES (%s, %s, %s, %s)
            RETURNING *;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                query, (entry.parcel_id, entry.courier_id, entry.status, entry.notes)
            )

            return StatusEntry(**cursor.fetchone())

    # Get Parcel Status History
    def get_history(self, parcel_id: int):

        query = """
            SELECT *
            FROM status_log
            WHERE parcel_id = %s
            ORDER BY status_time, log_id;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (parcel_id,))

            return [StatusEntry(**row) for row in cursor.fetchall()]

    # Get Zone Prices
    def get_zone_prices(self, zone_id: int):

        query = """
            SELECT base_price, rate_per_kg
            FROM zones
            WHERE zone_id = %s;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (zone_id,))

            return cursor.fetchone()

    # Get Delivery Attempts
    def get_delivery_attempts(self, parcel_id: int):

        query = """
            SELECT *
            FROM delivery_attempts
            WHERE parcel_id = %s
            ORDER BY attempt_number;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (parcel_id,))

            return cursor.fetchall()

    # Record Delivery Attempt
    def record_delivery_attempt(
        self,
        parcel_id,
        courier_id,
        attempt_number,
        is_successful,
        signature=None,
        failure_reason=None,
    ):

        query = """
            INSERT INTO delivery_attempts (
                parcel_id,
                courier_id,
                attempt_number,
                is_successful,
                receiver_signature,
                failure_reason
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING *;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                query,
                (
                    parcel_id,
                    courier_id,
                    attempt_number,
                    is_successful,
                    signature,
                    failure_reason,
                ),
            )

            return cursor.fetchone()
