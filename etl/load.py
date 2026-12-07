from database.connection import get_connection


class Loader:
    INSERT_QUERIES = {
        "dim_zone": """
            INSERT INTO warehouse.dim_zone (
                zone_id,
                zone_name,
                base_price,
                rate_per_kg
            )
            VALUES (%s, %s, %s, %s)
        """,
        "dim_courier": """
            INSERT INTO warehouse.dim_courier (
                courier_id,
                courier_name,
                zone_id,
                is_active
            )
            VALUES (%s, %s, %s, %s)
        """,
        "dim_date": """
            INSERT INTO warehouse.dim_date (
                date_id,
                year,
                month,
                day,
                quarter,
                month_name,
                day_name
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        "dim_status": """
            INSERT INTO warehouse.dim_status (
                status_name,
                is_completed
            )
            VALUES (%s, %s)
        """,
        "dim_service": """
            INSERT INTO warehouse.dim_service (
                service_type,
                price_multiplier
            )
            VALUES (%s, %s)
        """,
        "fact_parcels": """
            INSERT INTO warehouse.fact_parcels (
                parcel_id,
                tracking_number,
                courier_id,
                zone_id,
                date_id,
                status_name,
                service_type,
                weight,
                shipping_price,
                is_fragile,
                total_attempts,
                failed_attempts,
                created_at,
                delivered_at,
                returned_at
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
        """,
        "fact_status_events": """
            INSERT INTO warehouse.fact_status_events (
                event_id,
                parcel_id,
                courier_id,
                status_name,
                date_id,
                event_time
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """,
    }

    @staticmethod
    def load_all(data):

        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    TRUNCATE TABLE

                        warehouse.fact_status_events,
                        warehouse.fact_parcels,
                        warehouse.dim_courier,
                        warehouse.dim_zone,
                        warehouse.dim_date,
                        warehouse.dim_status,
                        warehouse.dim_service
                    """
                )

                for table_name, query in Loader.INSERT_QUERIES.items():
                    rows = data[table_name]

                    if rows:
                        cursor.executemany(query, rows)

                    print(f"[LOAD] {table_name}: {len(rows)} rows")

        print("[LOAD] Transaction committed successfully!")
