
from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser
            and request.user.role == 'ADMIN'
        )


class IsCustomerOrAdmin(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and (
                request.user.role == 'CUSTOMER'
                or (
                    request.user.role == 'ADMIN'
                    and request.user.is_superuser
                )
            )
        )
