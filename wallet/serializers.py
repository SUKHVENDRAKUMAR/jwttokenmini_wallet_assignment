"""
Serializers for the wallet app.

Handles:
- User registration
- Wallet balance display
- Deposit/Withdraw input validation
- Transaction output
"""
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from decimal import Decimal

from .models import Wallet, Transaction


# ─── User Serializers ─────────────────────────────────────────────────────────

class UserRegisterSerializer(serializers.ModelSerializer):
    """
    Validates and creates a new User.
    Password is write-only, hashed via Django's create_user().
    Email field is required and validated for format.
    """
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        validators=[validate_password]
    )
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password']
        read_only_fields = ['id']

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def create(self, validated_data):
        # create_user hashes the password automatically
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
        )
        return user


class UserPublicSerializer(serializers.ModelSerializer):
    """Read-only serializer — never exposes password."""
    class Meta:
        model = User
        fields = ['id', 'username', 'email']


# ─── Wallet Serializers ───────────────────────────────────────────────────────

class WalletSerializer(serializers.ModelSerializer):
    """Returns wallet owner username + balance."""
    user = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Wallet
        fields = ['user', 'balance']


# ─── Transaction Serializers ──────────────────────────────────────────────────

class TransactionSerializer(serializers.ModelSerializer):
    """Serializes a Transaction for list/detail responses."""
    type = serializers.CharField(source='transaction_type', read_only=True)

    class Meta:
        model = Transaction
        fields = [
            'id',
            'type',
            'amount',
            'balance_after_transaction',
            'description',
            'created_at',
        ]
        read_only_fields = fields


class DepositSerializer(serializers.Serializer):
    """
    Validates deposit requests.
    Amount must be a positive Decimal.
    """
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.01')
    )
    description = serializers.CharField(
        max_length=255,
        required=False,
        default='',
        allow_blank=True
    )

    def validate_amount(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value


class WithdrawSerializer(serializers.Serializer):
    """
    Validates withdrawal requests.
    Amount must be a positive Decimal; insufficient-balance check is done in the view.
    """
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('0.01')
    )
    description = serializers.CharField(
        max_length=255,
        required=False,
        default='',
        allow_blank=True
    )

    def validate_amount(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value
