-- SQLBook: Code
-- Active: 1792340581839@@127.0.0.1@5432@courier_tracking@public
CREATE TABLE zones (

    zone_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    zone_name VARCHAR(100) UNIQUE NOT NULL,

    base_price NUMERIC(10, 2) NOT NULL
        CHECK (base_price >= 0),

    rate_per_kg NUMERIC(10, 2) NOT NULL
        CHECK (rate_per_kg >= 0)

);

CREATE TABLE customers (

    customer_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    full_name VARCHAR(150) NOT NULL,

    phone VARCHAR(20) NOT NULL,

    email VARCHAR(150) UNIQUE,

    address TEXT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);


CREATE TABLE couriers (

    courier_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    full_name VARCHAR(150) NOT NULL,

    phone VARCHAR(20) UNIQUE NOT NULL,

    zone_id INT NOT NULL
        REFERENCES zones(zone_id),

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (courier_id, zone_id)

);

CREATE TABLE parcels (

    parcel_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    tracking_number VARCHAR(50) UNIQUE NOT NULL,

    customer_id INT NOT NULL
        REFERENCES customers(customer_id),

    courier_id INT,

    zone_id INT NOT NULL
        REFERENCES zones(zone_id),

    receiver_name VARCHAR(150) NOT NULL,

    receiver_phone VARCHAR(20) NOT NULL,

    delivery_address TEXT NOT NULL,

    weight NUMERIC(6, 2) NOT NULL
        CHECK (weight > 0 AND weight <= 30),

    price NUMERIC(10, 2) NOT NULL
        CHECK (price >= 0),

    service_type VARCHAR(20) NOT NULL DEFAULT 'standard'
        CHECK (service_type IN ('standard', 'express')),

    is_fragile BOOLEAN NOT NULL DEFAULT FALSE,

    current_status VARCHAR(20) NOT NULL DEFAULT 'created'
        CHECK (
            current_status IN (
                'created',
                'picked',
                'in_transit',
                'delivered',
                'returned'
            )
        ),

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (courier_id, zone_id)
        REFERENCES couriers(courier_id, zone_id)

);

CREATE TABLE status_log (

    log_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    parcel_id INT NOT NULL
        REFERENCES parcels(parcel_id),

    courier_id INT
        REFERENCES couriers(courier_id),

    status VARCHAR(20) NOT NULL
        CHECK (
            status IN (
                'created',
                'picked',
                'in_transit',
                'delivered',
                'returned'
            )
        ),

    notes TEXT,

    status_time TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP

);

CREATE TABLE delivery_attempts (

    attempt_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    parcel_id INT NOT NULL
        REFERENCES parcels(parcel_id),

    courier_id INT NOT NULL
        REFERENCES couriers(courier_id),

    attempt_number INT NOT NULL
        CHECK (attempt_number BETWEEN 1 AND 2),

    is_successful BOOLEAN NOT NULL,

    receiver_signature TEXT,

    failure_reason TEXT,

    attempt_time TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (parcel_id, attempt_number),

    CHECK (
        is_successful = TRUE
        OR NULLIF(TRIM(failure_reason), '') IS NOT NULL
    )

);

CREATE INDEX idx_parcels_customer
ON parcels(customer_id);

CREATE INDEX idx_parcels_courier
ON parcels(courier_id);

CREATE INDEX idx_parcels_zone
ON parcels(zone_id);

CREATE INDEX idx_parcels_status
ON parcels(current_status);

CREATE INDEX idx_parcels_created_at
ON parcels(created_at);

CREATE INDEX idx_status_log_history
ON status_log(parcel_id, status_time, log_id);

CREATE INDEX idx_couriers_zone
ON couriers(zone_id);

CREATE INDEX idx_status_log_courier
ON status_log(courier_id);

CREATE INDEX idx_delivery_attempts_courier
ON delivery_attempts(courier_id);

CREATE TABLE users (

    user_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    username VARCHAR(100) UNIQUE NOT NULL,

    password_hash TEXT NOT NULL,

    full_name VARCHAR(150) NOT NULL,

    role VARCHAR(20) NOT NULL
        CHECK (
            role IN (
                'dispatcher',
                'courier',
                'customer'
            )
        ),

    customer_id INT UNIQUE
        REFERENCES customers(customer_id),

    courier_id INT UNIQUE
        REFERENCES couriers(courier_id),

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    CHECK (
        (
            role = 'dispatcher'
            AND customer_id IS NULL
            AND courier_id IS NULL
        )
        OR
        (
            role = 'courier'
            AND courier_id IS NOT NULL
            AND customer_id IS NULL
        )
        OR
        (
            role = 'customer'
            AND customer_id IS NOT NULL
            AND courier_id IS NULL
        )
    )

);

