"""
Admin registration for Wallet and Transaction models.
"""
from django.contrib import admin
from .models import Wallet, Transaction


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'created_at', 'updated_at')
    list_filter = ('created_at',)
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('-created_at',)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'wallet_owner',
        'transaction_type',
        'amount',
        'balance_after_transaction',
        'description',
        'created_at',
    )
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('wallet__user__username', 'description')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)

    def wallet_owner(self, obj):
        return obj.wallet.user.username
    wallet_owner.short_description = 'User'
    wallet_owner.admin_order_field = 'wallet__user__username'
