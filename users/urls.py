from django.urls import path
from .views import UserListCreateView, UserDetailView
from .profile_views import CustomerProfileView

urlpatterns = [
    path('', UserListCreateView.as_view(), name='user-list-create'),
    path('<int:pk>/', UserDetailView.as_view(), name='user-detail'),
    path('profile/', CustomerProfileView.as_view(), name='customer-profile'),
]