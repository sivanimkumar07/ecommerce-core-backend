from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from users.permissions import IsAdminUser
from .models import Order
from .serializers import OrderSerializer
from .services import cancel_order, delete_order_safely


class OrderListCreateView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        queryset = (
            Order.objects.select_related('customer', 'delivery_user')
            .prefetch_related('items__product')
            .order_by('-created_at')
        )

        order_status = self.request.query_params.get('status')
        if order_status:
            queryset = queryset.filter(status=order_status.upper())

        payment_status = self.request.query_params.get('payment_status')
        if payment_status:
            queryset = queryset.filter(payment_status=payment_status.upper())

        customer_id = self.request.query_params.get('customer')
        if customer_id:
            try:
                customer_id_int = int(customer_id)
            except (TypeError, ValueError):
                raise ValidationError({
                    'customer': ['Customer ID must be a valid integer.']
                })
            queryset = queryset.filter(customer_id=customer_id_int)

        return queryset


class OrderDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = (
        Order.objects.select_related('customer', 'delivery_user')
        .prefetch_related('items__product')
    )
    serializer_class = OrderSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def perform_destroy(self, instance):
        delete_order_safely(instance.pk)


class OrderCancelView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        order = cancel_order(pk)
        serializer = OrderSerializer(order)
        return Response(
            {
                'message': 'Order cancelled and product stock restored successfully.',
                'order': serializer.data,
            },
            status=status.HTTP_200_OK,
        )
