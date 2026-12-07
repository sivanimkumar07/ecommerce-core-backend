from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from orders.models import Order
from users.models import User


def validate_delivery_user_eligible(delivery_user):
    """Ensure the user has role DELIVERY and is active."""
    if delivery_user.role != 'DELIVERY':
        raise ValidationError({
            'delivery_user': ['Selected user must have the DELIVERY role.']
        })
    if not delivery_user.is_active:
        raise ValidationError({
            'delivery_user': ['Cannot assign an inactive delivery user.']
        })


@transaction.atomic
def assign_delivery_to_order(order_id, delivery_user_id, delivery_status='ASSIGNED'):
    """Atomically assign an active delivery user to an eligible order."""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise NotFound({'detail': 'Order not found.'})

    if order.status == 'CANCELLED':
        raise ValidationError({
            'order': ['Cancelled orders cannot be assigned for delivery.']
        })

    if order.status == 'DELIVERED' or order.delivery_status == 'DELIVERED':
        raise ValidationError({
            'order': ['Delivered orders cannot be assigned for delivery.']
        })

    if order.delivery_user_id is not None:
        raise ValidationError({
            'order': [
                'Order is already assigned to a delivery user. '
                'Use the update endpoint to reassign.'
            ]
        })

    try:
        delivery_user = User.objects.select_for_update().get(pk=delivery_user_id)
    except User.DoesNotExist:
        raise ValidationError({
            'delivery_user': ['Selected delivery user does not exist.']
        })

    validate_delivery_user_eligible(delivery_user)

    order.delivery_user = delivery_user
    order.delivery_status = delivery_status
    order.delivery_assigned_at = timezone.now()

    update_fields = [
        'delivery_user',
        'delivery_status',
        'delivery_assigned_at',
        'updated_at',
    ]
    if delivery_status == 'DELIVERED':
        order.status = 'DELIVERED'
        update_fields.append('status')

    order.save(update_fields=update_fields)
    return Order.objects.select_related('customer', 'delivery_user').get(pk=order.pk)


@transaction.atomic
def update_delivery_assignment(order_id, delivery_user_id=None, delivery_status=None):
    """Atomically update the assigned delivery user and/or delivery status."""
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise NotFound({'detail': 'Order not found.'})

    if order.status == 'CANCELLED':
        raise ValidationError({
            'order': ['Cancelled orders cannot have delivery assignments updated.']
        })

    if order.delivery_user_id is None and order.delivery_status is None:
        raise ValidationError({
            'order': ['Order does not have a delivery assignment yet.']
        })

    if order.status == 'DELIVERED' or order.delivery_status == 'DELIVERED':
        raise ValidationError({
            'delivery_status': [
                'Delivery assignment for a delivered order cannot be modified.'
            ]
        })

    update_fields = ['updated_at']

    if delivery_user_id is not None:
        try:
            delivery_user = User.objects.select_for_update().get(pk=delivery_user_id)
        except User.DoesNotExist:
            raise ValidationError({
                'delivery_user': ['Selected delivery user does not exist.']
            })

        validate_delivery_user_eligible(delivery_user)

        if order.delivery_user_id != delivery_user.pk:
            order.delivery_user = delivery_user
            order.delivery_assigned_at = timezone.now()
            update_fields.extend(['delivery_user', 'delivery_assigned_at'])

    if delivery_status is not None:
        order.delivery_status = delivery_status
        update_fields.append('delivery_status')
        if delivery_status == 'DELIVERED':
            order.status = 'DELIVERED'
            update_fields.append('status')

    order.save(update_fields=update_fields)
    return Order.objects.select_related('customer', 'delivery_user').get(pk=order.pk)


@transaction.atomic
def delete_delivery_user_safely(user_id):
    """Delete a delivery user while preserving order history and avoiding DB errors."""
    try:
        user = User.objects.select_for_update().get(pk=user_id, role='DELIVERY')
    except User.DoesNotExist:
        raise NotFound({'detail': 'Delivery user not found.'})

    # Unassign open orders so they are not left dangling with a null user and active status.
    (
        Order.objects.select_for_update()
        .filter(delivery_user=user)
        .exclude(status__in=['DELIVERED', 'CANCELLED'])
        .update(
            delivery_user=None,
            delivery_status=None,
            delivery_assigned_at=None,
        )
    )

    try:
        user.delete()
    except ProtectedError:
        raise ValidationError({
            'detail': (
                'Cannot delete this user because they have protected '
                'customer order records.'
            )
        })
