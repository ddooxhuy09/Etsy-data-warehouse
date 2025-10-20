# 📋 MANUAL PROJECT REORGANIZATION - STEP BY STEP

## 🎯 **GOAL**: Transform project từ messy → clean data system

---

## **BƯỚC 1: TẠO CẤU TRÚC THỦ MỤC MỚI**

### 1.1 Tạo thư mục chính
```bash
mkdir etsy_analytics
cd etsy_analytics
```

### 1.2 Tạo cấu trúc con
```bash
# Configuration
mkdir config

# Source code
mkdir -p src/{core,storage,ingestion,processing/{bronze_to_silver,silver_to_gold},models,pipelines,analytics}

# Infrastructure
mkdir -p infrastructure/{postgres,minio,metabase}

# Scripts
mkdir scripts

# Tests
mkdir -p tests/{unit,integration,fixtures}

# Documentation
mkdir docs

# Notebooks
mkdir notebooks

# Data
mkdir -p data/{raw,samples,exports}

# Monitoring
mkdir monitoring
```

### 1.3 Tạo __init__.py files
```bash
# Tạo __init__.py cho tất cả Python packages
touch src/__init__.py
touch src/core/__init__.py
touch src/storage/__init__.py
touch src/ingestion/__init__.py
touch src/processing/__init__.py
touch src/processing/bronze_to_silver/__init__.py
touch src/processing/silver_to_gold/__init__.py
touch src/models/__init__.py
touch src/pipelines/__init__.py
touch src/analytics/__init__.py
touch tests/__init__.py
touch monitoring/__init__.py
touch config/__init__.py
```

---

## **BƯỚC 2: DI CHUYỂN FILES**

### 2.1 Configuration Files
```bash
# Từ thư mục gốc etsy_data
cp config.py etsy_analytics/config/settings.py
cp mdm_config.py etsy_analytics/src/models/mdm_config.py
```

### 2.2 Core Utilities
```bash
cp utils.py etsy_analytics/src/core/utils.py
```

### 2.3 Storage Layer
```bash
cp minio_client.py etsy_analytics/src/storage/minio_client.py
```

### 2.4 Processing Modules (Bronze → Silver)
```bash
cp clean/process_deposits.py etsy_analytics/src/processing/bronze_to_silver/deposits.py
cp clean/process_direct_checkout.py etsy_analytics/src/processing/bronze_to_silver/payments.py
cp clean/process_listing.py etsy_analytics/src/processing/bronze_to_silver/listings.py
cp clean/process_sold_order_items.py etsy_analytics/src/processing/bronze_to_silver/order_items.py
cp clean/process_sold_orders.py etsy_analytics/src/processing/bronze_to_silver/orders.py
cp clean/process_statement.py etsy_analytics/src/processing/bronze_to_silver/statements.py
```

### 2.5 Processing Modules (Silver → Gold)
```bash
cp star_schema_builder.py etsy_analytics/src/processing/silver_to_gold/star_schema_builder.py
cp gold_layer_builder.py etsy_analytics/src/processing/silver_to_gold/gold_aggregates.py
```

### 2.6 Pipeline Files
```bash
cp simple_pipeline.py etsy_analytics/src/pipelines/full_pipeline.py
cp run_bronze_to_silver.py etsy_analytics/src/pipelines/silver_pipeline.py
cp run_pipeline.py etsy_analytics/scripts/run_full_pipeline.py
```

### 2.7 Analytics & Dashboards
```bash
cp auto_setup_metabase.py etsy_analytics/src/analytics/metabase_setup.py
cp create_metabase_dashboards.py etsy_analytics/src/analytics/dashboard_builder.py
cp metabase_config.py etsy_analytics/src/analytics/metabase_config.py
cp minio_to_metabase.py etsy_analytics/src/analytics/data_bridge.py
cp setup_metabase_analytics.py etsy_analytics/scripts/setup_analytics.py
```

### 2.8 Infrastructure
```bash
cp docker-compose.yml etsy_analytics/infrastructure/docker-compose.yml
cp create_postgres_tables.sql etsy_analytics/infrastructure/postgres/schema.sql
cp create_tables_only.py etsy_analytics/scripts/create_tables.py
```

### 2.9 Data & Notebooks
```bash
cp -r data/ etsy_analytics/data/raw/
cp -r notebook/ etsy_analytics/notebooks/
```

