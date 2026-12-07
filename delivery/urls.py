from django.urls import path

from .views import (
    DeliveryAssignmentDetailView,
    DeliveryAssignmentListCreateView,
    DeliveryStatusUpdateView,
    DeliveryUserDetailView,
    DeliveryUserListCreateView,
    DeliveryUserOrdersView,
)


urlpatterns = [
    path('', DeliveryUserListCreateView.as_view(), name='delivery-user-list-create'),
    path(
        'assignments/',
        DeliveryAssignmentListCreateView.as_view(),
        name='delivery-assignment-list-create',
    ),
    path(
        'assignments/<int:order_id>/',
        DeliveryAssignmentDetailView.as_view(),
        name='delivery-assignment-detail',
    ),
    path(
        'assignments/<int:order_id>/status/',
        DeliveryStatusUpdateView.as_view(),
        name='delivery-status-update',
    ),
    path('<int:pk>/', DeliveryUserDetailView.as_view(), name='delivery-user-detail'),
    path(
        '<int:pk>/orders/',
        DeliveryUserOrdersView.as_view(),
        name='delivery-user-orders',
    ),
]
