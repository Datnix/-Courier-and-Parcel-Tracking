from decimal import Decimal
from zoneinfo import ZoneInfo


class Transformer:
    VALID_STATUSES = {"created", "picked", "in_transit", "delivered", "returned"}

    VALID_SERVICES = {"standard", "express"}

    UTC = ZoneInfo("UTC")

    @staticmethod
    def validate_data(data):

        parcels = data["parcels"]
        history = data["status_log"]
        couriers = data["couriers"]
        zones = data["zones"]
        attempts = data["delivery_attempts"]

        if parcels["parcel_id"].duplicated().any():
            raise ValueError("Duplicate parcel IDs!")

        if parcels["tracking_number"].duplicated().any():
            raise ValueError("Duplicate tracking numbers!")

        if history["log_id"].duplicated().any():
            raise ValueError("Duplicate status events!")

        if not parcels["current_status"].isin(Transformer.VALID_STATUSES).all():
            raise ValueError("Invalid parcel status!")

        if not history["status"].isin(Transformer.VALID_STATUSES).all():
            raise ValueError("Invalid historical status!")

        if not parcels["service_type"].isin(Transformer.VALID_SERVICES).all():
            raise ValueError("Invalid service type!")

        for weight in parcels["weight"]:
            if weight is None or weight <= 0 or weight > 30:
                raise ValueError("Invalid parcel weight!")

        for price in parcels["price"]:
            if price is None or price < 0:
                raise ValueError("Invalid parcel price!")

        parcel_ids = set(parcels["parcel_id"])

        zone_ids = set(zones["zone_id"])

        courier_ids = set(couriers["courier_id"])

        if not set(parcels["zone_id"]).issubset(zone_ids):
            raise ValueError("Invalid parcel zone reference!")

        if not set(history["parcel_id"]).issubset(parcel_ids):
            raise ValueError("Orphan status events!")

        if not set(attempts["parcel_id"]).issubset(parcel_ids):
            raise ValueError("Orphan delivery attempts!")

        for courier_id in parcels["courier_id"]:
            if courier_id is not None:
                if courier_id not in courier_ids:
                    raise ValueError("Invalid courier reference!")

        for courier_id in history["courier_id"]:
            if courier_id is not None:
                if courier_id not in courier_ids:
                    raise ValueError("Invalid event courier reference!")

        latest_status = {}

        for event in history.to_dict("records"):
            latest_status[event["parcel_id"]] = event["status"]

        for parcel in parcels.to_dict("records"):
            if latest_status.get(parcel["parcel_id"]) != parcel["current_status"]:
                raise ValueError(
                    f"Inconsistent status for parcel {parcel['parcel_id']}"
                )

        print("[VALIDATION] Data quality checks passed!")

    @staticmethod
    def get_date(timestamp):

        return timestamp.astimezone(Transformer.UTC).date()

    @staticmethod
    def create_dim_date(data):

        dates = set()

        for timestamp in data["parcels"]["created_at"]:
            dates.add(Transformer.get_date(timestamp))

        for timestamp in data["status_log"]["status_time"]:
            dates.add(Transformer.get_date(timestamp))

        return [
            (
                date,
                date.year,
                date.month,
                date.day,
                (date.month - 1) // 3 + 1,
                date.strftime("%B"),
                date.strftime("%A"),
            )
            for date in sorted(dates)
        ]

    @staticmethod
    def transform_all(data):

        Transformer.validate_data(data)

        result = {}

        result["dim_zone"] = [
            (row["zone_id"], row["zone_name"], row["base_price"], row["rate_per_kg"])
            for row in data["zones"].to_dict("records")
        ]

        result["dim_courier"] = [
            (row["courier_id"], row["full_name"], row["zone_id"], row["is_active"])
            for row in data["couriers"].to_dict("records")
        ]

        result["dim_date"] = Transformer.create_dim_date(data)

        result["dim_status"] = [
            ("created", False),
            ("picked", False),
            ("in_transit", False),
            ("delivered", True),
            ("returned", True),
        ]

        result["dim_service"] = [
            ("standard", Decimal("1.00")),
            ("express", Decimal("1.50")),
        ]

        # Aggregate delivery attempts

        attempt_counts = {}

        for row in data["delivery_attempts"].to_dict("records"):
            parcel_id = row["parcel_id"]

            counts = attempt_counts.setdefault(parcel_id, {"total": 0, "failed": 0})

            counts["total"] += 1

            if not row["is_successful"]:
                counts["failed"] += 1

        # Extract delivery and return timestamps

        delivered_times = {}
        returned_times = {}

        for row in data["status_log"].to_dict("records"):
            if row["status"] == "delivered":
                delivered_times.setdefault(row["parcel_id"], row["status_time"])

            elif row["status"] == "returned":
                returned_times.setdefault(row["parcel_id"], row["status_time"])

        # Build Fact Parcels

        result["fact_parcels"] = []

        for row in data["parcels"].to_dict("records"):
            parcel_id = row["parcel_id"]

            counts = attempt_counts.get(parcel_id, {"total": 0, "failed": 0})

            result["fact_parcels"].append(
                (
                    parcel_id,
                    row["tracking_number"],
                    row["courier_id"],
                    row["zone_id"],
                    Transformer.get_date(row["created_at"]),
                    row["current_status"],
                    row["service_type"],
                    row["weight"],
                    row["price"],
                    row["is_fragile"],
                    counts["total"],
                    counts["failed"],
                    row["created_at"],
                    delivered_times.get(parcel_id),
                    returned_times.get(parcel_id),
                )
            )

        # Build Fact Status Events

        result["fact_status_events"] = [
            (
                row["log_id"],
                row["parcel_id"],
                row["courier_id"],
                row["status"],
                Transformer.get_date(row["status_time"]),
                row["status_time"],
            )
            for row in data["status_log"].to_dict("records")
        ]

        for name, rows in result.items():
            print(f"[TRANSFORM] {name}: {len(rows)} rows")

        return result
