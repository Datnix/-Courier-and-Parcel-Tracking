-- SQLBook: Code
CREATE SCHEMA IF NOT EXISTS warehouse;

CREATE TABLE IF NOT EXISTS warehouse.dim_zone (

    zone_id INT PRIMARY KEY,

    zone_name VARCHAR(100) NOT NULL,

    base_price NUMERIC(10, 2),

    rate_per_kg NUMERIC(10, 2)

);

CREATE TABLE IF NOT EXISTS warehouse.dim_courier (

    courier_id INT PRIMARY KEY,

    courier_name VARCHAR(150) NOT NULL,

    zone_id INT REFERENCES warehouse.dim_zone(zone_id),

    is_active BOOLEAN

);

CREATE TABLE IF NOT EXISTS warehouse.dim_date (

    date_id DATE PRIMARY KEY,

    year INT NOT NULL,

    month INT NOT NULL,

    day INT NOT NULL,

    quarter INT NOT NULL,

    month_name VARCHAR(20),

    day_name VARCHAR(20)

);

CREATE TABLE IF NOT EXISTS warehouse.dim_status (

    status_name VARCHAR(20) PRIMARY KEY,

    is_completed BOOLEAN NOT NULL

);

CREATE TABLE IF NOT EXISTS warehouse.dim_service (

    service_type VARCHAR(20) PRIMARY KEY,

    price_multiplier NUMERIC(4, 2) NOT NULL

);

CREATE TABLE IF NOT EXISTS warehouse.fact_parcels (

    parcel_id INT PRIMARY KEY,

    tracking_number VARCHAR(50) UNIQUE NOT NULL,

    courier_id INT
        REFERENCES warehouse.dim_courier(courier_id),

    zone_id INT
        REFERENCES warehouse.dim_zone(zone_id),

    date_id DATE
        REFERENCES warehouse.dim_date(date_id),

    status_name VARCHAR(20)
        REFERENCES warehouse.dim_status(status_name),

    service_type VARCHAR(20)
        REFERENCES warehouse.dim_service(service_type),

    weight NUMERIC(6, 2),

    shipping_price NUMERIC(10, 2),

    is_fragile BOOLEAN,

    total_attempts INT NOT NULL DEFAULT 0,

    failed_attempts INT NOT NULL DEFAULT 0,

    created_at TIMESTAMPTZ NOT NULL,

    delivered_at TIMESTAMPTZ,

    returned_at TIMESTAMPTZ,

    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP

);

CREATE TABLE IF NOT EXISTS warehouse.fact_status_events (

    event_id BIGINT PRIMARY KEY,

    parcel_id INT NOT NULL
        REFERENCES warehouse.fact_parcels(parcel_id),

    courier_id INT
        REFERENCES warehouse.dim_courier(courier_id),

    status_name VARCHAR(20)
        REFERENCES warehouse.dim_status(status_name),

    date_id DATE
        REFERENCES warehouse.dim_date(date_id),

    event_time TIMESTAMPTZ NOT NULL,

    loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP

);

CREATE INDEX IF NOT EXISTS idx_fact_parcels_date
ON warehouse.fact_parcels(date_id);

CREATE INDEX IF NOT EXISTS idx_fact_parcels_zone
ON warehouse.fact_parcels(zone_id);

CREATE INDEX IF NOT EXISTS idx_fact_parcels_courier
ON warehouse.fact_parcels(courier_id);

CREATE INDEX IF NOT EXISTS idx_fact_parcels_status
ON warehouse.fact_parcels(status_name);

CREATE INDEX IF NOT EXISTS idx_fact_events_parcel
ON warehouse.fact_status_events(parcel_id);

CREATE INDEX IF NOT EXISTS idx_fact_events_date
ON warehouse.fact_status_events(date_id);