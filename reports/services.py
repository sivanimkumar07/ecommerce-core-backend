from decimal import Decimal

from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDate
from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError

from categories.models import Category
from orders.models import Order, OrderItem
from products.models import Product
from users.models import User


DECIMAL_OUTPUT = DecimalField(max_digits=12, decimal_places=2)
ZERO_DECIMAL = Value(Decimal('0.00'), output_field=DECIMAL_OUTPUT)


def _format_decimal(value):
    return f"{(value or Decimal('0.00')):.2f}"


def parse_date_range(query_params):
    """Parse and validate optional start_date and end_date query parameters."""
    raw_start = query_params.get('start_date')
    raw_end = query_params.get('end_date')

    start_date = None
    end_date = None

    if raw_start:
        start_date = parse_date(raw_start)
        if start_date is None:
            raise ValidationError({
                'start_date': ['Invalid date format. Use YYYY-MM-DD.']
            })

    if raw_end:
        end_date = parse_date(raw_end)
        if end_date is None:
            raise ValidationError({
                'end_date': ['Invalid date format. Use YYYY-MM-DD.']
            })

    if start_date and end_date and start_date > end_date:
        raise ValidationError({
            'date_range': ['start_date cannot be greater than end_date.']
        })

    return start_date, end_date


def filter_orders_by_date(queryset, start_date, end_date):
    if start_date:
        queryset = queryset.filter(created_at__date__gte=start_date)
    if end_date:
        queryset = queryset.filter(created_at__date__lte=end_date)
    return queryset


def get_overview_report():
    """Aggregate overall platform counts and PAID non-cancelled revenue."""
    user_stats = User.objects.aggregate(
        total_users=Count('id'),
        total_customers=Count('id', filter=Q(role='CUSTOMER')),
        total_delivery_users=Count('id', filter=Q(role='DELIVERY')),
    )

    order_stats = Order.objects.aggregate(
        total_orders=Count('id'),
        total_revenue=Coalesce(
            Sum(
                'total_amount',
                filter=Q(payment_status='PAID') & ~Q(status='CANCELLED'),
            ),
            ZERO_DECIMAL,
            output_field=DECIMAL_OUTPUT,
        ),
    )

    return {
        'total_users': user_stats['total_users'],
        'total_customers': user_stats['total_customers'],
        'total_delivery_users': user_stats['total_delivery_users'],
        'total_products': Product.objects.count(),
        'total_categories': Category.objects.count(),
        'total_orders': order_stats['total_orders'],
        'total_revenue': _format_decimal(order_stats['total_revenue']),
    }


def get_sales_report(start_date=None, end_date=None):
    """Aggregate sales totals and daily sales breakdown."""
    orders_qs = filter_orders_by_date(Order.objects.all(), start_date, end_date)

    paid_non_cancelled = Q(payment_status='PAID') & ~Q(status='CANCELLED')

    summary = orders_qs.aggregate(
        total_sales=Coalesce(
            Sum('total_amount', filter=paid_non_cancelled),
            ZERO_DECIMAL,
            output_field=DECIMAL_OUTPUT,
        ),
        total_paid_orders=Count('id', filter=paid_non_cancelled),
        total_pending_orders=Count('id', filter=Q(status='PENDING')),
        total_failed_payments=Count('id', filter=Q(payment_status='FAILED')),
    )

    daily_sales_qs = (
        orders_qs.filter(paid_non_cancelled)
        .annotate(date=TruncDate('created_at'))
        .values('date')
        .annotate(
            total_sales=Coalesce(
                Sum('total_amount'),
                ZERO_DECIMAL,
                output_field=DECIMAL_OUTPUT,
            ),
            orders_count=Count('id'),
        )
        .order_by('date')
    )

    sales_by_date = [
        {
            'date': row['date'].isoformat() if row['date'] else None,
            'total_sales': _format_decimal(row['total_sales']),
            'orders_count': row['orders_count'],
        }
        for row in daily_sales_qs
    ]

    return {
        'filters': {
            'start_date': start_date.isoformat() if start_date else None,
            'end_date': end_date.isoformat() if end_date else None,
        },
        'total_sales': _format_decimal(summary['total_sales']),
        'total_paid_orders': summary['total_paid_orders'],
        'total_pending_orders': summary['total_pending_orders'],
        'total_failed_payments': summary['total_failed_payments'],
        'sales_by_date': sales_by_date,
    }


