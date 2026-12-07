
from rest_framework import generics
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Product
from .serializers import ProductSerializer
from users.permissions import IsAdminUser


class ProductListCreateView(generics.ListCreateAPIView):

    queryset = Product.objects.all().order_by('-created_at')
    serializer_class = ProductSerializer

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Product.objects.all()
    serializer_class = ProductSerializer

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]
