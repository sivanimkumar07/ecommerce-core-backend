from django.urls import path

from .views import (
    admin_web_login,
    admin_dashboard,
    admin_web_logout
)

urlpatterns = [
    path('', admin_web_login, name='admin-web-login'),
    path('dashboard/', admin_dashboard, name='admin-dashboard'),
    path('logout/', admin_web_logout, name='admin-web-logout'),
]