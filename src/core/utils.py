import pandas as pd
import numpy as np
import logging
from pathlib import Path
from datetime import datetime
import re
from typing import Dict, Any, Optional, List
from config.config import DATA_FILES, DATE_FORMATS
import pyarrow as pa

def setup_logging():
    """Setup basic logging"""
    logging.basicConfig(
        level=logging.DEBUG,  # Changed from INFO to DEBUG to show debug logs
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    return logging.getLogger(__name__)


def extract_id_from_info(info_str):
    """Extract ID from Info column in statement data"""
    if pd.isna(info_str):
        return None, None, None

    info_str = str(info_str).strip()

    # Order #3567680181
    if info_str.startswith('Order #'):
        match = re.search(r'Order #(\d+)', info_str)
        if match:
            return match.group(1), 'Order ID', 'Order'

    # Listing #1834049792
    if info_str.startswith('Listing #'):
        match = re.search(r'Listing #(\d+)', info_str)
        if match:
            return match.group(1), 'Listing ID', 'Listing'

    # Transaction patterns
    patterns = [
        (r'transaction:\s*(\d+)', 'Transaction ID', 'transaction'),
        (r'listing:\s*(\d+)', 'Listing ID', 'listing'),
        (r'order:\s*(\d+)', 'Order ID', 'order'),
        (r'auto-renew sold\s*:\s*(\d+)', 'Listing ID', 'auto-renew sold'),
        (r'multi-quantity:\s*(\d+)', 'Transaction ID', 'multi-quantity'),
        (r'renew sold auto credit:\s*(\d+)', 'Listing ID', 'renew sold auto credit')
    ]

    for pattern, id_type, desc in patterns:
        match = re.search(pattern, info_str)
        if match:
            return match.group(1), id_type, desc

    # Special cases
    if 'Etsy Plus listing credits' in info_str:
        return None, None, 'Etsy Plus listing credits'

    if info_str.startswith('Bill for click-throughs'):
        return None, None, info_str

    return None, None, info_str

def clean_date_to_yyyymmdd(series: pd.Series, date_format: str) -> pd.Series:
    """Clean date columns to yyyyMMdd format"""
    return pd.to_datetime(series, format=date_format, errors='coerce').dt.strftime('%Y%m%d')

def extract_product_variations(variation_str: str) -> Dict[str, Any]:
    """Enhanced variation parsing for product dimensions"""
    if pd.isna(variation_str) or variation_str == '':
        return {
            'size': None,
            'style': None, 
            'color': None,
            'material': None,
            'personalization': None,
            'other_attributes': {}
        }
    
    # Clean up the string
    variation_str = str(variation_str).replace('\n', ' ').replace('\r', ' ').strip()
    
    # Parse key-value pairs
    result = {
        'size': None,
        'style': None,
        'color': None, 
        'material': None,
        'personalization': None,
        'other_attributes': {}
    }
    
    # Split by comma, but be careful with commas inside values
    pairs = re.split(r',\s*(?=[A-Za-z]+:)', variation_str)
    
    for pair in pairs:
        if ':' in pair:
            key, value = pair.split(':', 1)
            key = key.strip().lower()
            value = value.strip()
            
            # Map to standard attributes
            if any(word in key for word in ['size']):
                result['size'] = value
            elif any(word in key for word in ['style', 'type']):
                result['style'] = value
            elif any(word in key for word in ['color', 'colour']):
                result['color'] = value
            elif any(word in key for word in ['material']):
                result['material'] = value
            elif any(word in key for word in ['personalization', 'custom', 'name']):
                result['personalization'] = value
            else:
                result['other_attributes'][key] = value
    
    return result


def clean_currency_amount(amount_str: str) -> float:
    """Clean currency amounts and convert to float"""
    if pd.isna(amount_str) or amount_str == '':
        return 0.0
    
    # Convert to string and clean
    amount_str = str(amount_str).strip()
    
    # Remove currency symbols and spaces
    amount_str = re.sub(r'[^\d\.\-\(\)]', '', amount_str)
    
    # Handle negative amounts in parentheses
    if amount_str.startswith('(') and amount_str.endswith(')'):
        amount_str = '-' + amount_str[1:-1]
    
    try:
        return float(amount_str)
    except:
        return 0.0


def clean_text_field(text: str, max_length: int = None) -> str:
    """Clean text fields for database storage"""
    if pd.isna(text) or text == '':
        return None
    
    # Convert to string and clean
    text = str(text).strip()
    
    # Remove extra whitespace
    text = ' '.join(text.split())
    
    # Truncate if needed
    if max_length and len(text) > max_length:
        text = text[:max_length].strip()
    
    return text if text else None

def convert_columns_to_snake_case(df: pd.DataFrame) -> pd.DataFrame:
    """Convert column names to snake_case"""
    df.columns = df.columns.str.strip().str.lower().str.replace(' ', '_').str.replace('(', '').str.replace(')', '')
    return df

def ensure_proper_data_types(df: pd.DataFrame, data_type: str) -> pd.DataFrame:
    """Ensure proper data types based on data_type"""
    # Example implementation; expand as needed
    if 'date' in df.columns.str.lower().tolist():
        date_cols = [col for col in df.columns if 'date' in col.lower()]
        for col in date_cols:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    
    numeric_cols = [col for col in df.columns if any(word in col.lower() for word in ['amount', 'price', 'quantity', 'fee', 'net'])]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    
    return df


def infer_pyarrow_schema(df: pd.DataFrame) -> pa.Schema:
    """Infer a PyArrow schema from a pandas DataFrame, including list columns."""
    fields: List[pa.Field] = []
    for col in df.columns:
        series = df[col]

        # Determine if column is a list-like of strings
        is_list_column = False
        sample = series.dropna().iloc[0] if series.dropna().shape[0] > 0 else None
        if isinstance(sample, list):
            is_list_column = True

        if is_list_column:
            arrow_type = pa.list_(pa.string())
        elif pd.api.types.is_integer_dtype(series):
            # Use int64 to be safe for pandas nullable ints
            arrow_type = pa.int64()
        elif pd.api.types.is_float_dtype(series):
            arrow_type = pa.float64()
        elif pd.api.types.is_bool_dtype(series):
            arrow_type = pa.bool_()
        elif pd.api.types.is_datetime64_any_dtype(series):
            arrow_type = pa.timestamp('ns')
        else:
            # Fallback to string for objects and all-null columns
            arrow_type = pa.string()

        fields.append(pa.field(col, arrow_type))

    return pa.schema(fields)


def get_schema_for_dataframe(data_type: str, df: pd.DataFrame) -> pa.Schema:
    """Build explicit PyArrow schema per dataset, with fallbacks for unknown columns.

    data_type: one of 'listing', 'sold_orders', 'sold_order_items', 'statement', 'deposits', 'direct_checkout'.
    """
    # Per-dataset preferred type mappings (keys are lowercase column names)
    dataset_mappings: Dict[str, Dict[str, pa.DataType]] = {
        # 6) Listing
        'listing': {
            'title': pa.string(),
            'description': pa.string(),
            'price': pa.float64(),
            'currency_code': pa.string(),
            'quantity': pa.int64(),
            'tags': pa.string(),
            'materials': pa.string(),
            'image1': pa.string(),
            'image2': pa.string(),
            'image3': pa.string(),
            'image4': pa.string(),
            'image5': pa.string(),
            'image6': pa.string(),
            'image7': pa.string(),
            'image8': pa.string(),
            'image9': pa.string(),
            'image10': pa.string(),
            'variation_1_type': pa.string(),
            'variation_1_name': pa.string(),
            'variation_1_values': pa.string(),
            'variation_2_type': pa.string(),
            'variation_2_name': pa.string(),
            'variation_2_values': pa.string(),
            'sku': pa.list_(pa.string()),
            'tags_list': pa.list_(pa.string()),
            'materials_list': pa.list_(pa.string()),
            'description_clean': pa.string(),
            'story': pa.string(),
            'material': pa.string(),
            'dimensions': pa.string(),
            'color': pa.string(),
            'how_made': pa.string(),
            'package': pa.string(),
            'instructions': pa.string(),
            'how_use': pa.string(),
            'fit_for': pa.string(),
            'note': pa.string(),
            'country': pa.string(),
        },
        # 5) Sold Orders
        'sold_orders': {
            'sale_date': pa.timestamp('ns'),
            'order_id': pa.int64(),
            'buyer_user_id': pa.string(),
            'full_name': pa.string(),
            'first_name': pa.string(),
            'last_name': pa.string(),
            'number_of_items': pa.float64(),
            'payment_method': pa.string(),
            'date_shipped': pa.timestamp('ns'),
            'street_1': pa.string(),
            'street_2': pa.string(),
            'ship_city': pa.string(),
            'ship_state': pa.string(),
            'ship_zipcode': pa.string(),
            'ship_country': pa.string(),
            'currency': pa.string(),
            'order_value': pa.float64(),
            'coupon_code': pa.string(),
            'coupon_details': pa.string(),
            'discount_amount': pa.float64(),
            'shipping_discount': pa.float64(),
            'shipping': pa.float64(),
            'sales_tax': pa.float64(),
            'order_total': pa.float64(),
            'status': pa.float64(),
            'card_processing_fees': pa.float64(),
            'order_net': pa.float64(),
            'adjusted_order_total': pa.float64(),
            'adjusted_card_processing_fees': pa.float64(),
            'adjusted_net_order_amount': pa.float64(),
            'buyer': pa.string(),
            'order_type': pa.string(),
            'payment_type': pa.string(),
            'in_person_discount': pa.float64(),
            'in_person_location': pa.float64(),
            'sku': pa.list_(pa.string()),
        },
        # 4) Sold Order Items
        'sold_order_items': {
            'sale_date': pa.timestamp('ns'),
            'item_name': pa.string(),
            'buyer': pa.string(),
            'quantity': pa.float64(),
            'price': pa.float64(),
            'coupon_code': pa.string(),
            'coupon_details': pa.string(),
            'discount_amount': pa.float64(),
            'shipping_discount': pa.float64(),
            'order_shipping': pa.float64(),
            'order_sales_tax': pa.int64(),
            'item_total': pa.float64(),
            'currency': pa.string(),
            'transaction_id': pa.int64(),
            'listing_id': pa.int64(),
            'date_paid': pa.timestamp('ns'),
            'date_shipped': pa.timestamp('ns'),
            'ship_name': pa.string(),
            'ship_address1': pa.string(),
            'ship_address2': pa.string(),
            'ship_city': pa.string(),
            'ship_state': pa.string(),
            'ship_zipcode': pa.string(),
            'ship_country': pa.string(),
            'order_id': pa.int64(),
            'variations': pa.string(),
            'order_type': pa.string(),
            'listings_type': pa.string(),
            'payment_type': pa.string(),
            'in_person_discount': pa.float64(),
            'in_person_location': pa.float64(),
            'vat_paid_by_buyer': pa.float64(),
            'sku': pa.string(),
            'size': pa.string(),
            'style': pa.string(),
            'color': pa.string(),
            'material': pa.string(),
            'personalization': pa.string(),
        },
        # 2) Statement
        'statement': {
            'date': pa.timestamp('ns'),
            'type': pa.string(),
            'title': pa.string(),
            'info': pa.string(),
            'currency': pa.string(),
            'amount': pa.float64(),
            'fees__and___taxes': pa.float64(),
            'net': pa.float64(),
            'tax__details': pa.float64(),
            'extracted_id': pa.string(),
            'id_type': pa.string(),
            'info_description': pa.string(),
            'revenue_type': pa.string(),
            'fee_type': pa.string(),
        },
        # 1) Deposits
        'deposits': {
            'date': pa.timestamp('ns'),
            'amount': pa.float64(),
            'currency': pa.string(),
            'status': pa.string(),
            'bank__account__ending__digits': pa.int64(),
        },
        # 3) Direct Checkout
        'direct_checkout': {
            'payment_id': pa.int64(),
            'buyer_username': pa.string(),
            'buyer_name': pa.string(),
            'order_id': pa.int64(),
            'gross_amount': pa.float64(),
            'fees': pa.float64(),
            'net_amount': pa.float64(),
            'posted_gross': pa.float64(),
            'posted_fees': pa.float64(),
            'posted_net': pa.float64(),
            'adjusted_gross': pa.float64(),
            'adjusted_fees': pa.float64(),
            'adjusted_net': pa.float64(),
            'currency': pa.string(),
            'listing_amount': pa.float64(),
            'listing_currency': pa.string(),
            'exchange_rate': pa.float64(),
            'vat_amount': pa.float64(),
            'gift_card_applied?': pa.string(),
            'status': pa.string(),
            'funds_available': pa.string(),
            'order_date': pa.timestamp('ns'),
            'buyer': pa.string(),
            'order_type': pa.string(),
            'payment_type': pa.string(),
            'refund_amount': pa.float64(),
        },
    }

    preferred: Dict[str, pa.DataType] = dataset_mappings.get((data_type or '').lower(), {})

    fields: List[pa.Field] = []
    for col in df.columns:
        lower = col.lower()
        series = df[col]

        if lower in preferred:
            fields.append(pa.field(col, preferred[lower]))
            continue

        # Fallbacks for columns not in explicit mapping
        # Lists
        sample = series.dropna().iloc[0] if series.dropna().shape[0] > 0 else None
        if isinstance(sample, list):
            fields.append(pa.field(col, pa.list_(pa.string())))
            continue

        # Dates by name or dtype
        if 'date' in lower or pd.api.types.is_datetime64_any_dtype(series):
            fields.append(pa.field(col, pa.timestamp('ns')))
            continue

        # IDs
        if lower == 'id' or lower.endswith('_id'):
            fields.append(pa.field(col, pa.int64()))
            continue

        # Numerics
        if pd.api.types.is_integer_dtype(series):
            fields.append(pa.field(col, pa.int64()))
            continue
        if pd.api.types.is_float_dtype(series):
            fields.append(pa.field(col, pa.float64()))
            continue

        # Booleans
        if pd.api.types.is_bool_dtype(series):
            fields.append(pa.field(col, pa.bool_()))
            continue

        # Default to string
        fields.append(pa.field(col, pa.string()))

    return pa.schema(fields)