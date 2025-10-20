import pandas as pd
import logging
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import random
import json
from typing import Dict, List, Tuple

# Add src to path to import modules
sys.path.append(str(Path(__file__).parent.parent / 'src'))

from storage.postgres_client import PostgreSQLClient
from sqlalchemy import text

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_reference_data() -> Dict[str, pd.DataFrame]:
    """Load all reference data from database (preferred) or CSV files"""
    try:
        logger.info("Loading reference data from database...")
        
        # Try to load from database first
        try:
            client = PostgreSQLClient()
            if client.connect():
                reference_data = {}
                
                # Load from database
                reference_data['dim_customer'] = pd.read_sql('SELECT * FROM dim_customer', client.engine)
                reference_data['dim_product'] = pd.read_sql('SELECT * FROM dim_product', client.engine)
                reference_data['dim_geography'] = pd.read_sql('SELECT * FROM dim_geography', client.engine)
                reference_data['dim_time'] = pd.read_sql('SELECT * FROM dim_time', client.engine)
                reference_data['dim_payment'] = pd.read_sql('SELECT * FROM dim_payment', client.engine)
                
                client.disconnect()
                
                logger.info(f"✅ Loaded reference data from database:")
                logger.info(f"   - dim_customer: {len(reference_data['dim_customer'])} rows")
                logger.info(f"   - dim_product: {len(reference_data['dim_product'])} rows")
                logger.info(f"   - dim_geography: {len(reference_data['dim_geography'])} rows")
                logger.info(f"   - dim_time: {len(reference_data['dim_time'])} rows")
                logger.info(f"   - dim_payment: {len(reference_data['dim_payment'])} rows")
                
                return reference_data
            else:
                raise Exception("Failed to connect to database")
                
        except Exception as db_error:
            logger.error(f"❌ Failed to load from database: {db_error}")
            logger.error("❌ Cannot proceed without database connection. CSV files are outdated.")
            raise Exception(f"Database connection failed: {db_error}")
        
    except Exception as e:
        logger.error(f"❌ Failed to load reference data: {e}")
        raise

