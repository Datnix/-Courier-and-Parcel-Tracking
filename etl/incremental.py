"""Incremental ETL using a transactional change queue and the Phase 7 transformer."""
import pandas as pd
from psycopg.rows import dict_row

from etl.extract import Extractor
from etl.transform import Transformer

# Static identifiers only, never user input. Column order matches Transformer.
TABLES = {
    'dim_zone': ('zone_id', 'zone_name', 'base_price', 'rate_per_kg'),
    'dim_courier': ('courier_id', 'courier_name', 'zone_id', 'is_active'),
    'dim_date': ('date_id', 'year', 'month', 'day', 'quarter', 'month_name', 'day_name'),
    'dim_status': ('status_name', 'is_completed'),
    'dim_service': ('service_type', 'price_multiplier'),
    'fact_parcels': ('parcel_id', 'tracking_number', 'courier_id', 'zone_id', 'date_id',
                     'status_name', 'service_type', 'weight', 'shipping_price', 'is_fragile',
                     'total_attempts', 'failed_attempts', 'created_at', 'delivered_at', 'returned_at'),
    'fact_status_events': ('event_id', 'parcel_id', 'courier_id', 'status_name', 'date_id', 'event_time'),
}


def upsert_query(table):
    columns = TABLES[table]
    key, *other = columns
    assignments = ', '.join(f'{c} = EXCLUDED.{c}' for c in other)
    if table.startswith('fact_'):
        assignments += ', loaded_at = CURRENT_TIMESTAMP'
    placeholders = ', '.join(['%s'] * len(columns))
    old = ', '.join(f't.{c}' for c in other)
    new = ', '.join(f'EXCLUDED.{c}' for c in other)
    return (f'INSERT INTO warehouse.{table} AS t ({", ".join(columns)}) '
            f'VALUES ({placeholders}) ON CONFLICT ({key}) DO UPDATE SET {assignments} '
            f'WHERE ROW({old}) IS DISTINCT FROM ROW({new})')


class IncrementalETL:
    @staticmethod
    def extract(conn, parcel_ids):
        datasets = {}
        with conn.cursor(row_factory=dict_row) as cursor:
            for name, base_query in Extractor.QUERIES.items():
                query = base_query.strip().rstrip(';')
                params = ()
                if name in ('parcels', 'status_log', 'delivery_attempts'):
                    query = f'SELECT * FROM ({query}) AS src WHERE parcel_id = ANY(%s::int[])'
                    params = (parcel_ids,)
                    if name == 'status_log':
                        query += ' ORDER BY status_time, log_id'
                cursor.execute(query, params)
                columns = [column.name for column in cursor.description]
                datasets[name] = pd.DataFrame(cursor.fetchall(), columns=columns, dtype=object)
                print(f'[EXTRACT] {name}: {len(datasets[name])} rows')
        return datasets

    @staticmethod
    def load(conn, data, parcel_ids):
        with conn.cursor() as cursor:
            # Remove events deleted or moved in the operational system.
            cursor.execute('''DELETE FROM warehouse.fact_status_events AS f
                WHERE f.parcel_id = ANY(%s::int[]) AND NOT EXISTS (
                  SELECT 1 FROM public.status_log s
                  WHERE s.log_id = f.event_id AND s.parcel_id = f.parcel_id
                )''', (parcel_ids,))
            cursor.execute('''DELETE FROM warehouse.fact_parcels AS f
                WHERE f.parcel_id = ANY(%s::int[]) AND NOT EXISTS (
                  SELECT 1 FROM public.parcels p WHERE p.parcel_id = f.parcel_id
                )''', (parcel_ids,))
            for table in TABLES:
                rows = data[table]
                if rows:
                    cursor.executemany(upsert_query(table), rows)
                print(f'[LOAD] {table}: {len(rows)} candidate rows')
            # Small dimensions are refreshed in full using change-aware upserts.
            cursor.execute('''DELETE FROM warehouse.dim_courier d WHERE NOT EXISTS (
                SELECT 1 FROM public.couriers c WHERE c.courier_id = d.courier_id)''')
            cursor.execute('''DELETE FROM warehouse.dim_zone d WHERE NOT EXISTS (
                SELECT 1 FROM public.zones z WHERE z.zone_id = d.zone_id)''')

    @staticmethod
    def reconcile(conn):
        with conn.cursor() as cursor:
            cursor.execute('''SELECT
                (SELECT COUNT(*) FROM public.parcels),
                (SELECT COUNT(*) FROM warehouse.fact_parcels),
                (SELECT COUNT(*) FROM public.status_log),
                (SELECT COUNT(*) FROM warehouse.fact_status_events),
                (SELECT MAX(log_id) FROM public.status_log)''')
            counts = cursor.fetchone()
        source, target, events, target_events, max_event = counts
        if source != target or events != target_events:
            raise ValueError('Reconciliation failed: source and warehouse counts differ. Run --full after checking the data.')
        print(f'[VALIDATION] Reconciliation passed: parcels={source}, events={events}')
        return counts

    @staticmethod
    def process(conn, full=False):
        with conn.cursor() as cursor:
            cursor.execute('SELECT parcel_id FROM warehouse.pending_parcels ORDER BY parcel_id')
            ids = {r[0] for r in cursor.fetchall()}
            if full:
                cursor.execute('''SELECT parcel_id FROM public.parcels
                    UNION SELECT parcel_id FROM warehouse.fact_parcels''')
                ids.update(r[0] for r in cursor.fetchall())
        parcel_ids = sorted(ids)
        print(f'[EXTRACT] Changed parcels: {len(parcel_ids)}')
        raw = IncrementalETL.extract(conn, parcel_ids)
        data = Transformer.transform_all(raw)
        IncrementalETL.load(conn, data, parcel_ids)
        counts = IncrementalETL.reconcile(conn)
        with conn.cursor() as cursor:
            # In repeatable read, a concurrent change to these queue rows causes
            # a serialization failure, rolling back the entire batch for retry.
            cursor.execute('DELETE FROM warehouse.pending_parcels WHERE parcel_id = ANY(%s::int[])', (parcel_ids,))
        return len(parcel_ids), counts
