from django.urls import path

from .views import (
    AdminLoginView,
    AdminProfileView,
    AdminLogoutView,
    AdminForgotPasswordView,
    AdminResetPasswordView
)
from .views import (
    AdminLoginView,
    AdminProfileView,
    AdminLogoutView,
    AdminForgotPasswordView,
    AdminResetPasswordView,
    AdminDashboardView
)

urlpatterns = [
    path('login/', AdminLoginView.as_view(), name='admin-login'),
    path('me/', AdminProfileView.as_view(), name='admin-profile'),
    path('logout/', AdminLogoutView.as_view(), name='admin-logout'),
    path('forgot-password/', AdminForgotPasswordView.as_view(), name='admin-forgot-password'),
    path('reset-password/', AdminResetPasswordView.as_view(), name='admin-reset-password'),
    path('dashboard/', AdminDashboardView.as_view(), name='admin-dashboard-api'),
]