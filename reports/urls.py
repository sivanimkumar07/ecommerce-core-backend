from django.urls import path

from .views import (
    OrdersReportView,
    OverviewReportView,
    ProductsReportView,
    SalesReportView,
)


urlpatterns = [
    path('overview/', OverviewReportView.as_view(), name='reports-overview'),
    path('sales/', SalesReportView.as_view(), name='reports-sales'),
    path('orders/', OrdersReportView.as_view(), name='reports-orders'),
    path('products/', ProductsReportView.as_view(), name='reports-products'),
]