def generate_related_tables_data(num_orders: int = 2300) -> Dict[str, pd.DataFrame]:
    """Generate related data for dim_order, fact_payments, and fact_sales"""
    try:
        logger.info(f"Generating {num_orders} orders with related data...")
        
        # Load reference data
        ref_data = load_reference_data()
        
        # Get available data ranges
        available_customers = ref_data['dim_customer']['customer_key'].tolist()
        available_products = ref_data['dim_product'][['product_key', 'price']].to_dict('records')
        available_geography = ref_data['dim_geography'].to_dict('records')
        available_times = ref_data['dim_time'].to_dict('records')
        available_payments = ref_data['dim_payment'].to_dict('records')
        
        logger.info(f"📊 Available customers: {len(available_customers)} (keys {min(available_customers)} to {max(available_customers)})")
        logger.info(f"📊 Total orders to generate: {num_orders}")
        
        # Initialize data containers
        orders = []
        payments = []
        sales = []
        
        # Set starting keys
        start_order_key = 252
        start_payment_key = 252
        start_sales_key = 206
        
        logger.info(f"🎯 Generating {num_orders} orders with uneven monthly distribution")
        logger.info(f"📊 Starting keys: order={start_order_key}, payment={start_payment_key}, sales={start_sales_key}")
        
        # Generate unique order IDs
        used_order_ids = set()
        
        # Filter available times: 01-01-2024 to 30-09-2025, excluding 01-01-2025 to 31-01-2025
        filtered_times = []
        for time_info in available_times:
            time_key = time_info['time_key']
            full_date = pd.to_datetime(str(time_key), format='%Y%m%d')
            
            # Include dates from 2024-01-01 to 2024-12-31
            if full_date >= pd.to_datetime('2024-01-01') and full_date <= pd.to_datetime('2024-12-31'):
                filtered_times.append(time_info)
            # Include dates from 2025-02-01 to 2025-09-30
            elif full_date >= pd.to_datetime('2025-02-01') and full_date <= pd.to_datetime('2025-09-30'):
                filtered_times.append(time_info)
        
        logger.info(f"📅 Filtered time range: {len(filtered_times)} available dates")
        logger.info(f"   - From: 2024-01-01 to 2024-12-31")
        logger.info(f"   - From: 2025-02-01 to 2025-09-30")
        logger.info(f"   - Excluded: 2025-01-01 to 2025-01-31")
        
        # Generate time distribution for orders (ensure each month has orders)
        monthly_distribution = {}
        for time_info in filtered_times:
            full_date = pd.to_datetime(str(time_info['time_key']), format='%Y%m%d')
            month_key = f"{full_date.year}-{full_date.month:02d}"
            if month_key not in monthly_distribution:
                monthly_distribution[month_key] = []
            monthly_distribution[month_key].append(time_info)
        
        # Calculate orders per month with uneven distribution
        total_months = len(monthly_distribution)
        target_avg_orders = 195
        total_target_orders = target_avg_orders * total_months
        
        # Generate uneven distribution (some months more, some less)
        # Create weights for each month (higher weight = more orders)
        month_weights = {}
        for month_key in monthly_distribution.keys():
            # Generate random weight between 0.6 and 1.4 (40% variation)
            weight = random.uniform(0.6, 1.4)
            month_weights[month_key] = weight
        
        # Normalize weights to ensure total equals target
        total_weight = sum(month_weights.values())
        normalized_weights = {k: v/total_weight for k, v in month_weights.items()}
        
        # Calculate orders per month
        monthly_order_counts = {}
        total_allocated = 0
        
        for month_key, weight in normalized_weights.items():
            month_orders = int(target_avg_orders * weight)
            monthly_order_counts[month_key] = month_orders
            total_allocated += month_orders
        
        # Distribute remaining orders to random months
        remaining_orders = total_target_orders - total_allocated
        if remaining_orders > 0:
            # Add remaining orders to random months
            months_list = list(monthly_order_counts.keys())
            for _ in range(int(remaining_orders)):
                random_month = random.choice(months_list)
                monthly_order_counts[random_month] += 1
        
        logger.info(f"📊 Target: {target_avg_orders} orders/month average")
        logger.info(f"📊 Total target: {total_target_orders} orders across {total_months} months")
        logger.info(f"📅 Total months with orders: {len(monthly_distribution)}")
        logger.info(f"📊 Actual distribution:")
        
        # Create customer order distribution with monthly new customers
        total_customers = len(available_customers)
        
        # Calculate new customers per month - ensure exactly 500 total new customers
        total_new_customers_target = 500
        total_months = len(monthly_order_counts)
        
        # Distribute 500 new customers evenly across all months
        # 500 / 21 months = 23-24 new customers per month
        new_customers_per_month = {}
        month_keys = list(monthly_order_counts.keys())
        
        # Base new customers per month
        base_new_per_month = total_new_customers_target // total_months  # 23
        extra_new_customers = total_new_customers_target % total_months  # 17
        
        # First, give base amount to all months
        for month_key in month_keys:
            new_customers_per_month[month_key] = base_new_per_month
        
        # Then, randomly distribute the extra new customers
        if extra_new_customers > 0:
            extra_months = random.sample(month_keys, extra_new_customers)
            for month_key in extra_months:
                new_customers_per_month[month_key] += 1
        
        # Verify total
        total_allocated_new_customers = sum(new_customers_per_month.values())
        logger.info(f"📊 Target: {total_new_customers_target} total new customers across {total_months} months")
        logger.info(f"📊 Allocated: {total_allocated_new_customers} new customers (even distribution: {base_new_per_month}-{base_new_per_month + 1} per month)")
        
        # Check if we have enough available customers
        if total_allocated_new_customers > total_customers:
            logger.warning(f"⚠️ WARNING: Need {total_allocated_new_customers} new customers but only have {total_customers} available customers!")
            logger.warning(f"⚠️ This may cause fallback behavior where some 'new' customers are actually returning customers")
        else:
            logger.info(f"✅ SUFFICIENT: Have {total_customers} available customers for {total_allocated_new_customers} new customers")
        
        # Track which customers are used in which months
        customers_used_by_month = {}
        customer_total_orders = {}
        
        # NEW: Track customers who are designated as "new customers" (one-time only)
        new_customers_pool = set()  # Customers who have been designated as new customers
        used_new_customers = set()  # New customers who have already made their one purchase
        
        # Initialize tracking
        for month_key in monthly_order_counts.keys():
            customers_used_by_month[month_key] = set()
        
        logger.info(f"📊 New customers per month (uneven distribution):")
        for month_key, new_count in new_customers_per_month.items():
            logger.info(f"   - {month_key}: {new_count} new customers")
        
        # Generate orders with time distribution
        order_counter = 0
        
        # Track customers who haven't been used yet
        unused_customers = set(available_customers)
        
        # Ensure we use ALL customers by creating a customer assignment plan
        logger.info(f"🎯 Creating customer assignment plan to ensure all {len(available_customers)} customers are used...")
        
        # Calculate how many orders each customer should get
        # We have 4095 orders and 744 customers
        # Some customers get 1 order (new customers), others get multiple
        total_orders_for_assignment = num_orders
        total_customers_for_assignment = len(available_customers)
        
        # New customers get exactly 1 order each (500 customers)
        orders_for_new_customers = 500
        orders_for_returning_customers = total_orders_for_assignment - orders_for_new_customers
        returning_customers_count = total_customers_for_assignment - 500
        
        # Calculate average orders per returning customer
        avg_orders_per_returning = orders_for_returning_customers / returning_customers_count if returning_customers_count > 0 else 0
        
        logger.info(f"📊 Customer assignment plan:")
        logger.info(f"   - New customers: 500 (1 order each)")
        logger.info(f"   - Returning customers: {returning_customers_count} (avg {avg_orders_per_returning:.1f} orders each)")
        logger.info(f"   - Total orders: {total_orders_for_assignment}")
        
        # Create a list of customers to use for orders
        customer_assignment_list = []
        
        # Assign new customers to specific months (they will only appear in those months)
        new_customer_list = random.sample(list(available_customers), 500)
        new_customer_month_assignment = {}  # Track which month each new customer belongs to
        
        # Distribute new customers to months according to new_customers_per_month
        new_customer_index = 0
        for month_key, month_new_count in new_customers_per_month.items():
            for _ in range(month_new_count):
                if new_customer_index < len(new_customer_list):
                    customer = new_customer_list[new_customer_index]
                    new_customer_month_assignment[customer] = month_key
                    new_customer_index += 1
        
        # Show actual new customer assignment
        logger.info(f"📊 New customer month assignment verification:")
        for month_key in monthly_order_counts.keys():
            assigned_new = len([c for c, m in new_customer_month_assignment.items() if m == month_key])
            logger.info(f"   - {month_key}: {assigned_new} new customers assigned")
        
        # Add returning customers with multiple orders
        remaining_customers = [c for c in available_customers if c not in new_customer_list]
        remaining_orders = total_orders_for_assignment - 500
        
        # Distribute remaining orders among returning customers
        for customer in remaining_customers:
            # Calculate orders for this customer (minimum 1, average around avg_orders_per_returning)
            min_orders = 1
            max_orders = max(min_orders, int(avg_orders_per_returning * 2))  # Allow up to 2x average
            
            # Use weighted random to favor customers getting more orders
            orders_for_this_customer = random.choices(
                range(min_orders, max_orders + 1),
                weights=[1, 2, 3, 2, 1] + [1] * max(0, max_orders - 5),  # Favor middle values
                k=1
            )[0]
            
            # Add this customer to assignment list multiple times
            for _ in range(orders_for_this_customer):
                customer_assignment_list.append(customer)
        
        # Shuffle the assignment list to randomize order
        random.shuffle(customer_assignment_list)
        
        logger.info(f"✅ Customer assignment plan created:")
        logger.info(f"   - Total customer assignments: {len(customer_assignment_list)}")
        logger.info(f"   - Unique customers in plan: {len(set(customer_assignment_list))}")
        logger.info(f"   - New customers selected: {len(new_customer_list)}")
        logger.info(f"   - Returning customers: {len(remaining_customers)}")
        
        # Show distribution of orders per customer
        customer_order_counts = {}
        for customer in customer_assignment_list:
            customer_order_counts[customer] = customer_order_counts.get(customer, 0) + 1
        
        order_distribution = {}
        for count in customer_order_counts.values():
            order_distribution[count] = order_distribution.get(count, 0) + 1
        
        logger.info(f"📊 Order distribution per customer:")
        for orders_count, customers_count in sorted(order_distribution.items()):
            logger.info(f"   - {customers_count} customers with {orders_count} order(s)")
        
        # Verify all customers are included
        assigned_customers = set(customer_assignment_list)
        if len(assigned_customers) == len(available_customers):
            logger.info(f"✅ PERFECT: All {len(available_customers)} customers are assigned orders")
        else:
            missing_customers = set(available_customers) - assigned_customers
            logger.warning(f"⚠️ WARNING: {len(missing_customers)} customers not assigned: {list(missing_customers)[:10]}")
            
            # Add missing customers to assignment list
            for customer in missing_customers:
                customer_assignment_list.append(customer)
            logger.info(f"✅ FIXED: Added missing customers. Total assignments: {len(customer_assignment_list)}")
        
        # Create a simple customer assignment list for ALL orders
        logger.info(f"🎯 Creating customer assignment for {num_orders} orders...")
        
        # Create a simple list: 500 new customers + 3595 returning customer assignments
        customer_assignment_list_final = []
        
        # Add all 500 new customers exactly once (they will only appear once)
        new_customers_shuffled = new_customer_list.copy()
        random.shuffle(new_customers_shuffled)
        customer_assignment_list_final.extend(new_customers_shuffled)
        
        # Add remaining 244 customers multiple times for returning orders (3595 orders)
        remaining_orders_needed = num_orders - 500
        
        # Add returning customers multiple times to reach 3595 orders
        for _ in range(remaining_orders_needed):
            customer_assignment_list_final.append(random.choice(remaining_customers))
        
        # Shuffle the entire list to randomize order
        random.shuffle(customer_assignment_list_final)
        
        logger.info(f"✅ Customer assignment created: {len(customer_assignment_list_final)} customer assignments")
        logger.info(f"   - 500 new customers (1 order each)")
        logger.info(f"   - {remaining_orders_needed} returning customer assignments")
        
        # Create iterator for the final assignment list
        customer_assignment_iter = iter(customer_assignment_list_final)
        
        for month_key, month_times in monthly_distribution.items():
            month_orders = monthly_order_counts[month_key]
            month_new_customers_needed = new_customers_per_month[month_key]
            logger.info(f"   - {month_key}: {month_orders} orders ({len(month_times)} available dates)")
            logger.info(f"📅 Generating {month_orders} orders for {month_key} ({month_new_customers_needed} new customers)")
            
            # Track new customers used this month
            new_customers_used_this_month = 0
            
            for order_in_month in range(month_orders):
                # Generate unique order_id
                while True:
                    order_id = random.randint(3553506432, 9999999999)
                    if order_id not in used_order_ids:
                        used_order_ids.add(order_id)
                        break
                
                order_key = start_order_key + order_counter
                payment_key = start_payment_key + order_counter
                order_counter += 1
                
                # Get customer from final assignment
                try:
                    customer_key = next(customer_assignment_iter)
                except StopIteration:
                    # Fallback if list is exhausted
                    customer_key = random.choice(available_customers)
                
                # Check if this customer should be treated as "new" for this month
                is_new_customer_this_month = (
                    customer_key in new_customer_month_assignment and 
                    new_customer_month_assignment[customer_key] == month_key and
                    new_customers_used_this_month < month_new_customers_needed
                )
                
                if is_new_customer_this_month:
                    new_customers_used_this_month += 1
                    # Mark this customer as a new customer for tracking
                    if customer_key not in used_new_customers:
                        used_new_customers.add(customer_key)
                        new_customers_pool.add(customer_key)
                
                # Determine if this customer is a new customer (first time we see them)
                is_new_customer = customer_key not in customer_total_orders
                
                # Track customer usage
                if customer_key not in customer_total_orders:
                    customer_total_orders[customer_key] = 0
                
                customer_total_orders[customer_key] += 1
                unused_customers.discard(customer_key)  # Remove from unused
                
                # Track this customer for this month
                customers_used_by_month[month_key].add(customer_key)
                
                # Log progress for first few orders and last few orders
                if order_counter <= 5 or order_counter >= num_orders - 4 or order_counter % 500 == 0:
                    total_orders = customer_total_orders.get(customer_key, 0)
                    customer_type = "NEW_THIS_MONTH" if is_new_customer_this_month else "RETURNING"
                    logger.info(f"   Order {order_counter}: Customer {customer_key} ({customer_type}, total orders: {total_orders}, unused: {len(unused_customers)})")
                
                # Get customer info
                customer_info = ref_data['dim_customer'][ref_data['dim_customer']['customer_key'] == customer_key].iloc[0]
                
                # Select random geography
                geography_info = random.choice(available_geography)
                geography_key = geography_info['geography_key']
                
                # Select random time for order date from current month
                order_time_info = random.choice(month_times)
                sale_date_key = order_time_info['time_key']
            
                # Select random payment method
                payment_info = random.choice(available_payments)
                payment_method_key = payment_info['payment_key']
            
                # Generate order characteristics
                order_type = random.choice(["online", "in_person"])
                payment_method = payment_info['payment_method']
                payment_type = payment_info['payment_type']
                
                # Generate number of items (1-8, mostly 1-3)
                # For new customers in their designated month, ensure they only buy 1 item
                if is_new_customer_this_month:
                    # This is a new customer in their designated month - they should only buy 1 item
                    number_of_items = 1
                else:
                    # Returning customers or new customers in wrong month can buy multiple items
                    number_of_items = random.choices([1, 2, 3, 4, 5, 6, 7, 8], weights=[50, 25, 15, 5, 3, 1, 0.5, 0.5])[0]
                
                # Select products for this order
                selected_products = random.sample(available_products, min(number_of_items, len(available_products)))
                
                # Calculate order totals
                total_order_value = sum(product['price'] for product in selected_products)
                
                # Generate discount logic
                has_discount = random.random() > 0.3  # 70% chance
                discount_amount = 0.0
                coupon_code = None
                coupon_details = None
                
                if has_discount:
                    discount_type = random.choice(["Percentage", "Fixed"])
                    if discount_type == "Percentage":
                        discount_percent = random.choice([10, 15, 20, 25, 30, 40, 50, 60])
                        discount_amount = round(total_order_value * (discount_percent / 100), 2)
                        coupon_code = random.choice(["NEWYEAR", "NEWYEAR1", "YOURFAVE", "SAVE10", "WELCOME"])
                        coupon_details = f"{discount_percent}% off"
                    else:
                        discount_amount = round(random.uniform(5.0, 25.0), 2)
                        coupon_code = random.choice(["NEWYEAR", "NEWYEAR1", "YOURFAVE", "SAVE10", "WELCOME"])
                        coupon_details = "% off"
                else:
                    discount_type = "Fixed"
                
                # Shipping costs
                shipping = round(random.uniform(0.0, 12.99), 2)
                shipping_discount = 0.0
                if has_discount and random.random() > 0.8:  # 20% chance of free shipping
                    shipping_discount = shipping
                    shipping = 0.0
                
                # Sales tax
                taxable_amount = total_order_value - discount_amount
                sales_tax_rate = random.uniform(0.05, 0.10)
                sales_tax = round(taxable_amount * sales_tax_rate, 2)
                
                # Calculate totals
                order_total = round(total_order_value - discount_amount + shipping + sales_tax - shipping_discount, 2)
                
                # Card processing fees
                processing_rate = random.uniform(0.025, 0.035)
                card_processing_fees = round(order_total * processing_rate, 2)
                order_net = round(order_total - card_processing_fees, 2)
                
                # Adjusted amounts (same as original for new orders)
                adjusted_order_total = order_total
                adjusted_card_processing_fees = card_processing_fees
                adjusted_net_order_amount = order_net
                
                # Special attributes
                is_gift = random.random() > 0.85  # 15% chance
                has_personalization = random.random() > 0.90  # 10% chance
                in_person_location = None
                if order_type == "in_person":
                    in_person_location = f"Store #{random.randint(100, 999)}"
                
                # Current timestamp
                current_time = datetime.now()
                
                # Create order record
                order_record = {
                    'order_key': order_key,
                    'order_id': order_id,
                    'order_type': order_type,
                    'payment_method': payment_method,
                    'payment_type': payment_type,
                    'number_of_items': number_of_items,
                    'order_value': total_order_value,
                    'discount_amount': discount_amount,
                    'shipping_discount': shipping_discount,
                    'shipping': shipping,
                    'sales_tax': sales_tax,
                    'order_total': order_total,
                    'card_processing_fees': card_processing_fees,
                    'order_net': order_net,
                    'adjusted_order_total': adjusted_order_total,
                    'adjusted_card_processing_fees': adjusted_card_processing_fees,
                    'adjusted_net_order_amount': adjusted_net_order_amount,
                    'coupon_code': coupon_code,
                    'coupon_details': coupon_details,
                    'has_discount': has_discount,
                    'discount_type': discount_type,
                    'shipping_method': random.choice(["Standard", "Express", "Overnight", "Free Shipping", "Pickup"]),
                    'shipping_country': geography_info['country_name'],
                    'shipping_state': geography_info['state_name'],
                    'shipping_city': geography_info['city_name'],
                    'is_international': geography_info['country_name'] != 'United States',
                    'is_gift': is_gift,
                    'has_personalization': has_personalization,
                    'in_person_location': in_person_location,
                    'created_date': current_time,
                    'updated_date': current_time
                }
                orders.append(order_record)
                
                # Create payment record
                payment_record = {
                    'payment_transaction_key': payment_key,
                    'customer_key': customer_key,
                    'order_key': order_key,
                    'payment_date_key': sale_date_key,
                    'payment_method_key': payment_method_key,
                    'payment_id': random.randint(168000000000, 999999999999),
                    'buyer_username': customer_info['buyer_user_name'],
                    'buyer_name': customer_info['full_name'],
                    'order_id': order_id,
                    'gross_amount': order_total,
                    'fees': card_processing_fees,
                    'net_amount': order_net,
                    'posted_gross': order_total,
                    'posted_fees': card_processing_fees,
                    'posted_net': order_net,
                    'adjusted_gross': adjusted_order_total,
                    'adjusted_fees': adjusted_card_processing_fees,
                    'adjusted_net': adjusted_net_order_amount,
                    'currency': 'USD',
                    'listing_amount': order_total,
                    'listing_currency': 'USD',
                    'exchange_rate': 1.0,
                    'vat_amount': sales_tax,
                    'gift_card_applied': False,
                    'status': 'SETTLED',
                    'funds_available': order_time_info['full_date'],
                    'order_date': order_time_info['full_date'],
                    'buyer': customer_info['full_name'],
                    'order_type': order_type,
                    'payment_type': payment_type,
                    'refund_amount': 0.0,
                    'created_timestamp': current_time,
                    'updated_timestamp': current_time,
                    'data_source': 'direct_checkout',
                    'batch_id': f'batch_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
                }
                payments.append(payment_record)
                
                # Create sales records (one for each product in the order)
                current_sales_key = start_sales_key + len(sales)
                
                for j, product in enumerate(selected_products):
                    # Generate transaction ID
                    transaction_id = random.randint(4000000000, 9999999999)
                    
                    # Generate SKU
                    sku = f"SKU{random.randint(100000, 999999)}"
                    
                    # Generate dates (sale, ship, paid)
                    sale_date_key = sale_date_key
                    paid_date_key = sale_date_key
                    
                    # Generate ship date (1-7 days after sale, but within available dates)
                    available_ship_dates = [t for t in filtered_times if t['time_key'] > sale_date_key]
                    if available_ship_dates:
                        # Ship 1-7 days after sale if possible
                        max_ship_date = sale_date_key + 7
                        valid_ship_dates = [t for t in available_ship_dates if t['time_key'] <= max_ship_date]
                        if valid_ship_dates:
                            ship_time_info = random.choice(valid_ship_dates)
                        else:
                            # If no valid ship date within 7 days, use earliest available
                            ship_time_info = random.choice(available_ship_dates)
                    else:
                        # If no future dates available, use same as sale date
                        ship_time_info = order_time_info
                    
                    ship_date_key = ship_time_info['time_key']
                    
                    # Product variations
                    variations = f"Size:{random.choice(['S', 'M', 'L', 'XL'])},Color:{random.choice(['Red', 'Blue', 'Green', 'Black', 'White'])}"
                    size = random.choice(['S', 'M', 'L', 'XL', 'One Size'])
                    style = random.choice(['Style 1', 'Style 2', 'Style 3', 'Style 4', 'Style 5'])
                    color = random.choice(['Red', 'Blue', 'Green', 'Black', 'White', 'Purple'])
                    material = random.choice(['Wood', 'Metal', 'Plastic', 'Fabric', 'Glass'])
                    personalization = random.choice([None, "Custom text", "Name engraving", "Date addition"])
                    
                    # Calculate item totals
                    item_price = product['price']
                    quantity_sold = 1  # Each product has quantity 1
                    item_total = item_price * quantity_sold
                    
                    # Calculate proportional discounts and shipping
                    item_discount = round((discount_amount * item_price / total_order_value), 2) if total_order_value > 0 else 0
                    item_shipping = round((shipping * item_price / total_order_value), 2) if total_order_value > 0 else 0
                    item_shipping_discount = round((shipping_discount * item_price / total_order_value), 2) if total_order_value > 0 else 0
                    item_sales_tax = round((sales_tax * item_price / total_order_value), 2) if total_order_value > 0 else 0
                    
                    sales_record = {
                        'sales_key': current_sales_key + j,
                        'product_key': product['product_key'],
                        'customer_key': customer_key,
                        'order_key': order_key,
                        'sale_date_key': sale_date_key,
                        'ship_date_key': ship_date_key,
                        'paid_date_key': paid_date_key,
                        'geography_key': geography_key,
                        'payment_key': payment_method_key,
                        'transaction_id': transaction_id,
                        'order_id': order_id,
                        'sku': sku,
                        'quantity_sold': quantity_sold,
                        'item_price': item_price,
                        'item_total': item_total,
                        'discount_amount': item_discount,
                        'shipping_amount': item_shipping,
                        'shipping_discount': item_shipping_discount,
                        'order_sales_tax': item_sales_tax,
                        'conversion_date': order_time_info['full_date'],
                        'variations': variations,
                        'size': size,
                        'style': style,
                        'color': color,
                        'material': material,
                        'personalization': personalization,
                        'vat_paid_by_buyer': item_sales_tax,
                        'created_timestamp': current_time,
                        'updated_timestamp': current_time,
                        'data_source': 'sold_order_items',
                        'batch_id': f'batch_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
                    }
                    sales.append(sales_record)
                
                # Update start_sales_key for next order
                start_sales_key += len(selected_products)
        
        # Create DataFrames
        dim_order_df = pd.DataFrame(orders)
        fact_payments_df = pd.DataFrame(payments)
        fact_sales_df = pd.DataFrame(sales)
        
        # Verify customer distribution (using fact_payments since dim_order doesn't have customer_key)
        actual_customer_orders = fact_payments_df['customer_key'].value_counts()
        customers_with_1_order = sum(1 for count in actual_customer_orders if count == 1)
        customers_with_multiple = sum(1 for count in actual_customer_orders if count > 1)
        
        # Verify new customers (should all have exactly 1 order)
        actual_new_customers = len(used_new_customers)
        new_customers_with_1_order = sum(1 for customer in used_new_customers if actual_customer_orders.get(customer, 0) == 1)
        
        # Get target from the logic above (500)
        total_new_customers_target = 500
        
        # Verify new customers in fact_sales (should all have exactly 1 sales record)
        actual_customer_sales = fact_sales_df['customer_key'].value_counts()
        new_customers_with_1_sales = sum(1 for customer in used_new_customers if actual_customer_sales.get(customer, 0) == 1)
        
        # Calculate new vs returning customers by month
        monthly_customer_analysis = {}
        for month_key in monthly_distribution.keys():
            month_times = monthly_distribution[month_key]
            month_dates = [t['time_key'] for t in month_times]
            
            # Get orders for this month
            month_orders = fact_payments_df[fact_payments_df['payment_date_key'].isin(month_dates)]
            month_customers = set(month_orders['customer_key'])
            
            # Check which customers are new (designated as new customers in this month)
            new_customers = 0
            returning_customers = 0
            
            for customer in month_customers:
                # Check if this customer was designated as a new customer for this specific month
                if (customer in new_customer_month_assignment and 
                    new_customer_month_assignment[customer] == month_key):
                    new_customers += 1
                else:
                    returning_customers += 1
            
            monthly_customer_analysis[month_key] = {
                'total_customers': len(month_customers),
                'new_customers': new_customers,
                'returning_customers': returning_customers
            }
        
        logger.info(f"✅ Generated data:")
        logger.info(f"   - dim_order: {len(dim_order_df)} rows (keys {start_order_key} to {start_order_key + len(dim_order_df) - 1})")
        logger.info(f"   - fact_payments: {len(fact_payments_df)} rows (keys {start_payment_key} to {start_payment_key + len(fact_payments_df) - 1})")
        logger.info(f"   - fact_sales: {len(fact_sales_df)} rows (keys {206} to {206 + len(fact_sales_df) - 1})")
        logger.info(f"✅ Customer distribution verification:")
        logger.info(f"   - Total customers available: {len(available_customers)}")
        logger.info(f"   - Total customers with orders: {len(actual_customer_orders)}")
        logger.info(f"   - Customers with exactly 1 order: {customers_with_1_order}")
        logger.info(f"   - Customers with 2+ orders: {customers_with_multiple}")
        logger.info(f"   - Max orders per customer: {actual_customer_orders.max()}")
        logger.info(f"   - Unused customers remaining: {len(unused_customers)}")
        
        # Check customer coverage
        coverage_percentage = (len(actual_customer_orders) / len(available_customers)) * 100
        if len(actual_customer_orders) == len(available_customers):
            logger.info(f"✅ PERFECT: All {len(available_customers)} customers have at least 1 order (100% coverage)")
        elif coverage_percentage >= 95:
            logger.info(f"✅ EXCELLENT: {coverage_percentage:.1f}% customer coverage ({len(actual_customer_orders)}/{len(available_customers)})")
        elif coverage_percentage >= 80:
            logger.info(f"⚠️ GOOD: {coverage_percentage:.1f}% customer coverage ({len(actual_customer_orders)}/{len(available_customers)})")
        else:
            logger.warning(f"⚠️ LOW: Only {coverage_percentage:.1f}% customer coverage ({len(actual_customer_orders)}/{len(available_customers)})")
        logger.info(f"✅ New customers verification:")
        logger.info(f"   - Target new customers: {total_new_customers_target}")
        logger.info(f"   - Total new customers designated: {actual_new_customers}")
        logger.info(f"   - New customers with exactly 1 order: {new_customers_with_1_order}")
        logger.info(f"   - New customers compliance: {new_customers_with_1_order}/{actual_new_customers} (100% expected)")
        
        # Verify we have exactly 65 new customers
        if actual_new_customers == total_new_customers_target:
            logger.info(f"✅ SUCCESS: Exactly {actual_new_customers} new customers created (target: {total_new_customers_target})")
        else:
            logger.warning(f"⚠️ MISMATCH: Created {actual_new_customers} new customers, expected {total_new_customers_target}")
        logger.info(f"✅ New customers in fact_sales verification:")
        logger.info(f"   - New customers with exactly 1 sales record: {new_customers_with_1_sales}")
        logger.info(f"   - New customers sales compliance: {new_customers_with_1_sales}/{actual_new_customers} (100% expected)")
        
        # Check for non-compliant new customers
        if new_customers_with_1_sales < actual_new_customers:
            non_compliant_customers = []
            for customer in used_new_customers:
                sales_count = actual_customer_sales.get(customer, 0)
                if sales_count != 1:
                    non_compliant_customers.append((customer, sales_count))
            
            logger.warning(f"⚠️ Found {len(non_compliant_customers)} non-compliant new customers:")
            for customer, sales_count in non_compliant_customers[:5]:  # Show first 5
                logger.warning(f"   - Customer {customer}: {sales_count} sales records (expected 1)")
            if len(non_compliant_customers) > 5:
                logger.warning(f"   - ... and {len(non_compliant_customers) - 5} more")
        logger.info(f"✅ Monthly customer analysis:")
        for month_key, analysis in monthly_customer_analysis.items():
            logger.info(f"   - {month_key}: {analysis['total_customers']} total customers ({analysis['new_customers']} new, {analysis['returning_customers']} returning)")
        
        return {
            'dim_order': dim_order_df,
            'fact_payments': fact_payments_df,
            'fact_sales': fact_sales_df
        }
        
    except Exception as e:
        logger.error(f"❌ Failed to generate related tables data: {e}")
        raise

