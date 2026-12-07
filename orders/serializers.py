
from decimal import Decimal

from django.db import transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Order, OrderItem
from .services import (
    generate_order_number,
    lock_products_for_items,
    merge_order_items,
    restore_order_stock,
)


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name',
        read_only=True
    )

    class Meta:
        model = OrderItem
        fields = [
            'id',
            'product',
            'product_name',
            'quantity',
            'price',
            'subtotal',
        ]
        read_only_fields = [
            'id',
            'product_name',
            'price',
            'subtotal',
        ]

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Quantity must be greater than zero.'
            )
        return value


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, required=False)

    customer_email = serializers.EmailField(
        source='customer.email',
        read_only=True
    )

    customer_name = serializers.CharField(
        source='customer.full_name',
        read_only=True
    )

    delivery_user_email = serializers.EmailField(
        source='delivery_user.email',
        read_only=True,
        allow_null=True,
    )

    delivery_user_name = serializers.CharField(
        source='delivery_user.full_name',
        read_only=True,
        allow_null=True,
    )

    order_number = serializers.CharField(
        max_length=50,
        required=False,
        validators=[
            UniqueValidator(queryset=Order.objects.all())
        ],
    )

    class Meta:
        model = Order

        fields = [
            'id',
            'customer',
            'customer_email',
            'customer_name',
            'order_number',
            'total_amount',
            'status',
            'payment_status',
            'shipping_address',
            'delivery_user',
            'delivery_user_email',
            'delivery_user_name',
            'delivery_status',
            'delivery_assigned_at',
            'items',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'customer_email',
            'customer_name',
            'delivery_user',
            'delivery_user_email',
            'delivery_user_name',
            'delivery_status',
            'delivery_assigned_at',
            'total_amount',
            'created_at',
            'updated_at',
        ]

        extra_kwargs = {
            'customer': {'required': False},
        }

    def validate_customer(self, value):
        if self.instance is not None:
            if value.pk != self.instance.customer_id:
                raise serializers.ValidationError(
                    'Order customer cannot be changed after order creation.'
                )
            return value

        if value.role != 'CUSTOMER':
            raise serializers.ValidationError(
                'Orders can only be created for users with the CUSTOMER role.'
            )

        if not value.is_active:
            raise serializers.ValidationError(
                'Cannot create an order for an inactive customer account.'
            )

        return value

    def validate_items(self, value):
        if self.instance is None and not value:
            raise serializers.ValidationError(
                'An order must contain at least one item.'
            )

        return value

    def validate(self, attrs):

        if self.instance is None:
            request = self.context.get('request')

            if request and request.user.role == 'CUSTOMER':
                attrs['customer'] = request.user
                attrs['status'] = 'PENDING'
                attrs['payment_status'] = 'PENDING'

            elif not attrs.get('customer'):
                raise serializers.ValidationError({
                    'customer': ['Customer is required.']
                })

        if self.instance is not None:

            if 'items' in attrs:
                raise serializers.ValidationError({
                    'items': [
                        'Order items cannot be changed after order creation.'
                    ]
                })

            if (
                'order_number' in attrs
                and attrs['order_number'] != self.instance.order_number
            ):
                raise serializers.ValidationError({
                    'order_number': [
                        'Order number cannot be changed after order creation.'
                    ]
                })

            new_status = attrs.get('status')

            if new_status is not None:

                if (
                    self.instance.status == 'DELIVERED'
                    and new_status == 'CANCELLED'
                ):
                    raise serializers.ValidationError({
                        'status': [
                            'Delivered orders cannot be cancelled.'
                        ]
                    })

                if (
                    self.instance.status == 'CANCELLED'
                    and new_status != 'CANCELLED'
                ):
                    raise serializers.ValidationError({
                        'status': [
                            'Cancelled orders cannot be changed to another status.'
                        ]
                    })

                if (
                    self.instance.status == 'CANCELLED'
                    and new_status == 'CANCELLED'
                    and (
                        self.partial
                        or set(attrs.keys()) == {'status'}
                    )
                ):
                    raise serializers.ValidationError({
                        'status': ['Order is already cancelled.']
                    })

        else:

            if not attrs.get('items'):
                raise serializers.ValidationError({
                    'items': [
                        'An order must contain at least one item.'
                    ]
                })

            if attrs.get('status') == 'CANCELLED':
                raise serializers.ValidationError({
                    'status': [
                        'Cannot create an order with CANCELLED status.'
                    ]
                })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        items_data = validated_data.pop('items')

        if not validated_data.get('order_number'):
            validated_data['order_number'] = generate_order_number()

        merged_items = merge_order_items(items_data)

        products_map = lock_products_for_items(
            [item['product'].pk for item in merged_items]
        )

        # Validate product availability and stock.
        for item_data in merged_items:

            product = products_map[item_data['product'].pk]
            quantity = item_data['quantity']

            if not product.is_active:
                raise serializers.ValidationError({
                    'items': [
                        f"{product.name} is not available."
                    ]
                })

            if product.stock_quantity < quantity:
                raise serializers.ValidationError({
                    'items': [
                        f"Insufficient stock for {product.name}. "
                        f"Available stock: {product.stock_quantity}."
                    ]
                })

        order = Order.objects.create(
            total_amount=Decimal('0.00'),
            **validated_data,
        )

        total_amount = Decimal('0.00')

        for item_data in merged_items:

            product = products_map[item_data['product'].pk]
            quantity = item_data['quantity']

            price = product.price
            subtotal = price * quantity

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=price,
                subtotal=subtotal,
            )

            product.stock_quantity -= quantity

            product.save(
                update_fields=['stock_quantity']
            )

            total_amount += subtotal

        order.total_amount = total_amount

        order.save(
            update_fields=['total_amount']
        )

        return order

    @transaction.atomic
    def update(self, instance, validated_data):

        order = Order.objects.select_for_update().get(
            pk=instance.pk
        )

        new_status = validated_data.get('status')

        if new_status is not None:

            if (
                order.status == 'DELIVERED'
                and new_status == 'CANCELLED'
            ):
                raise serializers.ValidationError({
                    'status': [
                        'Delivered orders cannot be cancelled.'
                    ]
                })

            if (
                order.status == 'CANCELLED'
                and new_status != 'CANCELLED'
            ):
                raise serializers.ValidationError({
                    'status': [
                        'Cancelled orders cannot be changed to another status.'
                    ]
                })

            if (
                order.status == 'CANCELLED'
                and new_status == 'CANCELLED'
                and (
                    self.partial
                    or set(validated_data.keys()) == {'status'}
                )
            ):
                raise serializers.ValidationError({
                    'status': ['Order is already cancelled.']
                })

            if (
                new_status == 'CANCELLED'
                and order.status != 'CANCELLED'
            ):
                restore_order_stock(order)

        for attr, value in validated_data.items():
            setattr(order, attr, value)

        order.save()

        return order
