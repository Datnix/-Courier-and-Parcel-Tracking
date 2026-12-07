import argparse
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from psycopg.errors import SerializationFailure, DeadlockDetected
from database.connection import get_connection
from etl.incremental import IncrementalETL

LOG_DIR = Path(__file__).resolve().parents[1] / 'logs'
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(message)s',
    handlers=[logging.FileHandler(LOG_DIR / 'etl.log', encoding='utf-8'), logging.StreamHandler()])


class ETLPipeline:
    @staticmethod
    def run(full=False):
        started = datetime.now(timezone.utc)
        mode = 'full' if full else 'incremental'
        begin = time.perf_counter()
        logging.info('ETL Pipeline Started (%s)', mode)
        try:
            for attempt in range(3):
                try:
                    with get_connection() as conn:
                        with conn.cursor() as cursor:
                            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
                            cursor.execute('SELECT pg_try_advisory_xact_lock(814920, 9)')
                            if not cursor.fetchone()[0]:
                                raise RuntimeError('Another ETL run is already active.')
                        logging.info('Starting incremental extraction, transformation and loading')
                        changed, counts = IncrementalETL.process(conn, full)
                        with conn.cursor() as cursor:
                            cursor.execute('''INSERT INTO warehouse.etl_runs (
                                started_at, finished_at, mode, status, changed_parcels,
                                source_parcels, warehouse_parcels, source_events,
                                warehouse_events, max_event_id)
                                VALUES (%s, clock_timestamp(), %s, 'success', %s, %s, %s, %s, %s, %s)''',
                                (started, mode, changed, *counts))
                    break
                except (SerializationFailure, DeadlockDetected):
                    if attempt == 2:
                        raise
                    logging.warning('Concurrent update; retrying transaction (%s/3)', attempt + 2)
                    time.sleep(0.3 * (attempt + 1))
            logging.info('Loading Completed; changed parcels: %s', changed)
            logging.info('Pipeline Duration: %.2f seconds', time.perf_counter() - begin)
            logging.info('ETL Pipeline Completed Successfully')
        except Exception as exc:
            logging.exception('ETL Pipeline Failed')
            try:
                with get_connection() as conn:
                    with conn.cursor() as cursor:
                        cursor.execute('''INSERT INTO warehouse.etl_runs
                            (started_at, finished_at, mode, status, error_message)
                            VALUES (%s, clock_timestamp(), %s, 'failed', %s)''',
                            (started, mode, type(exc).__name__))
            except Exception:
                logging.exception('Unable to save failed run in database')
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Courier warehouse ETL')
    parser.add_argument('--full', action='store_true', help='Reprocess every parcel without truncating tables')
    ETLPipeline.run(full=parser.parse_args().full)
