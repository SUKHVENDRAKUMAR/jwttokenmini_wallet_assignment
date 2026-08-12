"""
Views for the wallet app.

Public endpoints  : register, login
Protected endpoints: wallet balance, deposit, withdraw,
                     transaction list, transaction detail
"""
from decimal import Decimal

from django.db import transaction as db_transaction
from django.contrib.auth.models import User

from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import APIView

from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Wallet, Transaction
from .serializers import (
    UserRegisterSerializer,
    UserPublicSerializer,
    WalletSerializer,
    TransactionSerializer,
    DepositSerializer,
    WithdrawSerializer,
)


# ─── Pagination ───────────────────────────────────────────────────────────────

class TransactionPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


# ─── Auth Views ───────────────────────────────────────────────────────────────

class RegisterView(APIView):
    """
    POST /api/register/
    Open endpoint — creates a user and auto-creates a linked Wallet.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = UserRegisterSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.save()

        # Auto-create Wallet (also done via signal as backup)
        Wallet.objects.get_or_create(user=user)

        return Response(
            {
                "message": "User registered successfully",
                "user": UserPublicSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """
    POST /api/login/
    Returns access + refresh JWT tokens.
    Inherits from SimpleJWT's TokenObtainPairView — no extra code required.
    """
    permission_classes = [AllowAny]


# ─── Wallet Views ─────────────────────────────────────────────────────────────

class WalletBalanceView(APIView):
    """
    GET /api/wallet/
    Returns the authenticated user's wallet balance.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            wallet = request.user.wallet
        except Wallet.DoesNotExist:
            return Response(
                {"error": "Wallet not found. Please contact support."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = WalletSerializer(wallet)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DepositView(APIView):
    """
    POST /api/wallet/deposit/
    Atomically adds money to the authenticated user's wallet
    and records a DEPOSIT transaction.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DepositSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        amount = serializer.validated_data['amount']
        description = serializer.validated_data.get('description', '')

        try:
            with db_transaction.atomic():
                # Lock the wallet row to prevent race conditions
                wallet = (
                    Wallet.objects.select_for_update()
                    .get(user=request.user)
                )
                wallet.balance += amount
                wallet.save()

                txn = Transaction.objects.create(
                    wallet=wallet,
                    transaction_type=Transaction.DEPOSIT,
                    amount=amount,
                    balance_after_transaction=wallet.balance,
                    description=description,
                )
        except Wallet.DoesNotExist:
            return Response(
                {"error": "Wallet not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "message": "Money deposited successfully",
                "transaction": {
                    "id": txn.id,
                    "type": txn.transaction_type,
                    "amount": str(txn.amount),
                    "balance_after_transaction": str(txn.balance_after_transaction),
                    "description": txn.description,
                },
                "current_balance": str(wallet.balance),
            },
            status=status.HTTP_201_CREATED,
        )


class WithdrawView(APIView):
    """
    POST /api/wallet/withdraw/
    Atomically deducts money from the authenticated user's wallet
    and records a WITHDRAW transaction.
    Returns HTTP 400 if balance would go negative.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = WithdrawSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        amount = serializer.validated_data['amount']
        description = serializer.validated_data.get('description', '')

        try:
            with db_transaction.atomic():
                wallet = (
                    Wallet.objects.select_for_update()
                    .get(user=request.user)
                )

                if wallet.balance < amount:
                    return Response(
                        {"error": "Insufficient wallet balance"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                wallet.balance -= amount
                wallet.save()

                txn = Transaction.objects.create(
                    wallet=wallet,
                    transaction_type=Transaction.WITHDRAW,
                    amount=amount,
                    balance_after_transaction=wallet.balance,
                    description=description,
                )
        except Wallet.DoesNotExist:
            return Response(
                {"error": "Wallet not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "message": "Money withdrawn successfully",
                "transaction": {
                    "id": txn.id,
                    "type": txn.transaction_type,
                    "amount": str(txn.amount),
                    "balance_after_transaction": str(txn.balance_after_transaction),
                    "description": txn.description,
                },
                "current_balance": str(wallet.balance),
            },
            status=status.HTTP_200_OK,
        )


# ─── Transaction Views ────────────────────────────────────────────────────────

class TransactionListView(APIView):
    """
    GET /api/wallet/transactions/
    Returns paginated list of transactions belonging to the authenticated user.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            wallet = request.user.wallet
        except Wallet.DoesNotExist:
            return Response(
                {"error": "Wallet not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        transactions = Transaction.objects.filter(wallet=wallet).order_by('-created_at')

        paginator = TransactionPagination()
        page = paginator.paginate_queryset(transactions, request)
        serializer = TransactionSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class TransactionDetailView(APIView):
    """
    GET /api/wallet/transactions/<id>/
    Returns a single transaction — only if it belongs to the authenticated user.
    Returns 404 if transaction doesn't exist OR belongs to a different user.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            wallet = request.user.wallet
        except Wallet.DoesNotExist:
            return Response(
                {"error": "Wallet not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Scoped to the user's own wallet — prevents IDOR attacks
        try:
            txn = Transaction.objects.get(pk=pk, wallet=wallet)
        except Transaction.DoesNotExist:
            return Response(
                {"error": "Transaction not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TransactionSerializer(txn)
        return Response(serializer.data, status=status.HTTP_200_OK)
