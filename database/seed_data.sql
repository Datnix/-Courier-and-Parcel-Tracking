-- SQLBook: Code
BEGIN;

INSERT INTO zones
    (zone_name, base_price, rate_per_kg)
VALUES
    ('Cairo',      40, 10),
    ('Qalyubia',   30, 8),
    ('Giza',       45, 12),
    ('Alexandria', 60, 15),
    ('Dakahlia',   50, 12);

INSERT INTO customers
    (full_name, phone, email, address)
VALUES
    ('Ahmed Ali',      '01000000001', 'ahmed@example.com',   'Cairo'),
    ('Mohamed Hassan', '01000000002', 'mohamed@example.com', 'Banha'),
    ('Omar Khaled',    '01000000003', 'omar@example.com',    'Giza'),
    ('Mostafa Samir',  '01000000004', 'mostafa@example.com', 'Alexandria'),
    ('Mahmoud Adel',   '01000000005', 'mahmoud@example.com', 'Mansoura');

INSERT INTO couriers
    (full_name, phone, zone_id)
SELECT
    v.full_name,
    v.phone,
    z.zone_id
FROM (
    VALUES
        ('Ali Ahmed',     '01100000001', 'Cairo'),
        ('Khaled Hassan', '01100000002', 'Qalyubia'),
        ('Hassan Omar',   '01100000003', 'Giza'),
        ('Youssef Adel',  '01100000004', 'Alexandria'),
        ('Amr Mohamed',   '01100000005', 'Dakahlia'),
        ('Karim Samir',   '01100000006', 'Cairo')
) AS v(full_name, phone, zone_name)
JOIN zones z
    ON z.zone_name = v.zone_name;

WITH new_parcel AS (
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
    SELECT
        'TRK-000001',
        c.customer_id,
        z.zone_id,
        'Test Receiver',
        '01200000001',
        'Cairo',
        5,
        z.base_price + (5 * z.rate_per_kg),
        'standard',
        FALSE
    FROM customers c
    JOIN zones z
        ON z.zone_name = 'Cairo'
    WHERE c.email = 'ahmed@example.com'
    RETURNING parcel_id
)
INSERT INTO status_log
    (parcel_id, status, notes)
SELECT
    parcel_id,
    'created',
    'Parcel created successfully'
FROM new_parcel;

COMMIT;