### 2.10 Scripts
```bash
cp upload_csv_to_minio.py etsy_analytics/scripts/data_loader.py
cp quick_setup.py etsy_analytics/scripts/quick_setup.py
cp setup_dashboards.py etsy_analytics/scripts/setup_dashboards.py
cp check_data_schema.py etsy_analytics/scripts/check_schema.py
```

### 2.11 Documentation
```bash
cp README_METABASE.md etsy_analytics/docs/METABASE.md
cp star_schema_design.md etsy_analytics/docs/STAR_SCHEMA.md
cp requirements.txt etsy_analytics/requirements.txt
```

---

## **BƯỚC 3: TẠO FILES MỚI**

### 3.1 Tạo setup.py
```bash
cat > etsy_analytics/setup.py << 'EOF'
"""
Etsy Analytics Data System
Modern data warehouse for Etsy business analytics
"""

from setuptools import setup, find_packages

setup(
    name="etsy-analytics",
    version="1.0.0",
    description="Modern data warehouse for Etsy business analytics",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "pandas>=1.5.0",
        "numpy>=1.21.0", 
        "pyarrow>=8.0.0",
        "minio>=7.1.0",
        "psycopg2-binary>=2.9.0",
        "sqlalchemy>=1.4.0",
        "python-dotenv>=0.19.0",
        "requests>=2.28.0"
    ],
    python_requires=">=3.8"
)
EOF
```

### 3.2 Tạo pyproject.toml
```bash
cat > etsy_analytics/pyproject.toml << 'EOF'
[build-system]
requires = ["setuptools>=45", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "etsy-analytics"
version = "1.0.0"
description = "Modern data warehouse for Etsy business analytics"
requires-python = ">=3.8"

[tool.black]
line-length = 100
target-version = ['py38']

[tool.isort]
profile = "black"
line_length = 100
EOF
```

### 3.3 Tạo Makefile
```bash
cat > etsy_analytics/Makefile << 'EOF'
# Etsy Analytics Data System
.PHONY: help install test lint format run-pipeline setup-env

help:
	@echo "Available commands:"
	@echo "  install      - Install dependencies"
	@echo "  test         - Run tests"
	@echo "  lint         - Run linting"
	@echo "  format       - Format code"
	@echo "  run-pipeline - Run full data pipeline"
	@echo "  setup-env    - Setup environment"

install:
	pip install -r requirements.txt
	pip install -e .

test:
	python -m pytest tests/

lint:
	python -m flake8 src/
	python -m mypy src/

format:
	python -m black src/
	python -m isort src/

run-pipeline:
	python scripts/run_full_pipeline.py

setup-env:
	python scripts/setup_environment.py
EOF
```

### 3.4 Tạo .env.example
```bash
cat > etsy_analytics/.env.example << 'EOF'
# Etsy Analytics Configuration

# Minio Configuration
MINIO_ENDPOINT=localhost:9000
MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=minioadmin123
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin123

# PostgreSQL Configuration  
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=etsy
POSTGRES_USER=etsy
POSTGRES_PASSWORD=etsy

# Metabase Configuration
METABASE_URL=http://localhost:3000
METABASE_ADMIN_EMAIL=admin@etsy.local
METABASE_ADMIN_PASSWORD=etsy123456

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=%(asctime)s - %(name)s - %(levelname)s - %(message)s
EOF
```

### 3.5 Tạo .gitignore
```bash
cat > etsy_analytics/.gitignore << 'EOF'
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
env/
ENV/
etsy/

# IDE
.vscode/
.idea/
*.swp
*.swo

# Data files
*.csv
*.parquet
*.db
*.sqlite

# Logs
*.log
logs/

# Environment
.env
config.env

# OS
.DS_Store
Thumbs.db

# Docker
.docker/
EOF
```

---

## **BƯỚC 4: TẠO DOCUMENTATION**

### 4.1 Main README
```bash
cat > etsy_analytics/README.md << 'EOF'
# Etsy Analytics Data System

Modern data warehouse and analytics platform for Etsy business intelligence.

## Quick Start

```bash
# 1. Setup environment
python scripts/setup_environment.py

# 2. Start infrastructure  
docker-compose -f infrastructure/docker-compose.yml up -d

# 3. Run data pipeline
python scripts/run_full_pipeline.py

