from psycopg.rows import dict_row
from models.courier import Courier


class CourierRepository:
    def __init__(self, conn):

        self.conn = conn

    # Create Courier
    def create(self, courier: Courier):

        query = """
            INSERT INTO couriers
                (full_name, phone, zone_id, is_active)
            VALUES (%s, %s, %s, %s)
            RETURNING *;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                query,
                (courier.full_name, courier.phone, courier.zone_id, courier.is_active),
            )

            return Courier(**cursor.fetchone())

    # Get All Couriers
    def get_all(self):

        query = """
            SELECT *
            FROM couriers
            ORDER BY courier_id;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)

            return [Courier(**row) for row in cursor.fetchall()]

    # Get Courier By ID
    def get_by_id(self, courier_id: int, lock=False):

        query = """
            SELECT *
            FROM couriers
            WHERE courier_id = %s
        """

        if lock:
            query += " FOR UPDATE"

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (courier_id,))

            row = cursor.fetchone()

            return Courier(**row) if row else None

    # Get Active Couriers
    def get_active(self):

        query = """
            SELECT *
            FROM couriers
            WHERE is_active = TRUE
            ORDER BY courier_id;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query)

            return [Courier(**row) for row in cursor.fetchall()]

    # Get Couriers By Zone
    def get_by_zone(self, zone_id: int):

        query = """
            SELECT *
            FROM couriers
            WHERE zone_id = %s
              AND is_active = TRUE;
        """

        with self.conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, (zone_id,))

            return [Courier(**row) for row in cursor.fetchall()]

    # Count Active Parcels
    def count_active_parcels(self, courier_id: int):

        query = """
            SELECT COUNT(*)
            FROM parcels
            WHERE courier_id = %s
              AND current_status IN (
                  'created',
                  'picked',
                  'in_transit'
              );
        """

        with self.conn.cursor() as cursor:
            cursor.execute(query, (courier_id,))

            return cursor.fetchone()[0]

    # Activate or Deactivate Courier
    def set_active(self, courier_id: int, is_active: bool):

        query = """
            UPDATE couriers
            SET is_active = %s
            WHERE courier_id = %s;
        """

        with self.conn.cursor() as cursor:
            cursor.execute(query, (is_active, courier_id))

            return cursor.rowcount > 0
