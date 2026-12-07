import pandas as pd
from psycopg.rows import dict_row
from database.connection import get_connection


class Extractor:
    QUERIES = {
        "zones": """
            SELECT
                zone_id,
                zone_name,
                base_price,
                rate_per_kg
            FROM public.zones
        """,
        "couriers": """
            SELECT
                courier_id,
                full_name,
                zone_id,
                is_active
            FROM public.couriers
        """,
        "parcels": """
            SELECT
                parcel_id,
                tracking_number,
                courier_id,
                zone_id,
                current_status,
                service_type,
                weight,
                price,
                is_fragile,
                created_at
            FROM public.parcels
        """,
        "status_log": """
            SELECT
                log_id,
                parcel_id,
                courier_id,
                status,
                status_time
            FROM public.status_log
            ORDER BY status_time, log_id
        """,
        "delivery_attempts": """
            SELECT
                attempt_id,
                parcel_id,
                is_successful
            FROM public.delivery_attempts
        """,
    }

    @staticmethod
    def extract_all():

        datasets = {}

        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    SET TRANSACTION
                    ISOLATION LEVEL REPEATABLE READ,
                    READ ONLY
                    """
                )

                for name, query in Extractor.QUERIES.items():
                    cursor.execute(query)

                    rows = cursor.fetchall()

                    columns = [column.name for column in cursor.description]

                    datasets[name] = pd.DataFrame(rows, columns=columns, dtype=object)

                    print(f"[EXTRACT] {name}: {len(datasets[name])} rows")

        return datasets


if __name__ == "__main__":
    data = Extractor.extract_all()

    print(data["parcels"])
