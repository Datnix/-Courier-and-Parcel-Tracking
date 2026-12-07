-- SQLBook: Code


BEGIN;
SET LOCAL TIME ZONE 'UTC';
SELECT pg_advisory_xact_lock(814920, 9);
LOCK TABLE public.zones, public.customers, public.couriers,
    public.parcels, public.status_log, public.delivery_attempts
    IN SHARE ROW EXCLUSIVE MODE;
SELECT setseed(0.42);

CREATE TEMP TABLE demo_zones ON COMMIT DROP AS
SELECT * FROM (VALUES
    (1, 'Cairo',       40::numeric, 10::numeric),
    (2, 'Qalyubia',    30, 8),
    (3, 'Giza',        45, 12),
    (4, 'Alexandria',  60, 15),
    (5, 'Dakahlia',    50, 12),
    (6, 'Sharqia',     45, 11),
    (7, 'Gharbia',     50, 12),
    (8, 'Ismailia',    65, 14),
    (9, 'Suez',        70, 15),
    (10, 'Port Said',  75, 16)
) AS v(zone_no, zone_name, base_price, rate_per_kg);


INSERT INTO public.zones(zone_name, base_price, rate_per_kg)
SELECT zone_name, base_price, rate_per_kg FROM demo_zones
ON CONFLICT (zone_name) DO NOTHING;

ALTER TABLE demo_zones ADD COLUMN zone_id int;
UPDATE demo_zones d SET zone_id = z.zone_id
FROM public.zones z WHERE z.zone_name = d.zone_name;


INSERT INTO public.customers(full_name, phone, email, address, created_at)
SELECT
    'Demo ' || (ARRAY['Ahmed','Mohamed','Omar','Youssef','Ali','Khaled',
        'Mariam','Nour','Salma','Farah','Hassan','Amr','Sara','Hana','Laila'])
        [1 + (i - 1) % 15] || ' ' ||
    (ARRAY['Adel','Samir','Mahmoud','Ibrahim','Hassan','Mostafa','Fathy',
        'Said','Nasser','Kamal','Tarek','Osman','Mansour'])
        [1 + ((i - 1) / 15) % 13] || ' ' || lpad(i::text, 4, '0'),
    'DEMO-C-' || lpad(i::text, 6, '0'),
    'courier-demo-' || lpad(i::text, 4, '0') || '@example.invalid',
    'Demo address ' || i || ', ' || d.zone_name,
    transaction_timestamp() - interval '400 days'
FROM generate_series(1, 1000) AS g(i)
JOIN demo_zones d ON d.zone_no = 1 + (i - 1) % 10
ON CONFLICT (email) DO NOTHING;


INSERT INTO public.couriers(full_name, phone, zone_id, is_active, created_at)
SELECT
    'Demo ' || (ARRAY['Ahmed','Mohamed','Omar','Youssef','Ali','Khaled',
        'Hassan','Amr','Mahmoud','Karim'])[1 + (i - 1) % 10] || ' ' ||
    (ARRAY['Adel','Samir','Ibrahim','Mostafa','Fathy','Nasser','Kamal','Tarek'])
        [1 + ((i - 1) / 10) % 8] || ' ' || lpad(i::text, 3, '0'),
    'DEMO-D-' || lpad(i::text, 6, '0'),
    d.zone_id, true, transaction_timestamp() - interval '400 days'
FROM generate_series(1, 400) AS g(i)
JOIN demo_zones d ON d.zone_no = 1 + (i - 1) / 40
ON CONFLICT (phone) DO NOTHING;

CREATE TEMP TABLE demo_couriers ON COMMIT DROP AS
SELECT c.courier_id, c.zone_id, c.is_active,
       row_number() OVER (PARTITION BY c.zone_id ORDER BY c.courier_id) AS courier_no
FROM public.couriers c
JOIN demo_zones z ON z.zone_id = c.zone_id
WHERE c.phone IN (
    SELECT 'DEMO-D-' || lpad(i::text, 6, '0')
    FROM generate_series(1, 400) AS g(i)
);


CREATE TEMP TABLE demo_slots ON COMMIT DROP AS
WITH capacity AS (
    SELECT c.courier_id, c.zone_id,
           greatest(0, 10 - count(p.parcel_id))::int AS free_slots
    FROM demo_couriers c
    LEFT JOIN public.parcels p ON p.courier_id = c.courier_id
         AND p.current_status IN ('created','picked','in_transit')
    WHERE c.is_active
    GROUP BY c.courier_id, c.zone_id
)
SELECT c.courier_id, c.zone_id,
       row_number() OVER (PARTITION BY c.zone_id ORDER BY slot_no, c.courier_id) AS slot_no
FROM capacity c CROSS JOIN LATERAL generate_series(1, c.free_slots) AS s(slot_no);


