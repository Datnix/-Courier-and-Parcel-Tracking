-- SQLBook: Code
-- Get All Parcels
SELECT *
FROM parcels
ORDER BY created_at DESC;

--Get Parcel Full Details
SELECT

    p.tracking_number,

    c.full_name AS customer_name,

    co.full_name AS courier_name,

    z.zone_name,

    p.receiver_name,

    p.weight,

    p.price,

    p.service_type,

    p.current_status

FROM parcels p

JOIN customers c
    ON p.customer_id = c.customer_id

JOIN zones z
    ON p.zone_id = z.zone_id

LEFT JOIN couriers co
    ON p.courier_id = co.courier_id

ORDER BY p.created_at DESC;

--Track Parcel History
SELECT

    p.tracking_number,

    s.status,

    s.status_time,

    s.notes

FROM status_log s

JOIN parcels p
    ON s.parcel_id = p.parcel_id

WHERE p.tracking_number = 'TRK-000001'

ORDER BY s.status_time, s.log_id;

--Active Parcels Per Courier
SELECT

    c.courier_id,

    c.full_name,

    COUNT(p.parcel_id) AS active_parcels,

    10 - COUNT(p.parcel_id) AS available_capacity

FROM couriers c

LEFT JOIN parcels p
    ON c.courier_id = p.courier_id

    AND p.current_status IN (
        'created',
        'picked',
        'in_transit'
    )

GROUP BY
    c.courier_id,
    c.full_name

ORDER BY active_parcels DESC;
-- SQLBook: Code
--Delivered Parcels Value Per Zone
SELECT

    z.zone_name,

    COUNT(p.parcel_id) AS delivered_parcels,

    COALESCE(SUM(p.price), 0) AS delivered_parcels_value

FROM zones z

LEFT JOIN parcels p
    ON z.zone_id = p.zone_id
    AND p.current_status = 'delivered'

GROUP BY z.zone_name

ORDER BY delivered_parcels_value DESC;

--Delivery Success Rate
SELECT

    COUNT(*) AS total_parcels,

    COUNT(*) FILTER (
        WHERE current_status = 'delivered'
    ) AS delivered_parcels,

    COUNT(*) FILTER (
        WHERE current_status = 'returned'
    ) AS returned_parcels,

    ROUND(

        100.0 * COUNT(*) FILTER (
            WHERE current_status = 'delivered'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE current_status IN (
                    'delivered',
                    'returned'
                )
            ), 0
        ),

        2

    ) AS success_rate

FROM parcels;


--Express Parcels Priority
SELECT

    tracking_number,
    receiver_name,
    service_type,
    current_status,
    created_at

FROM parcels

WHERE current_status IN (
    'created',
    'picked',
    'in_transit'
)

ORDER BY

    CASE
        WHEN service_type = 'express' THEN 1
        ELSE 2
    END,

    created_at;

--Average Delivery Time
WITH delivered AS (

    SELECT

        parcel_id,

        MIN(status_time) AS delivered_at

    FROM status_log

    WHERE status = 'delivered'

    GROUP BY parcel_id

)

SELECT

    ROUND(

        AVG(
            EXTRACT(
                EPOCH FROM
                (d.delivered_at - p.created_at)
            ) / 3600
        ),

        2

    ) AS avg_delivery_hours

FROM parcels p

JOIN delivered d
    ON p.parcel_id = d.parcel_id;


--Total Shipments by Zone
SELECT

    z.zone_name,

    COUNT(f.parcel_id) AS total_shipments,

    SUM(f.shipping_price) AS shipment_value

FROM warehouse.fact_parcels f

JOIN warehouse.dim_zone z
    ON f.zone_id = z.zone_id

GROUP BY z.zone_name

ORDER BY total_shipments DESC;


--Courier Performance
SELECT

    c.courier_name,

    COUNT(f.parcel_id) AS total_parcels,

    COUNT(*) FILTER (
        WHERE f.status_name = 'delivered'
    ) AS delivered,

    COUNT(*) FILTER (
        WHERE f.status_name = 'returned'
    ) AS returned

FROM warehouse.dim_courier c

LEFT JOIN warehouse.fact_parcels f
    ON c.courier_id = f.courier_id

GROUP BY
    c.courier_id,
    c.courier_name

ORDER BY delivered DESC;


--Average Delivery Time
SELECT

    ROUND(

        AVG(

            EXTRACT(
                EPOCH FROM
                (delivered_at - created_at)
            ) / 3600

        ), 2

    ) AS average_delivery_hours

FROM warehouse.fact_parcels

WHERE delivered_at IS NOT NULL;


--Monthly Delivered Shipment Value
SELECT

    DATE_TRUNC(
        'month',
        delivered_at AT TIME ZONE 'UTC'
    )::DATE AS delivery_month,

    COUNT(*) AS delivered_shipments,

    SUM(shipping_price) AS delivered_shipment_value

FROM warehouse.fact_parcels

WHERE status_name = 'delivered'

GROUP BY delivery_month

ORDER BY delivery_month;


--Standard vs Express
SELECT

    service_type,

    COUNT(*) AS total_shipments,

    ROUND(AVG(shipping_price), 2) AS average_price,

    SUM(shipping_price) AS total_shipment_value

FROM warehouse.fact_parcels

GROUP BY service_type;

--Delivery Attempts Analysis
SELECT

    SUM(total_attempts) AS total_attempts,

    SUM(failed_attempts) AS failed_attempts,

    ROUND(

        100.0 * SUM(failed_attempts)
        / NULLIF(SUM(total_attempts), 0),

        2

    ) AS failure_rate

FROM warehouse.fact_parcels;
