from rest_framework import serializers

from orders.models import Order
from users.models import User
from .services import validate_delivery_user_eligible


class DeliveryUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        min_length=8,
        style={'input_type': 'password'},
    )
    phone_number = serializers.CharField(
        max_length=15,
        required=True,
        allow_blank=False,
    )
    role = serializers.CharField(required=False, default='DELIVERY')

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'password',
            'full_name',
            'phone_number',
            'profile_image',
            'role',
            'is_active',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def validate_email(self, value):
        normalized_email = User.objects.normalize_email(value)
        qs = User.objects.filter(email__iexact=normalized_email)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                'A user with this email address already exists.'
            )
        return normalized_email

    def validate_role(self, value):
        if value != 'DELIVERY':
            raise serializers.ValidationError(
                'Delivery user role cannot be changed from DELIVERY.'
            )
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({
                'password': ['This field is required.']
            })
        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        validated_data['role'] = 'DELIVERY'
        return User.objects.create_user(
            password=password,
            **validated_data,
        )

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        validated_data.pop('role', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)

        instance.save()
        return instance


class DeliveryAssignmentCreateSerializer(serializers.Serializer):
    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    delivery_user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    delivery_status = serializers.ChoiceField(
        choices=Order.DELIVERY_STATUS_CHOICES,
        default='ASSIGNED',
        required=False,
    )

    def validate_delivery_user(self, value):
        validate_delivery_user_eligible(value)
        return value

    def validate_order(self, value):
        if value.status == 'CANCELLED':
            raise serializers.ValidationError(
                'Cancelled orders cannot be assigned for delivery.'
            )
        if value.status == 'DELIVERED' or value.delivery_status == 'DELIVERED':
            raise serializers.ValidationError(
                'Delivered orders cannot be assigned for delivery.'
            )
        if value.delivery_user_id is not None:
            raise serializers.ValidationError(
                'Order is already assigned to a delivery user. '
                'Use the update endpoint to reassign.'
            )
        return value


class DeliveryAssignmentUpdateSerializer(serializers.Serializer):
    delivery_user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
    )
    delivery_status = serializers.ChoiceField(
        choices=Order.DELIVERY_STATUS_CHOICES,
        required=False,
    )

    def validate_delivery_user(self, value):
        validate_delivery_user_eligible(value)
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                'Provide at least delivery_user or delivery_status to update.'
            )
        return attrs


class DeliveryStatusUpdateSerializer(serializers.Serializer):
    delivery_status = serializers.ChoiceField(
        choices=Order.DELIVERY_STATUS_CHOICES,
        required=True,
    )


class DeliveryAssignmentDetailSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(source='id', read_only=True)
    order_status = serializers.CharField(source='status', read_only=True)
    customer_name = serializers.CharField(source='customer.full_name', read_only=True)
    customer_email = serializers.EmailField(source='customer.email', read_only=True)
    delivery_user_name = serializers.CharField(
        source='delivery_user.full_name',
        read_only=True,
        allow_null=True,
    )
    delivery_user_email = serializers.EmailField(
        source='delivery_user.email',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Order
        fields = [
            'order_id',
            'order_number',
            'order_status',
            'payment_status',
            'total_amount',
            'shipping_address',
            'customer',
            'customer_name',
            'customer_email',
            'delivery_user',
            'delivery_user_name',
            'delivery_user_email',
            'delivery_status',
            'delivery_assigned_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields
