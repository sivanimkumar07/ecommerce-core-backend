from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from .profile_serializers import CustomerProfileSerializer
from .permissions import IsCustomerOrAdmin


class CustomerProfileView(generics.RetrieveUpdateAPIView):

    serializer_class = CustomerProfileSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsCustomerOrAdmin]

    def get_object(self):
        return self.request.user