CREATE TEMP TABLE demo_plan ON COMMIT DROP AS
WITH raw AS MATERIALIZED (
    SELECT i,
        'DEMO-BULK-' || lpad(i::text, 6, '0') AS tracking_number,
        (i - 1) % 100 AS bucket,
        random() AS r_zone, random() AS r_customer, random() AS r_weight,
        random() AS r_service, random() AS r_fragile, random() AS r_date,
        random() AS r_courier, random() AS r_pick, random() AS r_transit,
        random() AS r_attempt1, random() AS r_attempt2, random() AS r_retry
    FROM generate_series(1, 20000) AS g(i)
    WHERE NOT EXISTS (
        SELECT 1 FROM public.parcels p
        WHERE p.tracking_number = 'DEMO-BULK-' || lpad(i::text, 6, '0')
    )
), classified AS (
    SELECT *,
        CASE WHEN bucket < 80 THEN 'delivered'
             WHEN bucket < 90 THEN 'returned'
             WHEN bucket < 92 THEN 'created'
             WHEN bucket < 96 THEN 'picked'
             ELSE 'in_transit' END AS status,
        CASE WHEN r_zone < .18 THEN 1 WHEN r_zone < .30 THEN 2
             WHEN r_zone < .44 THEN 3 WHEN r_zone < .56 THEN 4
             WHEN r_zone < .66 THEN 5 WHEN r_zone < .76 THEN 6
             WHEN r_zone < .84 THEN 7 WHEN r_zone < .90 THEN 8
             WHEN r_zone < .95 THEN 9 ELSE 10 END AS zone_no,
        1 + floor(r_customer * 1000)::int AS customer_no,
        round((0.25 + 29.75 * power(r_weight, 2.3))::numeric, 2) AS weight,
        CASE WHEN r_service < .30 THEN 'express' ELSE 'standard' END AS service_type,
        r_fragile < .22 AS is_fragile
    FROM raw
), dated AS (
    SELECT *,
        transaction_timestamp() -
          (CASE WHEN status IN ('delivered','returned')
              THEN 7 + 358 * power(r_date, 1.35)
              ELSE 2 + 4 * r_date END) * interval '1 day' AS created_at,
        CASE WHEN status = 'delivered' THEN 1 + (r_retry < .25)::int
             WHEN status = 'returned' THEN 2
             WHEN status = 'in_transit' AND r_retry < .35 THEN 1
             ELSE 0 END AS total_attempts
    FROM classified
)
SELECT d.i, d.tracking_number, c.customer_id, z.zone_id, d.status,
    NULL::int AS courier_id,
    d.weight,
    round((z.base_price + d.weight * z.rate_per_kg) *
          CASE WHEN d.service_type = 'express' THEN 1.50 ELSE 1.00 END, 2) AS price,
    d.service_type, d.is_fragile, d.created_at,
    d.created_at + (1 + 2 * d.r_pick) * interval '1 hour' AS picked_at,
    d.created_at + (4 + 5 * d.r_transit) * interval '1 hour' AS transit_at,
    d.created_at + (16 + 16 * d.r_attempt1) * interval '1 hour' AS attempt1_at,
    d.created_at + (36 + 24 * d.r_attempt2) * interval '1 hour' AS attempt2_at,
    d.total_attempts, d.r_courier,
    z.zone_name,
    'Demo Receiver ' || lpad(d.i::text, 6, '0') AS receiver_name,
    'DEMO-R-' || lpad(d.i::text, 6, '0') AS receiver_phone
FROM dated d
JOIN public.customers c
  ON c.email = 'courier-demo-' || lpad(d.customer_no::text, 4, '0') || '@example.invalid'
JOIN demo_zones dz ON dz.zone_no = d.zone_no
JOIN public.zones z ON z.zone_id = dz.zone_id;

ALTER TABLE demo_plan ADD PRIMARY KEY (tracking_number);


WITH available_history AS (
    SELECT zone_id, array_agg(courier_id ORDER BY courier_id) AS ids
    FROM demo_couriers GROUP BY zone_id
)
UPDATE demo_plan p SET courier_id = h.ids[
    1 + floor(power(p.r_courier, 1.65) * cardinality(h.ids))::int
]
FROM available_history h
WHERE p.zone_id = h.zone_id AND p.status IN ('delivered','returned');


WITH ranked AS (
    SELECT tracking_number, zone_id,
           row_number() OVER (PARTITION BY zone_id ORDER BY
               (service_type = 'express') DESC, created_at, tracking_number) AS slot_no
    FROM demo_plan WHERE status IN ('picked','in_transit')
)
UPDATE demo_plan p SET courier_id = s.courier_id
FROM ranked r JOIN demo_slots s ON s.zone_id = r.zone_id AND s.slot_no = r.slot_no
WHERE p.tracking_number = r.tracking_number;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM demo_plan WHERE status <> 'created' AND courier_id IS NULL) THEN
        RAISE EXCEPTION 'Not enough demo courier capacity; no changes committed.';
    END IF;
    IF EXISTS (SELECT 1 FROM demo_plan p JOIN public.couriers c USING(courier_id)
               WHERE p.zone_id <> c.zone_id) THEN
        RAISE EXCEPTION 'Demo courier zone mismatch.';
    END IF;
END $$;