def validate_constraints(data: Dict[str, pd.DataFrame], ref_data: Dict[str, pd.DataFrame]) -> bool:
    """Validate business constraints between tables"""
    try:
        logger.info("Validating business constraints...")
        
        dim_order = data['dim_order']
        fact_payments = data['fact_payments']
        fact_sales = data['fact_sales']
        
        # Constraint 1: Number of rows in dim_order equals fact_payments
        if len(dim_order) != len(fact_payments):
            logger.error(f"❌ Constraint 1 failed: dim_order has {len(dim_order)} rows, fact_payments has {len(fact_payments)} rows")
            return False
        
        # Constraint 2: Every order_key in dim_order exists in fact_payments
        order_keys_in_dim = set(dim_order['order_key'])
        order_keys_in_payments = set(fact_payments['order_key'])
        if order_keys_in_dim != order_keys_in_payments:
            logger.error(f"❌ Constraint 2 failed: order_key mismatch between dim_order and fact_payments")
            return False
        
        # Constraint 3: Every order_key in dim_order exists in fact_sales
        order_keys_in_sales = set(fact_sales['order_key'])
        if not order_keys_in_dim.issubset(order_keys_in_sales):
            logger.error(f"❌ Constraint 3 failed: Some order_keys in dim_order don't exist in fact_sales")
            return False
        
        # Constraint 4: item_price * quantity_sold = item_total in fact_sales
        # Convert to numeric to avoid type errors
        item_price_num = pd.to_numeric(fact_sales['item_price'], errors='coerce')
        quantity_sold_num = pd.to_numeric(fact_sales['quantity_sold'], errors='coerce')
        item_total_num = pd.to_numeric(fact_sales['item_total'], errors='coerce')
        
        calculated_total = item_price_num * quantity_sold_num
        total_mismatch = abs(item_total_num - calculated_total).sum()
        if total_mismatch > 0.01:  # Allow small rounding differences
            logger.error(f"❌ Constraint 4 failed: item_price * quantity_sold != item_total (difference: {total_mismatch})")
            return False
        
        # Constraint 5: Sum of quantity_sold by order_id equals number_of_items in dim_order
        # Create temporary DataFrame with quantity_sold as numeric
        temp_fact_sales = fact_sales.copy()
        temp_fact_sales['quantity_sold_num'] = quantity_sold_num
        
        sales_by_order = temp_fact_sales.groupby('order_id')['quantity_sold_num'].sum().reset_index()
        sales_by_order = sales_by_order.rename(columns={'quantity_sold_num': 'calculated_items'})
        
        dim_order_with_calc = dim_order.merge(sales_by_order, on='order_id', how='left')
        number_of_items_num = pd.to_numeric(dim_order_with_calc['number_of_items'], errors='coerce')
        items_mismatch = abs(number_of_items_num - dim_order_with_calc['calculated_items']).sum()
        if items_mismatch > 0:
            logger.error(f"❌ Constraint 5 failed: Sum of quantity_sold != number_of_items (difference: {items_mismatch})")
            return False
        
        # Constraint 6: Every customer_key has at least one order (check via fact_payments)
        customers_with_orders = set(fact_payments['customer_key'])
        all_customers = set(ref_data['dim_customer']['customer_key'])  # From reference data
        customers_without_orders = all_customers - customers_with_orders
        if len(customers_without_orders) > 0:
            logger.warning(f"⚠️ Constraint 6: {len(customers_without_orders)} customers have no orders")
        
        logger.info("✅ All constraints validated successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Constraint validation failed: {e}")
        return False

