from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from orders.models import Order
from users.models import User
from users.permissions import IsAdminUser
from .serializers import (
    DeliveryAssignmentCreateSerializer,
    DeliveryAssignmentDetailSerializer,
    DeliveryAssignmentUpdateSerializer,
    DeliveryStatusUpdateSerializer,
    DeliveryUserSerializer,
)
from .services import (
    assign_delivery_to_order,
    delete_delivery_user_safely,
    update_delivery_assignment,
)


class DeliveryUserListCreateView(generics.ListCreateAPIView):
    serializer_class = DeliveryUserSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        queryset = User.objects.filter(role='DELIVERY').order_by('-created_at')
        is_active = self.request.query_params.get('is_active')
        if is_active:
            normalized = is_active.lower()
            if normalized == 'true':
                queryset = queryset.filter(is_active=True)
            elif normalized == 'false':
                queryset = queryset.filter(is_active=False)
            else:
                raise ValidationError({
                    'is_active': ['is_active must be true or false.']
                })
        return queryset


class DeliveryUserDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = User.objects.filter(role='DELIVERY')
    serializer_class = DeliveryUserSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def perform_destroy(self, instance):
        delete_delivery_user_safely(instance.pk)


class DeliveryAssignmentListCreateView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        queryset = (
            Order.objects.select_related('customer', 'delivery_user')
            .filter(delivery_user__isnull=False)
            .order_by('-delivery_assigned_at', '-created_at')
        )

        delivery_user_id = request.query_params.get('delivery_user')
        if delivery_user_id:
            try:
                delivery_user_id_int = int(delivery_user_id)
            except (TypeError, ValueError):
                raise ValidationError({
                    'delivery_user': ['Delivery user ID must be a valid integer.']
                })
            queryset = queryset.filter(delivery_user_id=delivery_user_id_int)

        delivery_status = request.query_params.get('delivery_status')
        if delivery_status:
            queryset = queryset.filter(delivery_status=delivery_status.upper())

        order_status = request.query_params.get('status')
        if order_status:
            queryset = queryset.filter(status=order_status.upper())

        serializer = DeliveryAssignmentDetailSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = DeliveryAssignmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = assign_delivery_to_order(
            order_id=serializer.validated_data['order'].pk,
            delivery_user_id=serializer.validated_data['delivery_user'].pk,
            delivery_status=serializer.validated_data.get('delivery_status', 'ASSIGNED'),
        )
        response_serializer = DeliveryAssignmentDetailSerializer(order)
        return Response(
            {
                'message': 'Delivery user assigned to order successfully.',
                'assignment': response_serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )


class DeliveryAssignmentDetailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def _get_assigned_order(self, order_id):
        try:
            order = Order.objects.select_related('customer', 'delivery_user').get(
                pk=order_id
            )
        except Order.DoesNotExist:
            raise NotFound({'detail': 'Order not found.'})

        if order.delivery_user_id is None and order.delivery_status is None:
            raise NotFound({'detail': 'No delivery assignment found for this order.'})

        return order

    def get(self, request, order_id):
        order = self._get_assigned_order(order_id)
        serializer = DeliveryAssignmentDetailSerializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request, order_id):
        return self._update(request, order_id, partial=False)

    def patch(self, request, order_id):
        return self._update(request, order_id, partial=True)

    def _update(self, request, order_id, partial):
        serializer = DeliveryAssignmentUpdateSerializer(
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)

        delivery_user = serializer.validated_data.get('delivery_user')
        order = update_delivery_assignment(
            order_id=order_id,
            delivery_user_id=delivery_user.pk if delivery_user else None,
            delivery_status=serializer.validated_data.get('delivery_status'),
        )
        response_serializer = DeliveryAssignmentDetailSerializer(order)
        return Response(
            {
                'message': 'Delivery assignment updated successfully.',
                'assignment': response_serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class DeliveryStatusUpdateView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def patch(self, request, order_id):
        serializer = DeliveryStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = update_delivery_assignment(
            order_id=order_id,
            delivery_status=serializer.validated_data['delivery_status'],
        )
        response_serializer = DeliveryAssignmentDetailSerializer(order)
        return Response(
            {
                'message': 'Delivery status updated successfully.',
                'assignment': response_serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class DeliveryUserOrdersView(generics.ListAPIView):
    serializer_class = DeliveryAssignmentDetailSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        delivery_user_id = self.kwargs['pk']
        if not User.objects.filter(pk=delivery_user_id, role='DELIVERY').exists():
            raise NotFound({'detail': 'Delivery user not found.'})

        queryset = (
            Order.objects.select_related('customer', 'delivery_user')
            .filter(delivery_user_id=delivery_user_id)
            .order_by('-delivery_assigned_at', '-created_at')
        )

        delivery_status = self.request.query_params.get('delivery_status')
        if delivery_status:
            queryset = queryset.filter(delivery_status=delivery_status.upper())

        return queryset
