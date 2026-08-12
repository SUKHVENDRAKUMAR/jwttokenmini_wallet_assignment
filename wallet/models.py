"""
Wallet and Transaction models.

- Wallet: one-to-one with User, holds balance as DecimalField
- Transaction: linked to Wallet, supports DEPOSIT and WITHDRAW types
"""
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


class Wallet(models.Model):
    """
    Each user owns exactly one Wallet.
    Balance is stored as a Decimal to avoid floating-point errors.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='wallet'
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Wallet'
        verbose_name_plural = 'Wallets'

    def __str__(self):
        return f"Wallet({self.user.username}) - Balance: {self.balance}"


class Transaction(models.Model):
    """
    Records every financial operation on a Wallet.
    """
    DEPOSIT = 'DEPOSIT'
    WITHDRAW = 'WITHDRAW'

    TRANSACTION_TYPE_CHOICES = [
        (DEPOSIT, 'Deposit'),
        (WITHDRAW, 'Withdraw'),
    ]

    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.CASCADE,
        related_name='transactions'
    )
    transaction_type = models.CharField(
        max_length=10,
        choices=TRANSACTION_TYPE_CHOICES
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    balance_after_transaction = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    description = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Transaction'
        verbose_name_plural = 'Transactions'
        ordering = ['-created_at']   # newest first

    def __str__(self):
        return (
            f"{self.transaction_type} | {self.amount} | "
            f"Wallet: {self.wallet.user.username} | {self.created_at:%Y-%m-%d %H:%M}"
        )