def clean_dataframe_for_postgres(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info(f"Cleaning {table_name} DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Convert datetime columns
        datetime_columns = [col for col in df_clean.columns if 'date' in col.lower() or 'timestamp' in col.lower()]
        for col in datetime_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to datetime: {e}")
        
        # Handle boolean columns
        boolean_columns = [col for col in df_clean.columns if col.startswith('is_') or col.startswith('has_') or col.endswith('_applied')]
        for col in boolean_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(bool)
        
        # Handle numeric columns
        numeric_columns = [col for col in df_clean.columns if col.endswith('_key') or col.endswith('_id')]
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle decimal columns
        decimal_columns = [col for col in df_clean.columns if any(x in col.lower() for x in ['amount', 'price', 'total', 'fee', 'tax', 'discount', 'shipping', 'rate', 'value', 'net'])]
        for col in decimal_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to decimal: {e}")
        
        # Handle string columns
        string_columns = [col for col in df_clean.columns if col not in datetime_columns + boolean_columns + numeric_columns + decimal_columns]
        for col in string_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(str)
                df_clean[col] = df_clean[col].replace('nan', None)
        
        logger.info(f"✅ {table_name} DataFrame cleaned successfully")
        return df_clean
        
    except Exception as e:
        logger.error(f"❌ Failed to clean {table_name} DataFrame: {e}")
        raise

def insert_data_to_postgres(client: PostgreSQLClient, data: Dict[str, pd.DataFrame]) -> bool:
    """Insert all data into PostgreSQL tables"""
    try:
        logger.info("Inserting data into PostgreSQL tables...")
        
        success_count = 0
        
        # Insert dim_order
        if not data['dim_order'].empty:
            logger.info(f"Inserting {len(data['dim_order'])} rows into dim_order...")
            if client.load_dataframe_to_table(data['dim_order'], 'dim_order', if_exists='append'):
                success_count += 1
                logger.info("✅ dim_order inserted successfully")
            else:
                logger.error("❌ Failed to insert dim_order")
                return False
        
        # Insert fact_payments
        if not data['fact_payments'].empty:
            logger.info(f"Inserting {len(data['fact_payments'])} rows into fact_payments...")
            if client.load_dataframe_to_table(data['fact_payments'], 'fact_payments', if_exists='append'):
                success_count += 1
                logger.info("✅ fact_payments inserted successfully")
            else:
                logger.error("❌ Failed to insert fact_payments")
                return False
        
        # Insert fact_sales
        if not data['fact_sales'].empty:
            logger.info(f"Inserting {len(data['fact_sales'])} rows into fact_sales...")
            if client.load_dataframe_to_table(data['fact_sales'], 'fact_sales', if_exists='append'):
                success_count += 1
                logger.info("✅ fact_sales inserted successfully")
            else:
                logger.error("❌ Failed to insert fact_sales")
                return False
        
        logger.info(f"✅ Successfully inserted {success_count}/3 tables")
        return success_count == 3
        
    except Exception as e:
        logger.error(f"❌ Failed to insert data: {e}")
        return False

def main():
    """Main function"""
    try:
        logger.info("🚀 Starting related tables generation...")
        
        # Load reference data for validation
        ref_data = load_reference_data()
        
        # Generate related data
        # Calculate total orders: 21 months * 195 avg = 4095 orders
        target_avg_orders = 195
        total_months = 21  # 12 months 2024 + 8 months 2025 (excluding Jan 2025, including Sep 2025)
        num_orders = target_avg_orders * total_months  # 4095 orders
        data = generate_related_tables_data(num_orders)
        
        # Clean data for PostgreSQL
        data['dim_order'] = clean_dataframe_for_postgres(data['dim_order'], 'dim_order')
        data['fact_payments'] = clean_dataframe_for_postgres(data['fact_payments'], 'fact_payments')
        data['fact_sales'] = clean_dataframe_for_postgres(data['fact_sales'], 'fact_sales')
        
        # Validate constraints
        if not validate_constraints(data, ref_data):
            logger.error("❌ Constraint validation failed")
            return False
        
        # Initialize PostgreSQL client
        logger.info("Connecting to PostgreSQL...")
        client = PostgreSQLClient()
        
        if not client.connect():
            logger.error("❌ Failed to connect to PostgreSQL")
            return False
        
        # Insert data
        if not insert_data_to_postgres(client, data):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        for table in ['dim_order', 'fact_payments', 'fact_sales']:
            if table in summary:
                logger.info(f"✅ {table}: {summary[table]:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 Related tables generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)