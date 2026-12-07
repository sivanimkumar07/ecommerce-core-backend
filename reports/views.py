from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from users.permissions import IsAdminUser
from .services import (
    get_orders_report,
    get_overview_report,
    get_products_report,
    get_sales_report,
    parse_date_range,
)


class OverviewReportView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        data = get_overview_report()
        return Response(
            {
                'message': 'Overview report retrieved successfully.',
                'report': data,
            },
            status=status.HTTP_200_OK,
        )


class SalesReportView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        start_date, end_date = parse_date_range(request.query_params)
        data = get_sales_report(start_date=start_date, end_date=end_date)
        return Response(
            {
                'message': 'Sales report retrieved successfully.',
                'report': data,
            },
            status=status.HTTP_200_OK,
        )


class OrdersReportView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        start_date, end_date = parse_date_range(request.query_params)
        data = get_orders_report(start_date=start_date, end_date=end_date)
        return Response(
            {
                'message': 'Orders report retrieved successfully.',
                'report': data,
            },
            status=status.HTTP_200_OK,
        )


class ProductsReportView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        raw_limit = request.query_params.get('limit')
        top_limit = 10
        if raw_limit:
            try:
                top_limit = int(raw_limit)
            except (TypeError, ValueError):
                raise ValidationError({
                    'limit': ['Limit must be a positive integer.']
                })
            if top_limit <= 0 or top_limit > 100:
                raise ValidationError({
                    'limit': ['Limit must be between 1 and 100.']
                })

        data = get_products_report(top_limit=top_limit)
        return Response(
            {
                'message': 'Products report retrieved successfully.',
                'report': data,
            },
            status=status.HTTP_200_OK,
        )
