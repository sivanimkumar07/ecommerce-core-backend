from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from users.permissions import IsAdminUser, IsCustomerOrAdmin

from .models import Order
from .serializers import OrderSerializer
from .services import cancel_order, delete_order_safely


class OrderListCreateView(generics.ListCreateAPIView):

    serializer_class = OrderSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsCustomerOrAdmin]

    def get_queryset(self):

        queryset = (
            Order.objects.select_related('customer', 'delivery_user')
            .prefetch_related('items__product')
            .order_by('-created_at')
        )

        # Customer can only view their own orders.
        if self.request.user.role == 'CUSTOMER':
            queryset = queryset.filter(customer=self.request.user)

        order_status = self.request.query_params.get('status')

        if order_status:
            queryset = queryset.filter(status=order_status.upper())

        payment_status = self.request.query_params.get('payment_status')

        if payment_status:
            queryset = queryset.filter(payment_status=payment_status.upper())

        customer_id = self.request.query_params.get('customer')

        if customer_id and self.request.user.role == 'ADMIN':
            try:
                customer_id_int = int(customer_id)
            except (TypeError, ValueError):
                raise ValidationError({
                    'customer': ['Customer ID must be a valid integer.']
                })

            queryset = queryset.filter(customer_id=customer_id_int)

        return queryset

    def perform_create(self, serializer):

        # Customer ID always comes from the logged-in account.
        if self.request.user.role == 'CUSTOMER':
            serializer.save(customer=self.request.user)
        else:
            serializer.save()


class OrderDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = (
        Order.objects.select_related('customer', 'delivery_user')
        .prefetch_related('items__product')
    )

    serializer_class = OrderSerializer
    authentication_classes = [JWTAuthentication]

    def get_permissions(self):

        if self.request.method == 'GET':
            return [IsCustomerOrAdmin()]

        return [IsAdminUser()]

    def get_queryset(self):

        queryset = super().get_queryset()

        if self.request.user.role == 'CUSTOMER':
            queryset = queryset.filter(customer=self.request.user)

        return queryset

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