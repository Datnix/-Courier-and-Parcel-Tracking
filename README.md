# Courier and Parcel Tracking

**End-to-end logistics data engineering and parcel management system**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=white)
![Gradio](https://img.shields.io/badge/Gradio-0284C7)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-0F766E)

## Overview

Courier and Parcel Tracking is a Python application for managing shipments, assigning couriers, tracking delivery events, and analyzing logistics performance. It combines a transactional PostgreSQL database with a separate analytical schema, an incremental ETL pipeline, and a browser-based Gradio interface.

The project demonstrates how operational data can be transformed into analytics-ready datasets while maintaining historical shipment events, data quality, and transactional consistency.

## Key features

| Operational system | Data engineering |
| --- | --- |
| Customer registration and parcel creation | SQL-based data extraction and Pandas transformations |
| Unique tracking numbers and shipping price calculation | Dimensional modeling with fact and dimension tables |
| Manual and automatic courier assignment | Trigger-based change tracking and incremental loading |
| Standard and express shipping | PostgreSQL upserts and transaction management |
| Shipment history and delivery attempts | Data quality checks and source-to-target count reconciliation |
| Role-based authentication and authorization | ETL run monitoring, logging, and retry handling |
| Interactive operational dashboard | Warehouse analytics, filters, and CSV export |

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python | Application logic, OOP, and ETL orchestration |
| PostgreSQL | Transactional storage, analytical schema, constraints, triggers and SQL analytics |
| Psycopg 3 | Python–PostgreSQL connectivity and parameterized queries |
| Pandas | Extracted data representation and transformation |
| Gradio | Browser-based application interface |
| Plotly | Interactive analytics visualizations |
| bcrypt | Password hashing and verification |
| python-dotenv | Environment-based configuration |
| Git / GitHub | Version control and project documentation |

## System architecture

```mermaid
flowchart TD
    UI[Gradio GUI] --> S[Python Services / Business Rules]
    S --> R[Repository Layer]
    R --> DB[(PostgreSQL OLTP · public)]
    DB --> Q[Transactional Change Queue]
    DB --> E[Extract]
    Q --> E
    E --> T[Pandas Transform & Data Quality]
    T --> L[Transactional Upserts]
    L --> DW[(PostgreSQL Warehouse)]
    L --> M[ETL Run Monitoring]
    DW --> A[Data Analytics · Plotly]
    M --> A
```

The application follows a layered architecture: the GUI handles user interactions, services enforce business rules, repositories execute database operations, and models represent domain entities. The analytical workload reads from the warehouse rather than using the operational dashboard as its data source.

## Operational data model

```mermaid
erDiagram
    ZONES ||--o{ COURIERS : covers
    ZONES ||--o{ PARCELS : destination
    CUSTOMERS ||--o{ PARCELS : creates
    COURIERS o|--o{ PARCELS : assigned_to
    PARCELS ||--o{ STATUS_LOG : records
    COURIERS o|--o{ STATUS_LOG : handles
    PARCELS ||--o{ DELIVERY_ATTEMPTS : has
    COURIERS ||--o{ DELIVERY_ATTEMPTS : performs
    CUSTOMERS o|--o| USERS : account
    COURIERS o|--o| USERS : account
```

| Table | Responsibility |
| --- | --- |
| `public.zones` | Shipping regions and pricing parameters |
| `public.customers` | Customer records |
| `public.couriers` | Courier profiles, assigned zones and active status |
| `public.parcels` | Shipment details and current status |
| `public.status_log` | Historical shipment status events |
| `public.delivery_attempts` | Delivery outcomes and confirmation details |
| `public.users` | User accounts, password hashes and roles |

### Business rules

1. Standard price = base price + (weight × zone rate per kg).
2. Shipment status transitions follow the defined lifecycle.
3. Each courier can have at most 10 active parcels.
4. Fragile parcels require a receiver confirmation before successful delivery (text-based confirmation).
5. Parcel weight must be greater than zero and at most 30 kg.
6. Two failed delivery attempts result in a returned parcel.
7. Express shipping adds 50% to the standard price and receives priority in the pending shipment list.
8. A courier can only be assigned parcels within the courier's shipping zone.

```mermaid
flowchart LR
    Created --> Picked --> InTransit[In transit]
    InTransit --> Delivered
    InTransit --> Returned[Returned after two failures]
```

A first failed delivery attempt leaves the parcel in transit. Automatic assignment selects an available courier in the same zone based on the lowest active parcel count, with capacity rechecked during assignment.

### User roles

| Capability | Dispatcher | Courier | Customer |
| --- | :---: | :---: | :---: |
| Create customers and parcels | Yes | No | No |
| Assign couriers | Yes | No | No |
| View operational dashboard | All parcels | Assigned parcels | No |
| Track parcels | All parcels | Assigned parcels | Own parcels |
| Update status / record delivery attempts | No | Assigned parcels | No |
| View warehouse analytics and run ETL | Yes | No | No |

## Data warehouse

The analytical layer uses a separate `warehouse` schema within the same PostgreSQL database. Two fact tables share dimensions in a fact constellation model.

```mermaid
flowchart LR
    D[dim_date] --- P[fact_parcels]
    Z[dim_zone] --- P
    C[dim_courier] --- P
    S[dim_status] --- P
    V[dim_service] --- P
    P --- H[fact_status_events]
    D --- H
    C --- H
    S --- H
```

| Table | Grain / purpose |
| --- | --- |
| `fact_parcels` | One row per parcel; price, weight, status, timestamps and attempt counts |
| `fact_status_events` | One row per status log event |
| `dim_date` | One row per observed UTC date |
| `dim_courier` | One row per courier |
| `dim_zone` | One row per shipping zone |
| `dim_status` | One row per supported shipment status |
| `dim_service` | One row per shipping service type |

Courier and zone dimensions use Type 1 updates, retaining current attributes rather than versioned dimension history. Shipment event history is stored separately in the event fact table.

## Incremental ETL pipeline

- **Extract:** read changed parcel IDs from `warehouse.pending_parcels` and retrieve their associated source records. Small dimension tables are read in full.
- **Transform:** validate identifiers, status values, weights, prices, references and current-status consistency; derive date attributes, attempt counts and delivery timestamps.
- **Load:** insert or update warehouse records with `INSERT ... ON CONFLICT DO UPDATE`, handle supported source deletions and avoid truncating warehouse fact tables.
- **Reconcile:** compare source and target parcel and status-event counts.
- **Monitor:** record execution mode, start/end times, counts, outcome and errors in `warehouse.etl_runs` and `logs/etl.log`.

Triggers on parcels, status logs and delivery attempts capture changes even when no new status event is created. A successful batch acknowledges the change queue within the same transaction as the warehouse load and reconciliation. The pipeline uses repeatable-read isolation, a transaction-level advisory lock and bounded retries for serialization failures and deadlocks.

The queue is the actual processing checkpoint; the maximum observed event ID is retained for monitoring, not used as the extraction cursor.

## Analytics dashboard

The analytics page includes shipment KPIs, monthly shipment cohorts, delivered shipment value by zone, courier performance ranking, and standard versus express distribution. Users can filter by shipping zone and parcel creation dates (UTC), export the zone summary to CSV, inspect warehouse freshness and manually run the ETL pipeline.

Delivery success rate is calculated over completed shipments. Financial metrics represent shipment prices, not verified cash receipts or accounting revenue.

<!-- SCREENSHOTS: Add actual screenshots to docs/screenshots/ and uncomment the following Markdown once those files exist.
## Screenshots
### Login
![Login](docs/screenshots/login.png)
### Operational dashboard
![Overview](docs/screenshots/dashboard.png)
### New shipment
![New shipment](docs/screenshots/new-shipment.png)
### Dispatch board
![Dispatch](docs/screenshots/dispatch.png)
### Tracking
![Tracking](docs/screenshots/tracking.png)
### Data analytics
![Analytics](docs/screenshots/analytics.png)
-->

## Project structure

```text
Courier-and-Parcel-Tracking/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── .gitignore
├── database/
│   ├── connection.py
│   ├── schema.sql
│   ├── seed_data.sql
│   └── queries.sql
├── models/
│   ├── parcel.py
│   ├── courier.py
│   ├── customer.py
│   └── status_entry.py
├── repositories/
│   ├── parcel_repository.py
│   ├── courier_repository.py
│   └── customer_repository.py
├── services/
│   ├── pricing_service.py
│   ├── dispatch_service.py
│   ├── tracking_service.py
│   └── authentication_service.py
├── gui/
│   ├── login.py
│   ├── login_design.py
│   ├── styles.css
│   ├── dashboard.py
│   ├── new_parcel.py
│   ├── dispatch.py
│   ├── tracking.py
│   └── analytics.py
├── etl/
│   ├── extract.py
│   ├── transform.py
│   ├── load.py
│   ├── incremental.py
│   └── pipeline.py
├── warehouse/
│   ├── schema.sql
│   └── incremental.sql
├── docs/
├── logs/                  # Runtime-generated logs
└── reports/               # Generated reports, if retained locally
```

The local `.env` file is intentionally excluded from version control. Optional scaffolding and scheduling scripts are not required for this release.

## Getting started

### 1. Prerequisites

- Python (3.10 or newer recommended, with a version compatible with the installed dependencies)
- A running PostgreSQL server
- Git (for version control)

Run the following commands from the project root after obtaining the source code.

### 2. Set up the Python environment (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure PostgreSQL

Create the database once, while connected to an existing database such as `postgres`:

```sql
CREATE DATABASE courier_tracking;
```

Create a local file named `.env` in the project root:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=courier_tracking
DB_USER=postgres
DB_PASSWORD=replace_with_your_local_password
```

Use your own PostgreSQL credentials. Do not commit this file or real passwords. The database user must have permission to install the schema and triggers and to read and write the relevant tables.

Test the connection:

```powershell
python -m database.connection
```

### 4. Initialize the database

Connect to `courier_tracking` in pgAdmin or DBeaver and execute these files in order:

| Order | File | Purpose |
| --- | --- | --- |
| 1 | `database/schema.sql` | Operational tables, including `users`, constraints and indexes |
| 2 | `database/seed_data.sql` | Sample zones, customers, couriers and a shipment |
| 3 | `warehouse/schema.sql` | Analytical schema, dimensions and facts |
| 4 | `warehouse/incremental.sql` | Change queue, triggers and monitoring table |

Ensure the `users` table definition from the authentication phase is included in `database/schema.sql`. These initialization steps assume a new database; do not rerun the non-idempotent operational schema or seed script against an existing installation. Stop application/ETL activity before installing the incremental migration.

### 5. Create user accounts

```powershell
python -m gui.login
```

Create a `dispatcher` account first. Repeat the command to create `courier` or `customer` accounts using existing IDs from the operational tables. Choose a password of at least 12 characters (no more than 72 UTF-8 bytes). No default password is provided.

### 6. Run the ETL pipeline

```powershell
python -m etl.pipeline
```

The first run after installing the incremental migration processes the existing queued shipments. Subsequent runs process changed shipments; with no changes, the expected changed-parcel count is zero.

To manually reprocess all shipments:

```powershell
python -m etl.pipeline --full
```

### 7. Launch the application

```powershell
python app.py
```

Open `http://127.0.0.1:7860` and sign in with the account you created. The application is configured for local access.

## Example workflow

1. Sign in as a dispatcher and create a parcel.
2. Calculate its price and assign a courier from the correct zone.
3. Sign in as the assigned courier and move the shipment through `picked` and `in_transit`.
4. Record a successful delivery or a failed delivery attempt.
5. Sign in as the customer and track the shipment using its tracking number.
6. Return to the dispatcher account, open **Data Analytics**, run ETL, and refresh the analytical dashboard.

## ETL monitoring and verification

```sql
SELECT run_id, mode, status, changed_parcels,
       source_parcels, warehouse_parcels,
       source_events, warehouse_events,
       started_at, finished_at
FROM warehouse.etl_runs
ORDER BY run_id DESC;
```

```sql
SELECT COUNT(*) AS pending_parcels
FROM warehouse.pending_parcels;
```

Suggested manual acceptance checks before publishing:

| Scenario | Expected behavior |
| --- | --- |
| Weight exceeds 30 kg | Reject parcel creation |
| Express service | Standard price multiplied by 1.5 |
| Courier belongs to another zone or has 10 active parcels | Reject assignment |
| Invalid status transition | Reject update |
| Fragile delivery without confirmation | Reject successful delivery |
| Two failed delivery attempts | Set status to returned |
| Customer searches for another customer's parcel | Deny access |
| Run ETL twice without new writes | Second run processes zero changed parcels; no duplicate facts |
| Create or update a parcel and run ETL | Warehouse reflects the processed change |
| Compare source and target counts | Parcel and event totals match for the processed snapshot |

These are verification scenarios, not a claim that every test has passed. Count reconciliation alone does not guarantee field-level equality.

## Scope and limitations

- Educational, local-first portfolio project; not a production-hardened logistics platform.
- ETL runs on demand from the command line or dispatcher interface. Automated scheduling, automated test suites and Docker deployment are outside the current release scope.
- Batch-based incremental processing, not streaming CDC. Dimensions are refreshed on each run, and reconciliation scans source and target counts. No large-scale performance benchmark is claimed.
- Normal row-level changes are tracked; `TRUNCATE` or disabled triggers require investigation and full reprocessing. Tracking numbers are intended to remain immutable.
- The warehouse and operational database share one PostgreSQL instance; analytical dates use UTC.
- Text-based receiver confirmation is not a certified electronic signature.

## Learning outcomes

This project brings together relational database design, SQL, Python OOP, repository and service layers, transactional consistency, role-based access control, dimensional modeling, incremental ETL, data quality, monitoring, and interactive analytics in one end-to-end application.
