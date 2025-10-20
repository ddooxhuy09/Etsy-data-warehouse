# Etsy Data Analytics Pipeline

End-to-end analytics for Etsy sellers: robust ETL (Bronze → Silver → Gold), a star-schema data warehouse in PostgreSQL, MinIO object storage, and interactive analytics via Streamlit and Metabase. Includes P&L analysis with COGS from bank transactions and detailed PDF account statements.

## Highlights

- **ETL Pipeline**: Automated ingestion and transformation with metadata and retries
- **Star Schema Warehouse**: 7 dimensions, 4 fact tables optimized for analytics
- **Streamlit Analytics**: KPIs, P&L summary/table, trends, and account statement UI
- **Metabase Integration**: Optional BI layer (dashboard templates included)
- **Bank Transaction Analytics**: COGS and expenses mapped by PL account numbers
- **Multi-currency**: Normalization and USD conversion with managed FX
- **Dockerized Infra**: One-command bring-up for Postgres + MinIO

## Architecture

- **Storage**: MinIO (Raw/Bronze files), PostgreSQL (Silver/Gold star schema)
- **Processing**: Python (Pandas) for cleaning, modeling, and loading
- **Analytics**: Streamlit for interactive UI; Metabase for self-serve BI

Data flow: Raw CSVs → Bronze (cleaned files) → Silver (normalized tables) → Gold (star schema) → Analytics (Streamlit/Metabase)

## Project Structure

```
etsy_data/
├── config/                # Global configs (periods, formats, FX)
├── data/
│   ├── raw/               # Etsy CSV exports
│   └── warehouse/         # Local warehouse snapshots (optional)
├── docs/                  # Documentation
├── generate_data/         # Synthetic data generators (incl. bank transactions)
├── infrastructure/        # Docker compose, Postgres DDL
├── notebook/              # Data cleaning notebooks (optional)
├── src/
│   ├── analytics/
│   │   ├── dashboard/     # Streamlit dashboard & P&L
│   │   └── reports/       # Streamlit account statement + PDF export
│   ├── pipelines/         # Orchestration for Bronze/Silver/Gold
│   ├── processing/        # Transformations Bronze→Silver, Silver→Gold
│   └── storage/           # MinIO & Postgres clients
├── docker-compose.yml
├── run_enhanced_pipeline.py
└── requirements.txt
```

## Prerequisites

1. Docker + Docker Compose
2. Python 3.11+
3. Recommended: a virtual environment (e.g., `python -m venv etsy`)

Tip: If publishing to GitHub, ignore your local venv by adding this to `.gitignore`:
```
etsy/
__pycache__/
*.pyc
.env
```

## Setup

```bash
git clone <repository-url>
cd etsy_data

# Create and activate venv
python -m venv etsy
# Windows
etsy\Scripts\activate
# macOS/Linux
# source etsy/bin/activate

pip install -r requirements.txt
```

### Bring up Infrastructure

```bash
docker-compose up -d
```

Services:
- Postgres: `localhost:5432` (see `infrastructure/postgres/create_postgres_tables.sql` and `create_bank_tables.sql`)
- MinIO: `localhost:9000` (credentials per your env/docker compose)
- Metabase (optional): enable service in `docker-compose.yml`, then `http://localhost:3000`

## Configuration

- App config: `config/config.py` (periods, file patterns, date formats, FX)
- Database clients: `src/storage/postgres_client.py`, `src/storage/minio_client.py`
- Star schema builder: `src/processing/silver_to_gold/*`

Environment variables (example):
```
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=etsy
POSTGRES_USER=etsy
POSTGRES_PASSWORD=etsy
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
```

## Run the Pipeline

```bash
# Full pipeline for latest period
python run_enhanced_pipeline.py

# Specific period
python run_enhanced_pipeline.py --period 2025-01

# Specific stages (e.g., ingest and transform only)
python run_enhanced_pipeline.py --stages ingest transform

# Status and auto-detect
python run_enhanced_pipeline.py --status
python run_enhanced_pipeline.py --auto-detect
```

