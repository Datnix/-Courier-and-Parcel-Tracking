-- Run once AFTER warehouse/schema.sql in courier_tracking.
BEGIN;
-- Prevent a source write between installing the triggers and seeding the queue.
LOCK TABLE public.parcels, public.status_log, public.delivery_attempts IN SHARE ROW EXCLUSIVE MODE;

CREATE TABLE IF NOT EXISTS warehouse.pending_parcels (
    parcel_id INT PRIMARY KEY,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS warehouse.etl_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('incremental', 'full')),
    status TEXT NOT NULL CHECK (status IN ('success', 'failed')),
    changed_parcels INT,
    source_parcels BIGINT,
    warehouse_parcels BIGINT,
    source_events BIGINT,
    warehouse_events BIGINT,
    max_event_id BIGINT,
    error_message TEXT
);

CREATE OR REPLACE FUNCTION warehouse.enqueue_parcel_change()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        INSERT INTO warehouse.pending_parcels(parcel_id, changed_at)
        VALUES (OLD.parcel_id, clock_timestamp())
        ON CONFLICT (parcel_id) DO UPDATE SET changed_at = EXCLUDED.changed_at;
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        INSERT INTO warehouse.pending_parcels(parcel_id, changed_at)
        VALUES (NEW.parcel_id, clock_timestamp())
        ON CONFLICT (parcel_id) DO UPDATE SET changed_at = EXCLUDED.changed_at;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS etl_parcels_change ON public.parcels;
CREATE TRIGGER etl_parcels_change AFTER INSERT OR UPDATE OR DELETE ON public.parcels
FOR EACH ROW EXECUTE FUNCTION warehouse.enqueue_parcel_change();

DROP TRIGGER IF EXISTS etl_status_change ON public.status_log;
CREATE TRIGGER etl_status_change AFTER INSERT OR UPDATE OR DELETE ON public.status_log
FOR EACH ROW EXECUTE FUNCTION warehouse.enqueue_parcel_change();

DROP TRIGGER IF EXISTS etl_attempt_change ON public.delivery_attempts;
CREATE TRIGGER etl_attempt_change AFTER INSERT OR UPDATE OR DELETE ON public.delivery_attempts
FOR EACH ROW EXECUTE FUNCTION warehouse.enqueue_parcel_change();

-- Initial backfill, including stale warehouse parcels if any.
INSERT INTO warehouse.pending_parcels(parcel_id)
SELECT parcel_id FROM public.parcels
UNION
SELECT parcel_id FROM warehouse.fact_parcels
ON CONFLICT (parcel_id) DO NOTHING;
COMMIT;