INSERT INTO public.parcels(tracking_number, customer_id, courier_id, zone_id,
    receiver_name, receiver_phone, delivery_address, weight, price,
    service_type, is_fragile, current_status, created_at)
SELECT tracking_number, customer_id, courier_id, zone_id, receiver_name,
    receiver_phone, 'Demo delivery address ' || i || ', ' || zone_name,
    weight, price, service_type, is_fragile, status, created_at
FROM demo_plan ORDER BY created_at, tracking_number;

CREATE TEMP TABLE demo_inserted ON COMMIT DROP AS
SELECT p.parcel_id, d.* FROM demo_plan d
JOIN public.parcels p USING(tracking_number);


INSERT INTO public.status_log(parcel_id, courier_id, status, notes, status_time)
SELECT parcel_id, NULL::int, 'created', 'Synthetic shipment created', created_at FROM demo_inserted
UNION ALL
SELECT parcel_id, courier_id, 'picked', 'Synthetic pickup', picked_at FROM demo_inserted
WHERE status <> 'created'
UNION ALL
SELECT parcel_id, courier_id, 'in_transit', 'Synthetic transit', transit_at FROM demo_inserted
WHERE status IN ('in_transit','delivered','returned')
UNION ALL
SELECT parcel_id, courier_id, status,
       CASE WHEN status = 'delivered' THEN 'Synthetic successful delivery'
            ELSE 'Synthetic return after two failed attempts' END,
       CASE WHEN total_attempts = 1 THEN attempt1_at ELSE attempt2_at END
FROM demo_inserted WHERE status IN ('delivered','returned')
ORDER BY 5, 1;


INSERT INTO public.delivery_attempts(parcel_id, courier_id, attempt_number,
    is_successful, receiver_signature, failure_reason, attempt_time)
SELECT parcel_id, courier_id, a.n,
    (status = 'delivered' AND a.n = total_attempts),
    CASE WHEN status = 'delivered' AND a.n = total_attempts AND is_fragile
        THEN 'DEMO confirmation ' || tracking_number END,
    CASE WHEN NOT (status = 'delivered' AND a.n = total_attempts)
        THEN (ARRAY['Receiver unavailable','Address clarification needed',
                    'Delivery rescheduled','Unable to contact receiver'])
                    [1 + (i + a.n) % 4] END,
    CASE WHEN a.n = 1 THEN attempt1_at ELSE attempt2_at END
FROM demo_inserted CROSS JOIN LATERAL generate_series(1, total_attempts) AS a(n);


DO $$
BEGIN
    IF (SELECT count(*) FROM public.parcels p
        WHERE p.tracking_number IN (SELECT 'DEMO-BULK-' || lpad(i::text,6,'0')
            FROM generate_series(1,20000) AS g(i))) <> 20000 THEN
        RAISE EXCEPTION 'Expected 20,000 demo tracking numbers.';
    END IF;
    IF EXISTS (SELECT p.courier_id FROM public.parcels p
        JOIN demo_couriers c USING(courier_id)
        WHERE p.current_status IN ('created','picked','in_transit')
        GROUP BY p.courier_id HAVING count(*) > 10) THEN
        RAISE EXCEPTION 'Demo courier capacity exceeded.';
    END IF;
    IF EXISTS (SELECT 1 FROM demo_inserted d LEFT JOIN LATERAL (
        SELECT s.status FROM public.status_log s WHERE s.parcel_id = d.parcel_id
        ORDER BY s.status_time DESC, s.log_id DESC LIMIT 1
    ) s ON true WHERE s.status IS DISTINCT FROM d.status) THEN
        RAISE EXCEPTION 'Latest event does not match current status.';
    END IF;
    IF EXISTS (SELECT 1 FROM demo_inserted d LEFT JOIN LATERAL (
        SELECT count(*) AS total, count(*) FILTER (WHERE NOT a.is_successful) AS failed,
        count(*) FILTER (WHERE a.is_successful AND nullif(trim(a.receiver_signature),'') IS NOT NULL) AS signed
        FROM public.delivery_attempts a WHERE a.parcel_id = d.parcel_id
    ) a ON true WHERE a.total <> d.total_attempts
        OR (d.status = 'returned' AND a.failed <> 2)
        OR (d.status = 'delivered' AND d.is_fragile AND a.signed <> 1)) THEN
        RAISE EXCEPTION 'Demo delivery attempt validation failed.';
    END IF;
END $$;

COMMIT;


SELECT current_status, count(*) AS parcels
FROM public.parcels WHERE tracking_number LIKE 'DEMO-BULK-%'
GROUP BY current_status ORDER BY current_status;

SELECT
    (SELECT count(*) FROM public.parcels WHERE tracking_number LIKE 'DEMO-BULK-%') AS demo_parcels,
    (SELECT count(*) FROM public.status_log s JOIN public.parcels p USING(parcel_id)
        WHERE p.tracking_number LIKE 'DEMO-BULK-%') AS demo_status_events,
    (SELECT count(*) FROM public.delivery_attempts a JOIN public.parcels p USING(parcel_id)
        WHERE p.tracking_number LIKE 'DEMO-BULK-%') AS demo_attempts;