def get_orders_report(start_date=None, end_date=None):
    """Aggregate order counts and totals grouped by order and payment status."""
    orders_qs = filter_orders_by_date(Order.objects.all(), start_date, end_date)

    total_orders = orders_qs.count()

    by_status_qs = (
        orders_qs.values('status')
        .annotate(
            count=Count('id'),
            total_amount=Coalesce(
                Sum('total_amount'),
                ZERO_DECIMAL,
                output_field=DECIMAL_OUTPUT,
            ),
        )
    )

    by_payment_qs = (
        orders_qs.values('payment_status')
        .annotate(
            count=Count('id'),
            total_amount=Coalesce(
                Sum('total_amount'),
                ZERO_DECIMAL,
                output_field=DECIMAL_OUTPUT,
            ),
        )
    )

    status_map = {
        row['status']: {
            'count': row['count'],
            'total_amount': _format_decimal(row['total_amount']),
        }
        for row in by_status_qs
    }
    payment_map = {
        row['payment_status']: {
            'count': row['count'],
            'total_amount': _format_decimal(row['total_amount']),
        }
        for row in by_payment_qs
    }

    return {
        'filters': {
            'start_date': start_date.isoformat() if start_date else None,
            'end_date': end_date.isoformat() if end_date else None,
        },
        'total_orders': total_orders,
        'orders_by_status': [
            {
                'status': status_key,
                'count': status_map.get(status_key, {}).get('count', 0),
                'total_amount': status_map.get(status_key, {}).get('total_amount', '0.00'),
            }
            for status_key, _ in Order.STATUS_CHOICES
        ],
        'orders_by_payment_status': [
            {
                'payment_status': payment_key,
                'count': payment_map.get(payment_key, {}).get('count', 0),
                'total_amount': payment_map.get(payment_key, {}).get('total_amount', '0.00'),
            }
            for payment_key, _ in Order.PAYMENT_STATUS_CHOICES
        ],
    }


def get_products_report(top_limit=10):
    """Aggregate product inventory counts, stock alerts, and top-selling items."""
    product_stats = Product.objects.aggregate(
        total_products=Count('id'),
        active_products=Count('id', filter=Q(is_active=True)),
        inactive_products=Count('id', filter=Q(is_active=False)),
        low_stock_count=Count(
            'id',
            filter=Q(stock_quantity__gte=1, stock_quantity__lte=5),
        ),
        out_of_stock_count=Count('id', filter=Q(stock_quantity=0)),
    )

    low_stock_qs = (
        Product.objects.filter(stock_quantity__gte=1, stock_quantity__lte=5)
        .order_by('stock_quantity', 'id')
        .values('id', 'name', 'stock_quantity', 'price', 'is_active')
    )

    out_of_stock_qs = (
        Product.objects.filter(stock_quantity=0)
        .order_by('id')
        .values('id', 'name', 'stock_quantity', 'price', 'is_active')
    )

    top_selling_qs = (
        OrderItem.objects.exclude(order__status='CANCELLED')
        .values(
            'product_id',
            'product__name',
            'product__price',
            'product__stock_quantity',
        )
        .annotate(
            total_quantity_sold=Coalesce(Sum('quantity'), 0),
            total_revenue=Coalesce(
                Sum('subtotal'),
                ZERO_DECIMAL,
                output_field=DECIMAL_OUTPUT,
            ),
        )
        .order_by('-total_quantity_sold', '-total_revenue')[:top_limit]
    )

    return {
        'total_products': product_stats['total_products'],
        'active_products': product_stats['active_products'],
        'inactive_products': product_stats['inactive_products'],
        'low_stock_count': product_stats['low_stock_count'],
        'out_of_stock_count': product_stats['out_of_stock_count'],
        'low_stock_products': [
            {
                'id': item['id'],
                'name': item['name'],
                'stock_quantity': item['stock_quantity'],
                'price': _format_decimal(item['price']),
                'is_active': item['is_active'],
            }
            for item in low_stock_qs
        ],
        'out_of_stock_products': [
            {
                'id': item['id'],
                'name': item['name'],
                'stock_quantity': item['stock_quantity'],
                'price': _format_decimal(item['price']),
                'is_active': item['is_active'],
            }
            for item in out_of_stock_qs
        ],
        'top_selling_products': [
            {
                'product_id': row['product_id'],
                'product_name': row['product__name'],
                'current_price': _format_decimal(row['product__price']),
                'stock_quantity': row['product__stock_quantity'],
                'total_quantity_sold': row['total_quantity_sold'],
                'total_revenue': _format_decimal(row['total_revenue']),
            }
            for row in top_selling_qs
        ],
    }