Helpers:
- Create tables only: `python scripts/create_tables_only.py`
- Upload CSV to MinIO: `python src/ingestion/upload_csv_to_minio.py`
- Pipeline monitor: `python pipeline_monitor.py`

## Streamlit Apps

Main tabbed app:
```bash
python src/analytics/streamlit_run.py
```

Tabs:
- Dashboard: KPIs, revenue, orders, CLV, filters (date, type)
- Account Statement: bank account view + PDF export
- Profit & Loss: summary table, trends, fees breakdown, COGS

## Metabase (Optional)

If enabled in `docker-compose.yml`:
- URL: `http://localhost:3000`
- Initial login: admin@etsy.local / etsy123456 (change in production)

## Data Model (Star Schema)

Dimensions: `dim_product`, `dim_customer`, `dim_order`, `dim_time`, `dim_geography`, `dim_payment`, `dim_currency`

Facts: `fact_sales`, `fact_financial_transactions`, `fact_deposits`, `fact_payments`, plus generated `fact_bank_transactions` (for account statements and P&L).

## P&L Logic (Key Points)

- COGS (Cost of Goods) is derived from `fact_bank_transactions.debit_amount` where `pl_account_number` ∈ {`6211`,`6221`,`6222`,`6223`,`6224`,`6225`}.
- Additional expenses (summed by PL numbers) are included at the same level as Etsy fees:
  - 6273: General production cost
  - 6411: Sales staff cost
  - 6412: Materials/packaging (sales)
  - 6413: Platform tool (sales)
  - 6414: Tool (sales)
  - 6421: Management staff cost
  - 6428: Marketing staff/channel management
- VAT subtree items are normalized for dropdowns and charts with consistent indentation.

Files:
- Summary table: `src/analytics/dashboard/profit_loss_statement/profit_loss_summary_table.py`
- Trends: `src/analytics/dashboard/profit_loss_statement/profit_loss_line_chart.py`
- UI/table + dropdown rules: `src/analytics/dashboard/profit_loss_statement/profit_loss_statement.py`

## Bank Transactions & PL Account Numbers

Synthetic generator: `generate_data/gen_fact_bank_transactions.py`
- All debit descriptions include one of the PL numbers: 6211, 6221, 6222, 6223, 6224, 6225, 6273, 6411, 6412, 6413, 6414, 6421, 6428
- Prefixes randomized, removed legacy phrases

Extract PL numbers to a new column in Postgres:
1) Add column as text for flexibility (recommended):
```sql
ALTER TABLE fact_bank_transactions
ADD COLUMN IF NOT EXISTS pl_account_number VARCHAR(10);
```
2) Populate from `transaction_description`:
```sql
UPDATE fact_bank_transactions 
SET pl_account_number = REGEXP_REPLACE(transaction_description, '.*?(\d{4}).*', '\1')
WHERE transaction_description ~ '\\d{4}'
  AND REGEXP_REPLACE(transaction_description, '.*?(\d{4}).*', '\1') IN 
      ('6211','6221','6222','6223','6224','6225','6273','6411','6412','6413','6414','6421','6428');
```

Note: If your column was created as `BIGINT`, casting text literals like `'6211'` causes type errors. Prefer `VARCHAR`, or cast safely.

## PDF Account Statement

- Streamlit report with PDF export: `src/analytics/reports/streamlit_account_statement.py`
- Layout improvements:
  - Centered "Thời gian xuất / Time generated"
  - Centered date range on one line
  - Two-column account info table: left (Account Number/Name/Address), right (Currency/CIF), with right-aligned second column
  - Transaction table keeps original column widths except a reduced "Diễn giải" (Description) column to prevent overflow

## Troubleshooting

- Services not starting:
```bash
docker-compose down -v && docker-compose up -d
```
- Check connectivity:
```bash
docker exec postgres pg_isready -U etsy -d etsy
```
- No data in dashboard:
```bash
python run_enhanced_pipeline.py --auto-detect
```
- Metabase memory:
```bash
export JAVA_TOOL_OPTIONS="-Xmx2g" && docker-compose restart metabase
```

## Contributing

PRs welcome. Please open an issue for major changes. Ensure style and lint checks pass.

## License

MIT (or your preferred license)
