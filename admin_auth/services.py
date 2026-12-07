from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce

from categories.models import Category
from orders.models import Order
from products.models import Product
from reports.services import (
    DECIMAL_OUTPUT,
    ZERO_DECIMAL,
    _format_decimal,
    get_products_report,
)
from users.models import User


def get_admin_dashboard_data():
    """Aggregate summary, sales, inventory, delivery, and recent records."""
    user_stats = User.objects.aggregate(
        total_users=Count('id'),
        total_admins=Count('id', filter=Q(role='ADMIN')),
        total_customers=Count('id', filter=Q(role='CUSTOMER')),
        total_delivery_users=Count('id', filter=Q(role='DELIVERY')),
        active_users=Count('id', filter=Q(is_active=True)),
        inactive_users=Count('id', filter=Q(is_active=False)),
    )

    category_stats = Category.objects.aggregate(
        total_categories=Count('id'),
        active_categories=Count('id', filter=Q(is_active=True)),
        inactive_categories=Count('id', filter=Q(is_active=False)),
    )

    products_report = get_products_report()
    stock_stats = Product.objects.aggregate(
        total_stock=Coalesce(Sum('stock_quantity'), 0),
    )

    paid_non_cancelled = Q(payment_status='PAID') & ~Q(status='CANCELLED')

    order_stats = Order.objects.aggregate(
        total_orders=Count('id'),
        pending_orders=Count('id', filter=Q(status='PENDING')),
        confirmed_orders=Count('id', filter=Q(status='CONFIRMED')),
        processing_orders=Count('id', filter=Q(status='PROCESSING')),
        shipped_orders=Count('id', filter=Q(status='SHIPPED')),
        delivered_orders=Count('id', filter=Q(status='DELIVERED')),
        cancelled_orders=Count('id', filter=Q(status='CANCELLED')),
        total_revenue=Coalesce(
            Sum('total_amount', filter=paid_non_cancelled),
            ZERO_DECIMAL,
            output_field=DECIMAL_OUTPUT,
        ),
        total_paid_orders=Count('id', filter=paid_non_cancelled),
        total_pending_payments=Count('id', filter=Q(payment_status='PENDING')),
        total_failed_payments=Count('id', filter=Q(payment_status='FAILED')),
        total_refunded_payments=Count('id', filter=Q(payment_status='REFUNDED')),
        total_assigned_orders=Count('id', filter=Q(delivery_user__isnull=False)),
        assigned_orders=Count('id', filter=Q(delivery_status='ASSIGNED')),
        picked_up_orders=Count('id', filter=Q(delivery_status='PICKED_UP')),
        in_transit_orders=Count('id', filter=Q(delivery_status='IN_TRANSIT')),
        out_for_delivery_orders=Count(
            'id',
            filter=Q(delivery_status='OUT_FOR_DELIVERY'),
        ),
        delivery_completed_orders=Count(
            'id',
            filter=Q(delivery_status='DELIVERED'),
        ),
        failed_deliveries=Count('id', filter=Q(delivery_status='FAILED')),
        returned_deliveries=Count('id', filter=Q(delivery_status='RETURNED')),
        unassigned_orders=Count(
            'id',
            filter=Q(delivery_user__isnull=True)
            & ~Q(status__in=['CANCELLED', 'DELIVERED']),
        ),
    )

    recent_orders = list(
        Order.objects.select_related('customer').order_by('-created_at', '-id')[:5]
    )
    recent_users = list(User.objects.order_by('-created_at', '-id')[:5])

    return {
        'summary': {
            'total_users': user_stats['total_users'],
            'total_admins': user_stats['total_admins'],
            'total_customers': user_stats['total_customers'],
            'total_delivery_users': user_stats['total_delivery_users'],
            'active_users': user_stats['active_users'],
            'inactive_users': user_stats['inactive_users'],
            'total_products': products_report['total_products'],
            'active_products': products_report['active_products'],
            'inactive_products': products_report['inactive_products'],
            'total_categories': category_stats['total_categories'],
            'active_categories': category_stats['active_categories'],
            'inactive_categories': category_stats['inactive_categories'],
            'total_orders': order_stats['total_orders'],
            'pending_orders': order_stats['pending_orders'],
            'confirmed_orders': order_stats['confirmed_orders'],
            'processing_orders': order_stats['processing_orders'],
            'shipped_orders': order_stats['shipped_orders'],
            'delivered_orders': order_stats['delivered_orders'],
            'cancelled_orders': order_stats['cancelled_orders'],
        },
        'sales': {
            'total_revenue': _format_decimal(order_stats['total_revenue']),
            'total_paid_orders': order_stats['total_paid_orders'],
            'total_pending_payments': order_stats['total_pending_payments'],
            'total_failed_payments': order_stats['total_failed_payments'],
            'total_refunded_payments': order_stats['total_refunded_payments'],
        },
        'inventory': {
            'total_stock': stock_stats['total_stock'],
            'low_stock_count': products_report['low_stock_count'],
            'out_of_stock_count': products_report['out_of_stock_count'],
            'low_stock_products': products_report['low_stock_products'],
            'out_of_stock_products': products_report['out_of_stock_products'],
        },
        'delivery': {
            'total_assigned_orders': order_stats['total_assigned_orders'],
            'assigned_orders': order_stats['assigned_orders'],
            'picked_up_orders': order_stats['picked_up_orders'],
            'in_transit_orders': order_stats['in_transit_orders'],
            'out_for_delivery_orders': order_stats['out_for_delivery_orders'],
            'delivery_completed_orders': order_stats['delivery_completed_orders'],
            'failed_deliveries': order_stats['failed_deliveries'],
            'returned_deliveries': order_stats['returned_deliveries'],
            'unassigned_orders': order_stats['unassigned_orders'],
        },
        'recent_orders': recent_orders,
        'recent_users': recent_users,
    }