# 4. Setup analytics
python scripts/setup_analytics.py
```

## Access Analytics
- **Metabase**: http://localhost:3000
- **Username**: admin@etsy.local
- **Password**: etsy123456

## Architecture

```
Raw CSV → Bronze → Silver → Gold → Analytics
   │        │       │       │        │
   └── CSV  └── Raw └── Clean └── Star └── Dashboards
  Files    Parquet Parquet Schema   Reports
```

## Project Structure

- `config/` - Configuration files
- `src/` - Source code modules
- `infrastructure/` - Docker & infrastructure
- `scripts/` - Utility scripts  
- `docs/` - Documentation
- `tests/` - Test suite
- `notebooks/` - Data exploration

## Development

```bash
# Install dependencies
make install

# Run tests
make test

# Format code
make format

# Run pipeline
make run-pipeline
```

See [docs/](docs/) for detailed documentation.
EOF
```

### 4.2 Configuration Files
```bash
# Database config
cat > etsy_analytics/config/database.py << 'EOF'
"""
Database configuration for Etsy Analytics
"""

import os
from dotenv import load_dotenv

load_dotenv()

# PostgreSQL Configuration
POSTGRES_CONFIG = {
    'host': os.getenv('POSTGRES_HOST', 'localhost'),
    'port': int(os.getenv('POSTGRES_PORT', 5432)),
    'database': os.getenv('POSTGRES_DB', 'etsy'),
    'user': os.getenv('POSTGRES_USER', 'etsy'),
    'password': os.getenv('POSTGRES_PASSWORD', 'etsy')
}

# Minio Configuration
MINIO_CONFIG = {
    'endpoint': os.getenv('MINIO_ENDPOINT', 'localhost:9000'),
    'access_key': os.getenv('MINIO_ROOT_USER', 'minioadmin'),
    'secret_key': os.getenv('MINIO_ROOT_PASSWORD', 'minioadmin123'),
    'secure': False
}

# Metabase Configuration
METABASE_CONFIG = {
    'url': os.getenv('METABASE_URL', 'http://localhost:3000'),
    'admin_email': os.getenv('METABASE_ADMIN_EMAIL', 'admin@etsy.local'),
    'admin_password': os.getenv('METABASE_ADMIN_PASSWORD', 'etsy123456')
}
EOF

# Config __init__.py
cat > etsy_analytics/config/__init__.py << 'EOF'
"""Configuration module for Etsy Analytics"""

from .settings import *
from .database import POSTGRES_CONFIG, MINIO_CONFIG, METABASE_CONFIG

__all__ = [
    'POSTGRES_CONFIG',
    'MINIO_CONFIG', 
    'METABASE_CONFIG'
]
EOF
```

---

## **BƯỚC 5: TEST & VERIFY**

### 5.1 Kiểm tra cấu trúc
```bash
cd etsy_analytics
tree  # hoặc ls -la để xem cấu trúc
```

### 5.2 Test import
```bash
cd etsy_analytics
python -c "from src.core import utils; print('Core utils OK')"
python -c "from src.storage import minio_client; print('Storage OK')" 
python -c "from config import POSTGRES_CONFIG; print('Config OK')"
```

### 5.3 Setup environment
```bash
cp .env.example .env
# Edit .env with your settings
```

### 5.4 Install dependencies
```bash
pip install -r requirements.txt
pip install -e .
```

### 5.5 Test quick setup
```bash
python scripts/quick_setup.py
```

---

## **BƯỚC 6: CLEANUP (Optional)**

### 6.1 Backup thư mục cũ
```bash
cd ..
mv etsy_data etsy_data_backup
mv etsy_analytics etsy_data
```

### 6.2 Xóa virtual environment cũ
```bash
rm -rf etsy_data_backup/etsy/  # virtual env cũ
```

---

## ✅ **KẾT QUẢ CUỐI**

```
etsy_data/                     # Clean, organized project
├── config/                    # All configuration
├── src/                       # Source code modules  
├── infrastructure/            # Docker & infrastructure
├── scripts/                   # Utility scripts
├── docs/                      # Documentation
├── tests/                     # Test suite
├── notebooks/                 # Data exploration
├── data/                      # Data storage
├── monitoring/                # Monitoring
├── setup.py                   # Package setup
├── Makefile                   # Development commands
└── README.md                  # Main documentation
```

**Professional data system structure! 🎯**
