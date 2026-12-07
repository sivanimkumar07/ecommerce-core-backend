
from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.shortcuts import render, redirect

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated,AllowAny

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes

from users.permissions import IsAdminUser
from users.models import User

from .serializers import (
    AdminLoginSerializer,
    AdminProfileSerializer,
    AdminLogoutSerializer,
    AdminForgotPasswordSerializer,
    AdminResetPasswordSerializer,
    AdminDashboardSerializer,
)
from .services import get_admin_dashboard_data
from django.contrib.auth import logout as auth_logout
from django.urls import path
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode




def admin_web_logout(request):

    auth_logout(request)

    return redirect('admin-web-login')


def admin_web_login(request):

    if request.method == 'POST':

        email = request.POST.get('email')
        password = request.POST.get('password')

        user = authenticate(
            request,
            email=email,
            password=password
        )

        if user is not None and user.is_superuser and user.role == 'ADMIN':

            auth_login(request, user)

            return redirect('admin-dashboard')

        return render(request, 'admin_auth/login.html', {
            'error': 'Invalid admin email or password'
        })

    return render(request, 'admin_auth/login.html')

# Admin Login API
class AdminLoginView(APIView):

    def post(self, request):

        serializer = AdminLoginSerializer(data=request.data)

        if serializer.is_valid():

            email = serializer.validated_data['email']
            password = serializer.validated_data['password']

            user = authenticate(
                request,
                email=email,
                password=password
            )

            if user is not None and user.is_superuser and user.role == 'ADMIN':

                refresh = RefreshToken.for_user(user)

                return Response({
                    'message': 'Admin login successful',
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'admin': {
                        'id': user.id,
                        'email': user.email,
                        'full_name': user.full_name,
                        'role': user.role
                    }
                }, status=status.HTTP_200_OK)

            return Response({
                'error': 'Invalid admin credentials'
            }, status=status.HTTP_401_UNAUTHORIZED)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
def admin_dashboard(request):

    if not request.user.is_authenticated:
        return redirect('admin-web-login')

    if not request.user.is_superuser or request.user.role != 'ADMIN':
        return redirect('admin-web-login')

    return render(request, 'admin_auth/dashboard.html')

# Admin Profile API
class AdminProfileView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):

        serializer = AdminProfileSerializer(request.user)

        return Response({
            'message': 'Admin profile retrieved successfully',
            'admin': serializer.data
        }, status=status.HTTP_200_OK)


# Admin Logout API
class AdminLogoutView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request):

        serializer = AdminLogoutSerializer(data=request.data)

        if serializer.is_valid():

            try:
                refresh_token = serializer.validated_data['refresh']
                token = RefreshToken(refresh_token)
                token.blacklist()

                return Response({
                    'message': 'Admin logout successful'
                }, status=status.HTTP_200_OK)

            except TokenError:
                return Response({
                    'error': 'Invalid or expired refresh token'
                }, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
class AdminForgotPasswordView(APIView):

    def post(self, request):

        serializer = AdminForgotPasswordSerializer(data=request.data)

        if serializer.is_valid():

            email = serializer.validated_data['email']

            user = User.objects.filter(
                email=email,
                role='ADMIN',
                is_superuser=True,
                is_active=True
            ).first()

            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))

                token = default_token_generator.make_token(user)

                reset_link = (
                    f"http://127.0.0.1:8000/api/admin/reset-password/"
                    f"?uid={uid}&token={token}"
                )

                send_mail(
                    subject='Admin Password Reset',
                    message=f'Use this link to reset your password: {reset_link}',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False
                )

            return Response({
                'message': 'If the admin email exists, a password reset link will be sent.'
            }, status=status.HTTP_200_OK)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
class AdminResetPasswordView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        serializer = AdminResetPasswordSerializer(data=request.data)

        if serializer.is_valid():

            uid = serializer.validated_data['uid']
            token = serializer.validated_data['token']
            new_password = serializer.validated_data['new_password']

            try:
                user_id = force_str(urlsafe_base64_decode(uid))

                user = User.objects.get(
                    pk=user_id,
                    role='ADMIN',
                    is_superuser=True,
                    is_active=True
                )

            except (TypeError, ValueError, OverflowError, User.DoesNotExist):
                return Response({
                    'error': 'Invalid password reset link'
                }, status=status.HTTP_400_BAD_REQUEST)

            if not default_token_generator.check_token(user, token):
                return Response({
                    'error': 'Invalid or expired password reset link'
                }, status=status.HTTP_400_BAD_REQUEST)

            user.set_password(new_password)
            user.save()

            return Response({
                'message': 'Admin password reset successful'
            }, status=status.HTTP_200_OK)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
class AdminDashboardView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        dashboard_data = get_admin_dashboard_data()
        serializer = AdminDashboardSerializer(dashboard_data)

        return Response({
            'message': 'Admin dashboard data retrieved successfully.',
            'dashboard': serializer.data,
        }, status=status.HTTP_200_OK)
