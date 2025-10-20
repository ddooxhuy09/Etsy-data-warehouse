"""
MASTER DATA MANAGEMENT CONFIGURATION
Centralized configuration for data quality, business rules, and mappings
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Any
from enum import Enum

class DataQualityLevel(Enum):
    """Data quality levels for MDM scoring"""
    POOR = 0.0
    FAIR = 0.3
    GOOD = 0.6
    EXCELLENT = 0.9

class SCDType(Enum):
    """Slowly Changing Dimension types"""
    TYPE_0 = "No change allowed"
    TYPE_1 = "Overwrite"
    TYPE_2 = "Add new record with versioning"
    TYPE_3 = "Add new attribute"
    TYPE_4 = "History table"
    TYPE_6 = "Hybrid (1+2+3)"

@dataclass
class EntityConfig:
    """Configuration for each master data entity"""
    entity_name: str
    primary_key: str
    business_key: str
    scd_type: SCDType
    data_quality_rules: Dict[str, Any]
    standardization_rules: Dict[str, Any]
    validation_rules: List[str]

# ===============================================================
# MASTER DATA ENTITY CONFIGURATIONS
# ===============================================================

ENTITY_CONFIGS = {
    'product': EntityConfig(
        entity_name='Product Master',
        primary_key='product_key',
        business_key='listing_id',
        scd_type=SCDType.TYPE_2,
        data_quality_rules={
            'completeness_weights': {
                'title': 0.25,
                'description_clean': 0.15,
                'price': 0.20,
                'currency_code': 0.15,
                'category': 0.10,
                'materials_list': 0.05,
                'tags_list': 0.05,
                'primary_image_url': 0.05
            },
            'validity_rules': {
                'price': 'price >= 0',
                'quantity': 'quantity >= 0',
                'currency_code': 'currency_code IN (SELECT currency_code FROM dim_currency)',
                'title_length': 'LENGTH(title) > 0 AND LENGTH(title) <= 500'
            }
        },
        standardization_rules={
            'title': 'TRIM(UPPER(SUBSTRING(title, 1, 1)) || LOWER(SUBSTRING(title, 2)))',
            'currency_code': 'UPPER(currency_code)',
            'tags_normalization': 'lowercase_and_trim',
            'materials_normalization': 'lowercase_and_trim'
        },
        validation_rules=[
            'listing_id IS NOT NULL',
            'title IS NOT NULL AND LENGTH(title) > 0',
            'price >= 0',
            'effective_date <= expiry_date'
        ]
    ),
    
    'customer': EntityConfig(
        entity_name='Customer Master',
        primary_key='customer_key',
        business_key='buyer_user_id',
        scd_type=SCDType.TYPE_2,
        data_quality_rules={
            'completeness_weights': {
                'full_name': 0.30,
                'buyer_username': 0.20,
                'default_country': 0.20,
                'total_orders': 0.15,
                'first_order_date': 0.15
            },
            'validity_rules': {
                'clv': 'customer_lifetime_value >= 0',
                'total_orders': 'total_orders >= 0',
                'avg_order_value': 'avg_order_value >= 0',
                'order_dates': 'first_order_date <= last_order_date OR last_order_date IS NULL'
            }
        },
        standardization_rules={
            'full_name': 'proper_case_names',
            'first_name': 'proper_case_names',
            'last_name': 'proper_case_names',
            'buyer_username': 'LOWER(buyer_username)',
            'default_country': 'country_name_standardization'
        },
        validation_rules=[
            'buyer_user_id IS NOT NULL',
            'customer_lifetime_value >= 0',
            'total_orders >= 0',
            'data_quality_score BETWEEN 0 AND 1'
        ]
    ),
    
    'geography': EntityConfig(
        entity_name='Geography Master',
        primary_key='geography_key',
        business_key='country_name||state_name||city_name',
        scd_type=SCDType.TYPE_1,  # Geographic data changes infrequently
        data_quality_rules={
            'completeness_weights': {
                'country_name': 0.40,
                'state_name': 0.25,
                'city_name': 0.20,
                'currency_code': 0.15
            },
            'validity_rules': {
                'country_code': 'LENGTH(country_code) = 2 OR country_code IS NULL',
                'currency_match': 'currency_code IN (SELECT currency_code FROM dim_currency)'
            }
        },
        standardization_rules={
            'country_name': 'country_name_standardization',
            'state_name': 'state_name_standardization',
            'city_name': 'proper_case_names',
            'country_code': 'UPPER(country_code)'
        },
        validation_rules=[
            'country_name IS NOT NULL',
            'LENGTH(country_name) > 0'
        ]
    )
}

# ===============================================================
# BUSINESS RULES AND MAPPINGS
# ===============================================================

# Product Classification Rules
PRODUCT_CLASSIFICATION_RULES = {
    'jewelry': {
        'keywords': ['jewelry', 'necklace', 'ring', 'earring', 'bracelet', 'pendant'],
        'category': 'Jewelry',
        'subcategory': 'Accessories',
        'product_type': 'Fashion'
    },
    'art': {
        'keywords': ['art', 'painting', 'print', 'poster', 'canvas', 'illustration'],
        'category': 'Art',
        'subcategory': 'Wall Art', 
        'product_type': 'Home Decor'
    },
    'clothing': {
        'keywords': ['clothing', 'shirt', 'dress', 'top', 'bottom', 'jacket'],
        'category': 'Clothing',
        'subcategory': 'Apparel',
        'product_type': 'Fashion'
    },
    'home_decor': {
        'keywords': ['home', 'decor', 'decoration', 'pillow', 'candle', 'vase'],
        'category': 'Home & Living',
        'subcategory': 'Home Decor',
        'product_type': 'Home'
    },
    'craft_supplies': {
        'keywords': ['supplies', 'craft', 'material', 'tool', 'kit'],
        'category': 'Craft Supplies',
        'subcategory': 'Materials',
        'product_type': 'Supplies'
    }
}

# Customer Segmentation Rules
CUSTOMER_SEGMENTATION_RULES = {
    'VIP': {
        'conditions': 'customer_lifetime_value >= 1000 OR total_orders >= 20',
        'description': 'High value customers with significant purchase history'
    },
    'Premium': {
        'conditions': 'customer_lifetime_value >= 500 OR total_orders >= 10',
        'description': 'Valuable customers with good purchase history'
    },
    'Regular': {
        'conditions': 'customer_lifetime_value >= 100 OR total_orders >= 3',
        'description': 'Regular customers with moderate purchase history'
    },
    'New': {
        'conditions': 'customer_lifetime_value < 100 AND total_orders < 3',
        'description': 'New or low-activity customers'
    }
}

# Geographic Mappings
GEOGRAPHIC_MAPPINGS = {
    'continent_mapping': {
        'United States': 'North America',
        'Canada': 'North America',
        'Mexico': 'North America',
        'United Kingdom': 'Europe',
        'Germany': 'Europe',
        'France': 'Europe',
        'Spain': 'Europe',
        'Italy': 'Europe',
        'Australia': 'Oceania',
        'New Zealand': 'Oceania',
        'Japan': 'Asia',
        'China': 'Asia',
        'India': 'Asia',
        'Brazil': 'South America',
        'Argentina': 'South America'
    },
    
    'etsy_market_mapping': {
        'United States': 'US',
        'Canada': 'US',  # Often grouped with US market
        'United Kingdom': 'UK',
        'Germany': 'EU',
        'France': 'EU',
        'Spain': 'EU',
        'Italy': 'EU',
        'Netherlands': 'EU',
        'Australia': 'APAC',
        'Japan': 'APAC',
        'default': 'International'
    },
    
    'currency_mapping': {
        'United States': 'USD',
        'Canada': 'CAD',
        'United Kingdom': 'GBP',
        'Germany': 'EUR',
        'France': 'EUR',
        'Spain': 'EUR',
        'Italy': 'EUR',
        'Netherlands': 'EUR',
        'Australia': 'AUD',
        'Japan': 'JPY',
        'default': 'USD'
    }
}

# Etsy Business Calendar
ETSY_BUSINESS_CALENDAR = {
    'seasons': {
        1: 'Winter/Post-Holiday',
        2: 'Winter/Valentine',
        3: 'Spring',
        4: 'Spring/Easter',
        5: 'Spring/Mother Day',
        6: 'Summer',
        7: 'Summer',
        8: 'Back-to-School',
        9: 'Fall/Halloween',
        10: 'Fall/Halloween',
        11: 'Holiday Season',
        12: 'Holiday Season'
    },
    
    'peak_months': [11, 12, 1, 2],  # Holiday season
    'back_to_school': [8, 9],
    'spring_season': [4, 5],
    'summer_season': [6, 7],
    
    'key_dates': {
        'valentine_day': '02-14',
        'mother_day': '05-second-sunday',  # Second Sunday in May
        'father_day': '06-third-sunday',   # Third Sunday in June
        'halloween': '10-31',
        'black_friday': '11-fourth-friday', # Friday after Thanksgiving
        'cyber_monday': '11-fourth-monday'  # Monday after Thanksgiving
    }
}

# Data Quality Scoring Weights
DATA_QUALITY_WEIGHTS = {
    'completeness': 0.40,
    'validity': 0.25,
    'consistency': 0.20,
    'timeliness': 0.10,
    'uniqueness': 0.05
}

# Standardization Functions Registry
STANDARDIZATION_FUNCTIONS = {
    'proper_case_names': lambda x: ' '.join(word.capitalize() for word in str(x).split()) if x else None,
    'lowercase_and_trim': lambda x: str(x).lower().strip() if x else None,
    'country_name_standardization': {
        'USA': 'United States',
        'US': 'United States', 
        'UK': 'United Kingdom',
        'Deutschland': 'Germany',
        # Add more mappings as needed
    },
    'state_name_standardization': {
        'CA': 'California',
        'NY': 'New York',
        'TX': 'Texas',
        'FL': 'Florida',
        # Add more state mappings
    }
}

# ===============================================================
# DATA LINEAGE CONFIGURATION
# ===============================================================

DATA_LINEAGE_CONFIG = {
    'source_systems': {
        'etsy_api': {
            'description': 'Etsy API data pulls',
            'frequency': 'Daily',
            'data_types': ['listing', 'orders', 'payments']
        },
        'etsy_exports': {
            'description': 'Manual CSV exports from Etsy',
            'frequency': 'Monthly',
            'data_types': ['statements', 'deposits', 'sold_orders']
        }
    },
    
    'transformation_layers': {
        'bronze': 'Raw data ingestion with minimal transformation',
        'silver': 'Cleaned and standardized data',
        'gold': 'Business-ready dimensional model'
    },
    
    'data_flow': {
        'listing': 'etsy_exports -> bronze -> silver -> dim_product',
        'orders': 'etsy_exports -> bronze -> silver -> dim_customer + dim_order + fact_sales',
        'statements': 'etsy_exports -> bronze -> silver -> fact_financial_transactions',
        'deposits': 'etsy_exports -> bronze -> silver -> fact_deposits'
    }
}

# ===============================================================
# HELPER FUNCTIONS
# ===============================================================

def get_entity_config(entity_name: str) -> Optional[EntityConfig]:
    """Get configuration for a specific entity"""
    return ENTITY_CONFIGS.get(entity_name.lower())

def calculate_data_quality_score(entity_name: str, data_dict: Dict[str, Any]) -> float:
    """Calculate data quality score for an entity"""
    config = get_entity_config(entity_name)
    if not config:
        return 0.0
    
    weights = config.data_quality_rules.get('completeness_weights', {})
    total_weight = 0.0
    weighted_score = 0.0
    
    for field, weight in weights.items():
        total_weight += weight
        if field in data_dict and data_dict[field] is not None and str(data_dict[field]).strip():
            weighted_score += weight
    
    return weighted_score / total_weight if total_weight > 0 else 0.0

def classify_product(tags: List[str], title: str = "", description: str = "") -> Dict[str, str]:
    """Classify product based on tags, title, and description"""
    combined_text = ' '.join(tags + [title, description]).lower()
    
    for product_type, rules in PRODUCT_CLASSIFICATION_RULES.items():
        if any(keyword in combined_text for keyword in rules['keywords']):
            return {
                'category': rules['category'],
                'subcategory': rules['subcategory'],
                'product_type': rules['product_type']
            }
    
    return {
        'category': 'Other',
        'subcategory': 'Miscellaneous', 
        'product_type': 'General'
    }

def get_customer_segment(clv: float, total_orders: int) -> str:
    """Determine customer segment based on business rules"""
    if clv >= 1000 or total_orders >= 20:
        return 'VIP'
    elif clv >= 500 or total_orders >= 10:
        return 'Premium'
    elif clv >= 100 or total_orders >= 3:
        return 'Regular'
    else:
        return 'New'

def standardize_geography(country: str, state: str = None, city: str = None) -> Dict[str, str]:
    """Standardize geographic data"""
    # Standardize country name
    country_std = STANDARDIZATION_FUNCTIONS['country_name_standardization'].get(country, country)
    
    # Get mappings
    continent = GEOGRAPHIC_MAPPINGS['continent_mapping'].get(country_std, 'Unknown')
    etsy_market = GEOGRAPHIC_MAPPINGS['etsy_market_mapping'].get(country_std, 'International')
    currency = GEOGRAPHIC_MAPPINGS['currency_mapping'].get(country_std, 'USD')
    
    return {
        'country_name_std': country_std,
        'continent': continent,
        'etsy_market': etsy_market,
        'currency_code': currency,
        'shipping_zone': 'Domestic' if country_std == 'United States' else 'International'
    }

def get_etsy_season(month: int) -> str:
    """Get Etsy business season for a given month"""
    return ETSY_BUSINESS_CALENDAR['seasons'].get(month, 'Unknown')

def validate_entity_data(entity_name: str, data_dict: Dict[str, Any]) -> List[str]:
    """Validate entity data against business rules"""
    config = get_entity_config(entity_name)
    if not config:
        return ["Unknown entity type"]
    
    violations = []
    
    # Check validation rules
    for rule in config.validation_rules:
        # This would need to be implemented with actual rule evaluation
        # For now, just basic checks
        if 'IS NOT NULL' in rule:
            field = rule.split()[0]
            if field not in data_dict or data_dict[field] is None:
                violations.append(f"Field {field} cannot be null")
    
    return violations

# ===============================================================
# USAGE EXAMPLES
# ===============================================================

if __name__ == "__main__":
    # Example usage
    
    # Calculate data quality score for a product
    product_data = {
        'title': 'Beautiful Handmade Necklace',
        'description_clean': 'A gorgeous handcrafted necklace...',
        'price': 29.99,
        'currency_code': 'USD',
        'category': 'Jewelry',
        'materials_list': ['silver', 'gemstone'],
        'tags_list': ['handmade', 'jewelry', 'necklace'],
        'primary_image_url': 'https://example.com/image.jpg'
    }
    
    quality_score = calculate_data_quality_score('product', product_data)
    print(f"Product data quality score: {quality_score:.2f}")
    
    # Classify a product
    classification = classify_product(['handmade', 'jewelry', 'necklace'], 'Beautiful Necklace')
    print(f"Product classification: {classification}")
    
    # Determine customer segment
    segment = get_customer_segment(clv=750.00, total_orders=8)
    print(f"Customer segment: {segment}")
    
    # Standardize geography
    geo_std = standardize_geography('USA', 'CA', 'San Francisco')
    print(f"Standardized geography: {geo_std}")
