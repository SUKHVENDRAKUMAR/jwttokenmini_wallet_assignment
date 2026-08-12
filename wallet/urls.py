"""
URL configuration for the wallet app.
"""
from django.urls import path
from .views import (
    RegisterView,
    LoginView,
    WalletBalanceView,
    DepositView,
    WithdrawView,
    TransactionListView,
    TransactionDetailView,
)

urlpatterns = [
    # ── Auth ──────────────────────────────────────────────────────────────────
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),

    # ── Wallet ────────────────────────────────────────────────────────────────
    path('wallet/', WalletBalanceView.as_view(), name='wallet-balance'),
    path('wallet/deposit/', DepositView.as_view(), name='wallet-deposit'),
    path('wallet/withdraw/', WithdrawView.as_view(), name='wallet-withdraw'),

    # ── Transactions ──────────────────────────────────────────────────────────
    path('wallet/transactions/', TransactionListView.as_view(), name='transaction-list'),
    path('wallet/transactions/<int:pk>/', TransactionDetailView.as_view(), name='transaction-detail'),
]
