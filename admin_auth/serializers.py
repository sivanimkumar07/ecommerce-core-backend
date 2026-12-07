from rest_framework import serializers
from orders.models import Order
from users.models import User


class AdminLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        style={'input_type': 'password'}
    )


class AdminProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'full_name',
            'phone_number',
            'profile_image',
            'role',
            'created_at',
        ]

        read_only_fields = fields
class AdminLogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()       
class AdminForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
class AdminResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(
        write_only=True,
        min_length=8,
        style={'input_type': 'password'}
    )
class RecentOrderDashboardSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(source='id', read_only=True)
    customer_name = serializers.CharField(source='customer.full_name', read_only=True)
    customer_email = serializers.EmailField(source='customer.email', read_only=True)
    order_status = serializers.CharField(source='status', read_only=True)

    class Meta:
        model = Order
        fields = [
            'order_id',
            'order_number',
            'customer_name',
            'customer_email',
            'total_amount',
            'order_status',
            'payment_status',
            'delivery_status',
            'created_at',
        ]
        read_only_fields = fields


class RecentUserDashboardSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'full_name',
            'email',
            'role',
            'is_active',
            'created_at',
        ]
        read_only_fields = fields


class AdminDashboardSerializer(serializers.Serializer):
    summary = serializers.DictField()
    sales = serializers.DictField()
    inventory = serializers.DictField()
    delivery = serializers.DictField()
    recent_orders = RecentOrderDashboardSerializer(many=True)
    recent_users = RecentUserDashboardSerializer(many=True)