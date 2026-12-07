
from rest_framework import generics
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Category
from .serializers import CategorySerializer
from users.permissions import IsAdminUser


class CategoryListCreateView(generics.ListCreateAPIView):

    queryset = Category.objects.all().order_by('-created_at')
    serializer_class = CategorySerializer

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]


class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]
