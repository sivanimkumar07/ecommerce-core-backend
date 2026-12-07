import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from products.models import Product
from .models import Order


def generate_order_number():
    """Generate a unique human-readable order number."""
    date_part = timezone.now().strftime('%Y%m%d')
    for _ in range(10):
        candidate = f"ORD-{date_part}-{uuid.uuid4().hex[:8].upper()}"
        if not Order.objects.filter(order_number=candidate).exists():
            return candidate
    return f"ORD-{date_part}-{uuid.uuid4().hex.upper()}"


def merge_order_items(items_data):
    """Aggregate duplicate product entries in order items by summing quantities."""
    merged = {}
    for item in items_data:
        product = item['product']
        quantity = item['quantity']
        if product.pk in merged:
            merged[product.pk]['quantity'] += quantity
        else:
            merged[product.pk] = {
                'product': product,
                'quantity': quantity,
            }
    return list(merged.values())


def lock_products_for_items(product_ids):
    """Lock Product rows in ascending PK order to avoid database deadlocks."""
    unique_ids = sorted(set(product_ids))
    products = Product.objects.select_for_update().filter(
        pk__in=unique_ids
    ).order_by('pk')
    return {product.pk: product for product in products}


def restore_order_stock(order):
    """Restore product stock quantities for all items of a locked order."""
    items = list(order.items.select_related('product'))
    if not items:
        return

    products_map = lock_products_for_items([item.product_id for item in items])
    for item in items:
        product = products_map[item.product_id]
        product.stock_quantity += item.quantity
        product.save(update_fields=['stock_quantity'])


@transaction.atomic
def cancel_order(order_id):
    """Atomically cancel an eligible order and restore its product stock."""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise NotFound({'detail': 'Order not found.'})

    if order.status == 'DELIVERED':
        raise ValidationError({
            'status': ['Delivered orders cannot be cancelled.']
        })

    if order.status == 'CANCELLED':
        raise ValidationError({
            'status': ['Order is already cancelled.']
        })

    restore_order_stock(order)
    order.status = 'CANCELLED'
    order.save(update_fields=['status', 'updated_at'])
    return order


@transaction.atomic
def delete_order_safely(order_id):
    """Delete an order without corrupting product stock records."""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise NotFound({'detail': 'Order not found.'})

    if order.status == 'DELIVERED':
        raise ValidationError({
            'detail': 'Delivered orders cannot be deleted.'
        })

    if order.status != 'CANCELLED':
        restore_order_stock(order)

    order.delete()
