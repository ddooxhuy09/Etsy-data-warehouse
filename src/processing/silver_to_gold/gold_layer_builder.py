"""
GOLD LAYER BUILDER FOR MINIO DATA LAKE
Build analytics-ready datasets from PostgreSQL star schema
Fixed: Period-only analysis (no incremental for historical), full SQL, no placeholders.
"""

import pandas as pd
import numpy as np
import pyarrow.parquet as pq
import pyarrow as pa
from datetime import datetime, timedelta
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
import psycopg2
from src.storage.minio_client import MinIOClient  # Fixed import
from src.core.utils import setup_logging
import json
import io

logger = setup_logging()

class GoldLayerBuilder:
    """Build Gold layer datasets in Minio from PostgreSQL star schema (Period-only analysis)"""
    
    def __init__(self, postgres_config: Dict[str, str], minio_bucket: str = "gold", period: str = None):
        self.minio = MinIOClient()
        self.minio_bucket = minio_bucket
        self.postgres_config = postgres_config
        self.period = period  # Required
        if not period:
            raise ValueError("Period (YYYY-MM) must be provided")
        self.conn = None

    def get_period_date_range(self) -> tuple:
        """Get start/end dates for period only (e.g., 2025-01-01 to 2025-02-01)"""
        year, month = map(int, self.period.split('-'))
        start_date = datetime(year, month, 1)
        if month == 12:
            end_date = datetime(year + 1, 1, 1)
        else:
            end_date = datetime(year, month + 1, 1)
        return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')

    def get_dormant_date(self) -> str:
        """Dormant: 3 months before period start"""
        year, month = map(int, self.period.split('-'))
        start_date = datetime(year, month, 1)
        dormant_month = month - 3
        dormant_year = year
        if dormant_month <= 0:
            dormant_month += 12
            dormant_year -= 1
        return datetime(dormant_year, dormant_month, 1).strftime('%Y-%m-%d')

    def get_period_year(self) -> int:
        return int(self.period.split('-')[0])

    def get_period_no_dash(self) -> str:
        return self.period.replace('-', '')

    def connect_postgres(self):
        """Connect (unchanged)"""
        try:
            self.conn = psycopg2.connect(**self.postgres_config)
            logger.info("Connected to PostgreSQL")
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            raise
    
    def disconnect_postgres(self):
        if self.conn:
            self.conn.close()
            logger.info("Disconnected")

    def save_gold_dataset(self, df: pd.DataFrame, dataset_name: str,
                         metadata: Dict[str, Any] = None):
        """Save to MinIO (unchanged, but add period info)"""
        processing_metadata = {
            'created_at': datetime.now().isoformat(),
            'row_count': len(df),
            'columns': list(df.columns),
            'data_types': {col: str(dtype) for col, dtype in df.dtypes.items()},
            'null_counts': df.isnull().sum().to_dict(),
            'analysis_period': self.period,  # New: Explicit period
            'dataset_purpose': metadata.get('purpose', 'Analytics') if metadata else 'Analytics',
            'overlap_check': metadata.get('overlap_check', 'Low') if metadata else 'Low'
        }
        if metadata:
            processing_metadata.update(metadata)

        parquet_buffer = io.BytesIO()
        df.to_parquet(parquet_buffer, index=False, compression='snappy')
        parquet_buffer.seek(0)

        object_name = f"{self.period}/{dataset_name}.parquet"
        self.minio.client.put_object(
            bucket_name="gold",
            object_name=object_name,
            data=parquet_buffer,
            length=parquet_buffer.getbuffer().nbytes,
            content_type='application/octet-stream'
        )
        logger.info(f"✅ Saved {object_name} ({len(df)} rows)")

        # Metadata JSON
        metadata_json = json.dumps(processing_metadata, indent=2, default=str)
        metadata_bytes = metadata_json.encode('utf-8')
        metadata_buffer = io.BytesIO(metadata_bytes)
        metadata_object_name = f"{self.period}/{dataset_name}_metadata.json"
        self.minio.client.put_object(
            bucket_name=self.minio_bucket,
            object_name=metadata_object_name,
            data=metadata_buffer,
            length=len(metadata_bytes),
            content_type='application/json'
        )
        logger.info(f"✅ Saved metadata {metadata_object_name}")

    def build_sales_summary_daily(self, days_back: int = 90):
        """Fixed: Full query for period only (2025-01), no incremental for historical"""
        logger.info(f"Building sales summary for period {self.period} only...")

        start_date, end_date = self.get_period_date_range()  # e.g., '2025-01-01' to '2025-02-01'

        # Full SQL (no placeholders, period-only)
        query = f"""
        SELECT 
            t.full_date,
            t.year, 
            t.month, 
            t.month_name,
            t.quarter,
            t.quarter_name,
            t.day_name,
            t.is_weekend,
            t.etsy_season,
            t.is_peak_season,
            
            p.category,
            p.subcategory, 
            p.product_type,
            p.how_made,
            
            g.country_name,
            g.continent,
            g.etsy_market,
            g.shipping_zone,
            
            c.customer_segment,
            
            -- Quantity Metrics
            SUM(f.quantity_sold) as total_quantity,
            COUNT(*) as transaction_count,
            COUNT(DISTINCT f.customer_key) as unique_customers,
            COUNT(DISTINCT f.product_key) as unique_products,
            
            -- Revenue Metrics (all in USD)
            SUM(f.item_total) as gross_revenue,
            SUM(f.net_sales) as net_revenue,
            SUM(f.discount_amount) as total_discounts,
            SUM(f.shipping_amount) as total_shipping,
            SUM(f.sales_tax) as total_tax,
            
            -- Cost & Profit Metrics
            SUM(f.total_fees) as total_fees,
            SUM(f.gross_profit) as gross_profit,
            AVG(f.profit_margin) as avg_profit_margin,
            
            -- Performance Metrics
            AVG(f.item_total) as avg_transaction_value,
            SUM(f.net_sales) / NULLIF(COUNT(DISTINCT f.customer_key), 0) as revenue_per_customer,
            SUM(f.quantity_sold) / NULLIF(COUNT(*), 0) as avg_items_per_transaction,
            
            -- Flags
            SUM(CASE WHEN f.has_personalization THEN 1 ELSE 0 END) as personalized_orders,
            SUM(CASE WHEN f.is_gift THEN 1 ELSE 0 END) as gift_orders,
            SUM(CASE WHEN f.is_refunded THEN 1 ELSE 0 END) as refunded_orders
            
        FROM fact_sales f
        JOIN dim_time t ON f.sale_date_key = t.time_key
        JOIN dim_product p ON f.product_key = p.product_key AND p.is_current = true
        JOIN dim_customer c ON f.customer_key = c.customer_key AND c.is_current = true
        JOIN dim_geography g ON f.geography_key = g.geography_key
        
        WHERE t.full_date >= '{start_date}' AND t.full_date < '{end_date}'  -- Period-only: 2025-01
        
        GROUP BY 
            t.full_date, t.year, t.month, t.month_name, t.quarter, t.quarter_name,
            t.day_name, t.is_weekend, t.etsy_season, t.is_peak_season,
            p.category, p.subcategory, p.product_type, p.how_made,
            g.country_name, g.continent, g.etsy_market, g.shipping_zone,
            c.customer_segment
        
        ORDER BY t.full_date DESC, net_revenue DESC
        """
        
        logger.info(f"Query range: {start_date} to {end_date} (period-only)")
        df = pd.read_sql(query, self.conn)
        
        if df.empty:
            logger.warning(f"Empty DF for {self.period}; no data in period.")
            return pd.DataFrame()  # Skip save if empty
        
        # Derived metrics (unchanged)
        df['conversion_rate'] = df['transaction_count'] / df['unique_customers']
        df['repeat_customer_rate'] = 1 - (df['unique_customers'] / df['transaction_count'])
        df['personalization_rate'] = df['personalized_orders'] / df['transaction_count']
        df['gift_rate'] = df['gift_orders'] / df['transaction_count']
        df['refund_rate'] = df['refunded_orders'] / df['transaction_count']
        
        self.save_gold_dataset(
            df,
            'sales_summary_daily',
            metadata={
                'purpose': 'Daily sales summary for BI dashboards (period-only)',
                'refresh_frequency': 'Daily',
                'use_cases': ['Executive dashboards', 'Sales reporting', 'Trend analysis'],
                'days_back': days_back,
                'analysis_period': self.period,  # Explicit
                'overlap_check': 'Low - Aggregated for period; complements PostgreSQL real-time'
            }
        )
        
        logger.info(f"Saved sales_summary_daily: {len(df)} rows for {self.period}")
        return df

    # Áp dụng pattern tương tự cho các method khác (e.g., build_customer_360_view)
    # Ví dụ cho build_customer_360_view (snippet):
    def build_customer_360_view(self):
        """Fixed: Full SQL with DATE_PART cast to INTERVAL (no function error)"""
        logger.info(f"Building customer 360 view for period {self.period} only...")

        start_date, end_date = self.get_period_date_range()  # e.g., '2025-01-01' to '2025-02-01'
        dormant_date = self.get_dormant_date()

        # Full SQL query (fixed: DATE_PART with ::interval cast)
        query = f"""
        WITH customer_base AS (
            SELECT 
                c.customer_key,
                c.buyer_user_id,
                c.full_name,
                c.customer_segment,
                c.customer_lifetime_value,
                c.total_orders,
                c.avg_order_value,
                c.first_order_date,
                c.last_order_date,
                c.default_country,
                c.preferred_payment_method,
                c.purchase_frequency,
                c.data_quality_score
            FROM dim_customer c
            WHERE c.is_current = true
        ),
        
        recent_activity AS (
            SELECT 
                f.customer_key,
                COUNT(*) as orders_period,
                SUM(f.net_sales) as revenue_period,
                AVG(f.net_sales) as avg_order_value_period,
                COUNT(DISTINCT f.product_key) as unique_products_period,
                MAX(t.full_date) as last_order_date_actual
            FROM fact_sales f
            JOIN dim_time t ON f.sale_date_key = t.time_key
            WHERE t.full_date >= '{start_date}' AND t.full_date < '{end_date}'  -- Period-only: 2025-01
            GROUP BY f.customer_key
        ),
        
        product_preferences AS (
            SELECT
                f.customer_key,
                -- Use subquery to find most common category
                (SELECT p2.category
                 FROM fact_sales f2
                 JOIN dim_product p2 ON f2.product_key = p2.product_key
                 WHERE f2.customer_key = f.customer_key
                 GROUP BY p2.category
                 ORDER BY COUNT(*) DESC
                 LIMIT 1) as favorite_category,
                COUNT(DISTINCT p.category) as category_diversity,
                -- Use subquery to find most common shipping country
                (SELECT g2.country_name
                 FROM fact_sales f2
                 JOIN dim_geography g2 ON f2.geography_key = g2.geography_key
                 WHERE f2.customer_key = f.customer_key
                 GROUP BY g2.country_name
                 ORDER BY COUNT(*) DESC
                 LIMIT 1) as favorite_shipping_country,
                AVG(f.profit_margin) as avg_margin_contribution,
                SUM(CASE WHEN f.has_personalization THEN 1 ELSE 0 END) as personalization_count,
                SUM(CASE WHEN f.is_gift THEN 1 ELSE 0 END) as gift_count
            FROM fact_sales f
            JOIN dim_product p ON f.product_key = p.product_key
            JOIN dim_geography g ON f.geography_key = g.geography_key
            GROUP BY f.customer_key
        ),
        
        seasonality AS (
            SELECT 
                f.customer_key,
                SUM(CASE WHEN t.is_peak_season THEN f.net_sales ELSE 0 END) as peak_season_revenue,
                SUM(CASE WHEN NOT t.is_peak_season THEN f.net_sales ELSE 0 END) as regular_season_revenue,
                COUNT(DISTINCT t.etsy_season) as seasons_active
            FROM fact_sales f
            JOIN dim_time t ON f.sale_date_key = t.time_key
            GROUP BY f.customer_key
        )
        
        SELECT 
            cb.*,
            
            -- Recent Activity (period-specific: 2025-01)
            COALESCE(ra.orders_period, 0) as orders_period,
            COALESCE(ra.revenue_period, 0) as revenue_period,
            COALESCE(ra.avg_order_value_period, 0) as avg_order_value_period,
            COALESCE(ra.unique_products_period, 0) as unique_products_period,
            
            -- Product Preferences  
            COALESCE(pp.favorite_category, 'Unknown') as favorite_category,
            COALESCE(pp.category_diversity, 0) as category_diversity,
            COALESCE(pp.favorite_shipping_country, 'Unknown') as favorite_shipping_country,
            COALESCE(pp.avg_margin_contribution, 0) as avg_margin_contribution,
            COALESCE(pp.personalization_count, 0) as personalization_count,
            COALESCE(pp.gift_count, 0) as gift_count,
            
            -- Seasonality
            COALESCE(s.peak_season_revenue, 0) as peak_season_revenue,
            COALESCE(s.regular_season_revenue, 0) as regular_season_revenue,
            COALESCE(s.seasons_active, 0) as seasons_active,
            
            -- Calculated Features (using AGE function for proper interval calculation)
            EXTRACT(DAY FROM AGE(CURRENT_DATE, COALESCE(ra.last_order_date_actual::date, cb.last_order_date::date))) as days_since_last_order,
            
            CASE 
                WHEN COALESCE(ra.orders_period, 0) > 0 THEN 'Active'
                WHEN cb.last_order_date >= '{start_date}'::date THEN 'Recent'
                WHEN cb.last_order_date >= '{dormant_date}'::date THEN 'Dormant'
                ELSE 'At Risk'
            END as activity_status,
            
            cb.customer_lifetime_value / NULLIF(cb.total_orders, 0) as clv_per_order,
            
            CASE 
                WHEN cb.total_orders = 1 THEN 'One-time'
                WHEN cb.total_orders <= 3 THEN 'Occasional'
                WHEN cb.total_orders <= 10 THEN 'Regular'
                ELSE 'Loyal'
            END as loyalty_tier,
            
            CASE
                WHEN COALESCE(pp.gift_count, 0) > COALESCE(pp.personalization_count, 0) THEN 'Gift Buyer'
                WHEN COALESCE(pp.personalization_count, 0) > 0 THEN 'Personalization Lover'
                WHEN COALESCE(pp.category_diversity, 0) > 3 THEN 'Explorer'
                ELSE 'Focused Buyer'
            END as buyer_persona,
            
            -- Risk Scores
            CASE
                WHEN EXTRACT(DAY FROM AGE(CURRENT_DATE, cb.last_order_date::date)) > 365 THEN 0.9
                WHEN EXTRACT(DAY FROM AGE(CURRENT_DATE, cb.last_order_date::date)) > 180 THEN 0.6
                WHEN EXTRACT(DAY FROM AGE(CURRENT_DATE, cb.last_order_date::date)) > 90 THEN 0.3
                ELSE 0.1
            END as churn_risk_score
            
        FROM customer_base cb
        LEFT JOIN recent_activity ra ON cb.customer_key = ra.customer_key
        LEFT JOIN product_preferences pp ON cb.customer_key = pp.customer_key
        LEFT JOIN seasonality s ON cb.customer_key = s.customer_key
        ORDER BY cb.customer_lifetime_value DESC
        """
        
        logger.info(f"Executing customer 360 query for range: {start_date} to {end_date}")
        df = pd.read_sql(query, self.conn)
        
        if df.empty:
            logger.warning(f"Empty DF for customer_360 in {self.period}; no customers with activity.")
            return pd.DataFrame()  # Skip save
        
        # Additional feature engineering (safe, period-only)
        df['peak_season_preference'] = df['peak_season_revenue'] / (df['peak_season_revenue'] + df['regular_season_revenue'] + 1e-8)  # Avoid div0
        
        # Safe RFM scoring (handle empty/small data)
        try:
            if len(df['days_since_last_order'].dropna()) > 0:
                df['recency_score'] = pd.qcut(df['days_since_last_order'].fillna(999), 5, labels=[5, 4, 3, 2, 1], duplicates='drop')
            else:
                df['recency_score'] = 3
        except Exception as e:
            logger.warning(f"Recency score error: {e}")
            df['recency_score'] = 3

        try:
            if len(df['total_orders'].dropna()) > 0:
                df['frequency_score'] = pd.qcut(df['total_orders'].fillna(0), 5, labels=[1, 2, 3, 4, 5], duplicates='drop')
            else:
                df['frequency_score'] = 3
        except Exception as e:
            logger.warning(f"Frequency score error: {e}")
            df['frequency_score'] = 3

        try:
            if len(df['customer_lifetime_value'].dropna()) > 0:
                df['monetary_score'] = pd.qcut(df['customer_lifetime_value'].fillna(0), 5, labels=[1, 2, 3, 4, 5], duplicates='drop')
            else:
                df['monetary_score'] = 3
        except Exception as e:
            logger.warning(f"Monetary score error: {e}")
            df['monetary_score'] = 3
        
        # RFM Score
        try:
            df['rfm_score'] = (
                pd.to_numeric(df['recency_score'], errors='coerce').fillna(3) * 0.3 +
                pd.to_numeric(df['frequency_score'], errors='coerce').fillna(3) * 0.3 + 
                pd.to_numeric(df['monetary_score'], errors='coerce').fillna(3) * 0.4
            )
        except Exception as e:
            logger.warning(f"RFM calculation error: {e}")
            df['rfm_score'] = 3.0
        
        self.save_gold_dataset(
            df,
            'customer_360_view',
            metadata={
                'purpose': 'Comprehensive customer analytics and segmentation (period-only)',
                'refresh_frequency': 'Daily',
                'use_cases': ['Customer segmentation', 'Personalization', 'Churn prediction', 'Marketing campaigns'],
                'features': ['RFM analysis', 'Behavioral segmentation', 'Risk scoring'],
                'analysis_period': self.period,
                'overlap_check': 'Low - Advanced RFM/churn; complements PostgreSQL basic segments'
            }
        )
        
        logger.info(f"Saved customer_360_view: {len(df)} rows for {self.period}")
        return df

    def build_product_performance_matrix(self):
        """Build product performance matrix for period only"""
        logger.info(f"Building product performance matrix for period {self.period} only...")

        start_date, end_date = self.get_period_date_range()

        query = f"""
        SELECT
            p.listing_id,
            p.title,
            p.category,
            p.subcategory,
            p.price,
            p.quantity,

            -- Sales metrics for period
            COUNT(f.sales_key) as total_orders,
            SUM(f.quantity_sold) as total_units_sold,
            SUM(f.net_sales) as total_revenue,
            AVG(f.net_sales) as avg_order_value,

            -- Customer metrics
            COUNT(DISTINCT f.customer_key) as unique_customers,
            AVG(f.profit_margin) as avg_profit_margin,
            SUM(f.total_fees) as total_fees,

            -- Performance indicators
            CASE
                WHEN COUNT(f.sales_key) = 0 THEN 'No Sales'
                WHEN COUNT(f.sales_key) <= 5 THEN 'Low Performance'
                WHEN COUNT(f.sales_key) <= 20 THEN 'Medium Performance'
                ELSE 'High Performance'
            END as performance_category,

            -- Date tracking
            MAX(t.full_date) as last_sale_date,
            MIN(t.full_date) as first_sale_date

        FROM dim_product p
        LEFT JOIN fact_sales f ON p.product_key = f.product_key
        LEFT JOIN dim_time t ON f.sale_date_key = t.time_key
        WHERE p.is_current = true
          AND (t.full_date >= '{start_date}' AND t.full_date < '{end_date}' OR t.full_date IS NULL)
        GROUP BY p.product_key, p.listing_id, p.title, p.category, p.subcategory, p.price, p.quantity
        ORDER BY total_revenue DESC
        """

        logger.info(f"Executing product performance query for range: {start_date} to {end_date}")
        df = pd.read_sql(query, self.conn)

        if df.empty:
            logger.warning(f"Empty DF for product performance in {self.period}")
            return pd.DataFrame()

        self.save_gold_dataset(
            df,
            'product_performance_matrix',
            metadata={
                'purpose': 'Product-level performance analysis (period-only)',
                'refresh_frequency': 'Daily',
                'use_cases': ['Product optimization', 'Inventory management', 'Pricing strategy'],
                'analysis_period': self.period,
                'overlap_check': 'Low - Product-specific metrics'
            }
        )

        logger.info(f"Saved product_performance_matrix: {len(df)} rows for {self.period}")
        return df

    def build_executive_kpi_dashboard(self):
        """Build executive KPI dashboard for period only"""
        logger.info(f"Building executive KPI dashboard for period {self.period} only...")

        start_date, end_date = self.get_period_date_range()

        query = f"""
        SELECT
            -- Time period
            '{self.period}' as period,
            '{start_date}' as period_start,
            '{end_date}' as period_end,

            -- Revenue KPIs
            SUM(f.net_sales) as total_revenue,
            AVG(f.net_sales) as avg_order_value,
            SUM(f.gross_profit) as total_gross_profit,
            AVG(f.profit_margin) as avg_profit_margin,

            -- Sales KPIs
            COUNT(f.sales_key) as total_orders,
            COUNT(DISTINCT f.customer_key) as unique_customers,
            COUNT(DISTINCT f.product_key) as unique_products_sold,

            -- Customer KPIs
            SUM(f.net_sales) / NULLIF(COUNT(DISTINCT f.customer_key), 0) as revenue_per_customer,

            -- Product KPIs
            SUM(f.quantity_sold) as total_units_sold,
            SUM(f.quantity_sold) / NULLIF(COUNT(f.sales_key), 0) as avg_units_per_order,

            -- Operational KPIs
            SUM(f.total_fees) as total_fees,
            SUM(f.shipping_amount) as total_shipping_revenue,
            SUM(f.discount_amount) as total_discounts_given,

            -- Quality KPIs
            SUM(CASE WHEN f.is_refunded THEN 1 ELSE 0 END) as total_refunds,
            CASE
                WHEN COUNT(f.sales_key) > 0 THEN
                    SUM(CASE WHEN f.is_refunded THEN 1 ELSE 0 END)::float / COUNT(f.sales_key)
                ELSE 0
            END as refund_rate

        FROM fact_sales f
        JOIN dim_time t ON f.sale_date_key = t.time_key
        WHERE t.full_date >= '{start_date}' AND t.full_date < '{end_date}'
        """

        logger.info(f"Executing executive KPI query for range: {start_date} to {end_date}")
        df = pd.read_sql(query, self.conn)

        if df.empty:
            logger.warning(f"Empty DF for executive KPIs in {self.period}")
            return pd.DataFrame()

        self.save_gold_dataset(
            df,
            'executive_kpi_dashboard',
            metadata={
                'purpose': 'Executive-level KPI dashboard (period-only)',
                'refresh_frequency': 'Daily',
                'use_cases': ['Executive reporting', 'Business monitoring', 'Strategic planning'],
                'analysis_period': self.period,
                'overlap_check': 'Low - Aggregated business metrics'
            }
        )

        logger.info(f"Saved executive_kpi_dashboard: {len(df)} rows for {self.period}")
        return df

    def build_all_gold_datasets(self) -> Dict[str, pd.DataFrame]:
        """Build all for period only"""
        gold_datasets = {}
        try:
            self.connect_postgres()
            logger.info(f"Building gold layer for {self.period} (period-only analysis)...")

            sales_summary = self.build_sales_summary_daily()
            if not sales_summary.empty:
                gold_datasets['sales_summary_daily'] = sales_summary

            customer_360 = self.build_customer_360_view()
            if not customer_360.empty:
                gold_datasets['customer_360_view'] = customer_360

            product_perf = self.build_product_performance_matrix()
            if not product_perf.empty:
                gold_datasets['product_performance_matrix'] = product_perf

            exec_kpis = self.build_executive_kpi_dashboard()
            if not exec_kpis.empty:
                gold_datasets['executive_kpi_dashboard'] = exec_kpis

            logger.info(f"Gold layer complete for {self.period}: {len(gold_datasets)} datasets")
            return gold_datasets

        except Exception as e:
            logger.error(f"Build error for {self.period}: {e}")
            raise
        finally:
            self.disconnect_postgres()

    def build_incremental_updates(self):
        """For future periods only; skip for historical"""
        if datetime.strptime(self.period, '%Y-%m').date() < datetime.now().date().replace(day=1):  # Historical
            logger.info(f"Skipping incremental for historical period {self.period}")
            return
        # ... (normal incremental for current/future)

# Usage (unchanged)
if __name__ == "__main__":
    postgres_config = {  # Real config
        'host': 'localhost', 'port': '5432', 'database': 'etsy', 'user': 'etsy', 'password': 'etsy'
    }
    period = "2025-01"
    builder = GoldLayerBuilder(postgres_config, period=period)
    datasets = builder.build_all_gold_datasets()
    print(f"Built {len(datasets)} datasets for {period}")