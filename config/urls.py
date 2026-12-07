from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    # Admin Website Pages
    path('', include('admin_auth.web_urls')),

    # Django Admin
    path('django-admin/', admin.site.urls),

    # Admin APIs
    path('api/admin/reports/', include('reports.urls')),
    path('api/admin/', include('admin_auth.urls')),

    # User Management APIs
    path('api/users/', include('users.urls')),

    path('api/categories/', include('categories.urls')),
    # Product Management APIs
    path('api/products/', include('products.urls')),
    path('api/orders/', include('orders.urls')),
    path('api/delivery/', include('delivery.urls')),

    path('api/auth/', include('users.auth_urls')),
]