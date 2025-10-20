# 📊 ETSY METABASE ANALYTICS SETUP

Complete analytics solution với **Metabase** + **PostgreSQL Star Schema** + **Minio Gold Layer**

## 🚀 QUICK START

### 1. Prerequisites
```bash
# Docker và Docker Compose
docker --version
docker-compose --version

# Python dependencies
pip install -r requirements_metabase.txt
```

### 2. One-Command Setup
```bash
# Complete setup (15-20 phút)
python setup_metabase_analytics.py
```

### 3. Access Your Analytics
- **Metabase Dashboard**: http://localhost:3000
- **Username**: admin@etsy.local  
- **Password**: etsy123456

## 📋 MANUAL SETUP (nếu cần)

### Step 1: Start Services
```bash
docker-compose up -d
```

### Step 2: Wait for Services (5-10 phút)
```bash
# Check services
docker ps
curl http://localhost:3000/api/health  # Metabase
docker exec postgres pg_isready -U etsy -d etsy  # PostgreSQL
```

### Step 3: Run Data Pipeline
```bash
python run_pipeline.py
```

### Step 4: Setup Metabase
```bash
python metabase_config.py
```

### Step 5: Sync Gold Layer
```bash
python minio_to_metabase.py
```

## 📊 AVAILABLE DASHBOARDS

### Executive Dashboard
- **Daily Revenue Trends**
- **Key Performance Indicators**
- **Customer Growth Metrics**
- **Order Volume Analysis**

### Sales Analytics
- **Revenue Over Time** (Line chart)
- **Top Products by Revenue** (Bar chart)
- **Monthly Performance Trends** (Multi-line)
- **Geographic Sales Distribution**

### Customer Analytics  
- **Customer Segments** (Pie chart)
- **RFM Analysis** (Scatter plot)
- **Customer Lifetime Value**
- **Churn Risk Analysis**

### Product Analytics
- **Product Performance Matrix**
- **Category Analysis**
- **ABC Classification**
- **Inventory Optimization**

## 🗄️ DATA SOURCES

### 1. PostgreSQL Star Schema
- **Connection**: localhost:5432/etsy
- **Tables**: 7 dimensions + 4 fact tables
- **Refresh**: Real-time

### 2. Minio Gold Layer (via SQLite)
- **Location**: `data/gold_analytics.db`
- **Tables**: Aggregated analytics datasets
- **Refresh**: Daily/On-demand

## 📈 SAMPLE QUERIES

### Revenue Trends
```sql
SELECT 
    dt.full_date,
    SUM(fs.net_sales) as total_revenue,
    COUNT(*) as order_count
FROM fact_sales fs
JOIN dim_time dt ON fs.sale_date_key = dt.time_key
WHERE dt.full_date >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY dt.full_date
ORDER BY dt.full_date;
```

### Top Products
```sql
SELECT 
    dp.title,
    dp.category,
    SUM(fs.net_sales) as total_revenue,
    SUM(fs.quantity_sold) as units_sold
FROM fact_sales fs
JOIN dim_product dp ON fs.product_key = dp.product_key
GROUP BY dp.product_key, dp.title, dp.category
ORDER BY total_revenue DESC
LIMIT 20;
```

### Customer Segments
```sql
SELECT 
    dc.customer_segment,
    COUNT(*) as customer_count,
    AVG(dc.customer_lifetime_value) as avg_clv
FROM dim_customer dc
WHERE dc.is_current = true
GROUP BY dc.customer_segment
ORDER BY avg_clv DESC;
```

## ⚙️ CONFIGURATION

### Environment Variables
```bash
# config.env
POSTGRES_USER=etsy
POSTGRES_PASSWORD=etsy
POSTGRES_DB=etsy
POSTGRES_PORT=5432

MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=minioadmin123
```

### Metabase Settings
```python
# metabase_config.py
METABASE_URL = "http://localhost:3000"
ADMIN_EMAIL = "admin@etsy.local"
ADMIN_PASSWORD = "etsy123456"
```

## 🔄 DATA REFRESH SCHEDULE

### Real-time (PostgreSQL)
- **Source**: Pipeline execution
- **Frequency**: On-demand hoặc scheduled
- **Latency**: < 1 minute

### Daily Aggregates (Gold Layer)
- **Source**: PostgreSQL → Minio → SQLite
- **Frequency**: Daily at 6 AM
- **Latency**: 30-60 minutes

### Metabase Cache
- **Metadata Sync**: Daily
- **Query Cache**: 1 hour
- **Dashboard Refresh**: 15 minutes

## 🛠️ CUSTOMIZATION

### Add New Questions
1. Open Metabase → "Ask a question"
2. Choose "Native query" 
3. Select "Etsy Star Schema" database
4. Write SQL query
5. Choose visualization type
6. Save to collection

### Create Custom Dashboard
1. "New Dashboard"
2. Add questions
3. Arrange layout
4. Setup filters
5. Schedule email reports

### Add New Data Source
```python
# In metabase_config.py
def add_custom_database(self, config):
    response = requests.post(
        f"{self.base_url}/api/database",
        json=config,
        headers=self._get_headers()
    )
    return response.json()
```

## 🔍 TROUBLESHOOTING

### Common Issues

#### Metabase won't start
```bash
# Check memory
docker stats
# Increase memory limit
export JAVA_TOOL_OPTIONS="-Xmx2g"
```

#### PostgreSQL connection failed
```bash
# Check connection
docker exec postgres pg_isready -U etsy -d etsy
# Reset database
docker-compose down -v
docker-compose up -d
```

#### No data in dashboards
```bash
# Run pipeline first
python run_pipeline.py
# Check data
docker exec postgres psql -U etsy -d etsy -c "SELECT COUNT(*) FROM fact_sales;"
```

#### Minio access denied
```bash
# Check credentials in config.env
# Verify bucket exists
docker exec minio mc ls myminio/
```

### Performance Optimization

#### Database Indexes
```sql
-- Add custom indexes for frequent queries
CREATE INDEX idx_sales_date_customer ON fact_sales(sale_date_key, customer_key);
CREATE INDEX idx_product_category ON dim_product(category, is_current);
```

#### Metabase Query Caching
```bash
# Enable query caching in Admin → Settings → Caching
# Set TTL based on data freshness requirements
```

## 📚 REFERENCES

- **Metabase Documentation**: https://www.metabase.com/docs/
- **PostgreSQL Star Schema**: `create_postgres_tables.sql`
- **MDM Configuration**: `mdm_config.py`
- **Pipeline Documentation**: `simple_pipeline.py`

## 📞 SUPPORT

Nếu gặp vấn đề:
1. Check logs: `docker-compose logs metabase`
2. Verify services: `docker ps`
3. Test connections manually
4. Review error messages trong pipeline logs
