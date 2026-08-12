"""
Comprehensive test suite for the Mini Wallet API.

Tests cover:
  1.  User registration
  2.  Login / JWT token generation
  3.  JWT authentication enforcement
  4.  Wallet auto-creation on registration
  5.  Deposit
  6.  Withdrawal
  7.  Insufficient balance
  8.  Negative / zero amount validation
  9.  Transaction history (pagination)
  10. Transaction detail
  11. Transaction ownership / IDOR security
  12. Multiple transactions update balance correctly
  13. User cannot access another user's wallet

Run with:
    python manage.py test wallet
"""
from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Wallet, Transaction


# ─── Helpers ──────────────────────────────────────────────────────────────────

def create_user(username='testuser', email='test@example.com', password='Test@123'):
    """Create a user (wallet is auto-created via signal)."""
    user = User.objects.create_user(
        username=username, email=email, password=password
    )
    return user


def get_tokens(user):
    """Return JWT access + refresh tokens for a user."""
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }


def auth_header(user):
    """Return Authorization header dict for a user."""
    tokens = get_tokens(user)
    return {'HTTP_AUTHORIZATION': f"Bearer {tokens['access']}"}


# ─── 1. Registration Tests ────────────────────────────────────────────────────

class UserRegistrationTest(APITestCase):

    def setUp(self):
        self.url = reverse('register')

    def test_successful_registration(self):
        data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'StrongPass@1',
        }
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('message', response.data)
        self.assertIn('user', response.data)
        self.assertEqual(response.data['user']['username'], 'newuser')
        # Password must NOT appear in response
        self.assertNotIn('password', response.data['user'])

    def test_duplicate_username_rejected(self):
        create_user(username='existinguser', email='e1@example.com')
        data = {
            'username': 'existinguser',
            'email': 'different@example.com',
            'password': 'StrongPass@1',
        }
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_email_rejected(self):
        create_user(username='user1', email='same@example.com')
        data = {
            'username': 'user2',
            'email': 'same@example.com',
            'password': 'StrongPass@1',
        }
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_email_format_rejected(self):
        data = {
            'username': 'user3',
            'email': 'not-an-email',
            'password': 'StrongPass@1',
        }
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_fields_rejected(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_weak_password_rejected(self):
        data = {
            'username': 'weakuser',
            'email': 'weak@example.com',
            'password': '123',
        }
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# ─── 2. Login / JWT Tests ─────────────────────────────────────────────────────

class LoginTest(APITestCase):

    def setUp(self):
        self.url = reverse('login')
        self.user = create_user()

    def test_successful_login_returns_tokens(self):
        response = self.client.post(
            self.url,
            {'username': 'testuser', 'password': 'Test@123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_wrong_password_rejected(self):
        response = self.client.post(
            self.url,
            {'username': 'testuser', 'password': 'wrongpassword'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_nonexistent_user_rejected(self):
        response = self.client.post(
            self.url,
            {'username': 'nobody', 'password': 'Test@123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ─── 3. JWT Authentication Enforcement ───────────────────────────────────────

class AuthenticationEnforcementTest(APITestCase):

    def test_wallet_balance_requires_auth(self):
        response = self.client.get(reverse('wallet-balance'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deposit_requires_auth(self):
        response = self.client.post(reverse('wallet-deposit'), {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_withdraw_requires_auth(self):
        response = self.client.post(reverse('wallet-withdraw'), {})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_transaction_list_requires_auth(self):
        response = self.client.get(reverse('transaction-list'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# ─── 4. Wallet Auto-Creation ──────────────────────────────────────────────────

class WalletAutoCreationTest(APITestCase):

    def test_wallet_created_on_registration(self):
        url = reverse('register')
        self.client.post(
            url,
            {
                'username': 'walletuser',
                'email': 'wallet@example.com',
                'password': 'StrongPass@1',
            },
            format='json',
        )
        user = User.objects.get(username='walletuser')
        self.assertTrue(hasattr(user, 'wallet'))
        self.assertEqual(user.wallet.balance, Decimal('0.00'))


# ─── 5. Deposit Tests ─────────────────────────────────────────────────────────

class DepositTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.url = reverse('wallet-deposit')
        self.headers = auth_header(self.user)

    def test_successful_deposit(self):
        response = self.client.post(
            self.url,
            {'amount': '500.00', 'description': 'Test deposit'},
            format='json',
            **self.headers,
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('current_balance', response.data)
        self.assertEqual(response.data['current_balance'], '500.00')

    def test_deposit_creates_transaction_record(self):
        self.client.post(
            self.url,
            {'amount': '200.00'},
            format='json',
            **self.headers,
        )
        self.assertEqual(
            Transaction.objects.filter(
                wallet__user=self.user,
                transaction_type=Transaction.DEPOSIT,
            ).count(),
            1,
        )

    def test_deposit_updates_wallet_balance(self):
        self.client.post(self.url, {'amount': '300.00'}, format='json', **self.headers)
        self.client.post(self.url, {'amount': '700.00'}, format='json', **self.headers)
        wallet = Wallet.objects.get(user=self.user)
        self.assertEqual(wallet.balance, Decimal('1000.00'))

    def test_deposit_zero_amount_rejected(self):
        response = self.client.post(
            self.url, {'amount': '0.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deposit_negative_amount_rejected(self):
        response = self.client.post(
            self.url, {'amount': '-100.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deposit_missing_amount_rejected(self):
        response = self.client.post(self.url, {}, format='json', **self.headers)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_deposit_without_description_succeeds(self):
        response = self.client.post(
            self.url, {'amount': '100.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


# ─── 6 & 7. Withdrawal Tests ──────────────────────────────────────────────────

class WithdrawTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.url = reverse('wallet-withdraw')
        self.deposit_url = reverse('wallet-deposit')
        self.headers = auth_header(self.user)
        # Fund wallet first
        self.client.post(
            self.deposit_url,
            {'amount': '1000.00'},
            format='json',
            **self.headers,
        )

    def test_successful_withdrawal(self):
        response = self.client.post(
            self.url,
            {'amount': '300.00', 'description': 'ATM withdrawal'},
            format='json',
            **self.headers,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['current_balance'], '700.00')

    def test_withdrawal_creates_transaction_record(self):
        self.client.post(
            self.url, {'amount': '100.00'}, format='json', **self.headers
        )
        self.assertEqual(
            Transaction.objects.filter(
                wallet__user=self.user,
                transaction_type=Transaction.WITHDRAW,
            ).count(),
            1,
        )

    def test_insufficient_balance_returns_400(self):
        response = self.client.post(
            self.url,
            {'amount': '9999.00'},
            format='json',
            **self.headers,
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
        self.assertEqual(response.data['error'], 'Insufficient wallet balance')

    def test_withdraw_zero_amount_rejected(self):
        response = self.client.post(
            self.url, {'amount': '0.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_withdraw_negative_amount_rejected(self):
        response = self.client.post(
            self.url, {'amount': '-50.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_withdraw_exact_balance_succeeds(self):
        response = self.client.post(
            self.url, {'amount': '1000.00'}, format='json', **self.headers
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['current_balance'], '0.00')

    def test_balance_cannot_go_negative(self):
        """Even exact balance withdrawal leaves 0.00, not negative."""
        self.client.post(
            self.url, {'amount': '1000.00'}, format='json', **self.headers
        )
        wallet = Wallet.objects.get(user=self.user)
        self.assertGreaterEqual(wallet.balance, Decimal('0.00'))


# ─── 8. Wallet Balance API ────────────────────────────────────────────────────

class WalletBalanceTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.url = reverse('wallet-balance')
        self.headers = auth_header(self.user)

    def test_initial_balance_is_zero(self):
        response = self.client.get(self.url, **self.headers)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['balance'], '0.00')

    def test_balance_reflects_deposits(self):
        self.client.post(
            reverse('wallet-deposit'),
            {'amount': '250.00'},
            format='json',
            **self.headers,
        )
        response = self.client.get(self.url, **self.headers)
        self.assertEqual(response.data['balance'], '250.00')

    def test_balance_shows_correct_username(self):
        response = self.client.get(self.url, **self.headers)
        self.assertEqual(response.data['user'], 'testuser')


# ─── 9. Transaction History Tests ─────────────────────────────────────────────

class TransactionListTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.url = reverse('transaction-list')
        self.headers = auth_header(self.user)
        # Create several transactions
        deposit_url = reverse('wallet-deposit')
        withdraw_url = reverse('wallet-withdraw')
        self.client.post(deposit_url, {'amount': '1000.00'}, format='json', **self.headers)
        self.client.post(deposit_url, {'amount': '500.00'}, format='json', **self.headers)
        self.client.post(withdraw_url, {'amount': '200.00'}, format='json', **self.headers)

    def test_returns_only_own_transactions(self):
        response = self.client.get(self.url, **self.headers)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 3)

    def test_transactions_ordered_newest_first(self):
        response = self.client.get(self.url, **self.headers)
        dates = [t['created_at'] for t in response.data['results']]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_transaction_fields_present(self):
        response = self.client.get(self.url, **self.headers)
        txn = response.data['results'][0]
        self.assertIn('id', txn)
        self.assertIn('type', txn)
        self.assertIn('amount', txn)
        self.assertIn('balance_after_transaction', txn)
        self.assertIn('description', txn)
        self.assertIn('created_at', txn)

    def test_pagination_present(self):
        response = self.client.get(self.url, **self.headers)
        self.assertIn('count', response.data)
        self.assertIn('results', response.data)


# ─── 10. Transaction Detail Tests ─────────────────────────────────────────────

class TransactionDetailTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.headers = auth_header(self.user)
        # Create a deposit
        deposit_resp = self.client.post(
            reverse('wallet-deposit'),
            {'amount': '500.00', 'description': 'My deposit'},
            format='json',
            **self.headers,
        )
        self.txn_id = deposit_resp.data['transaction']['id']

    def test_owner_can_view_transaction(self):
        url = reverse('transaction-detail', kwargs={'pk': self.txn_id})
        response = self.client.get(url, **self.headers)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['amount'], '500.00')

    def test_nonexistent_transaction_returns_404(self):
        url = reverse('transaction-detail', kwargs={'pk': 99999})
        response = self.client.get(url, **self.headers)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ─── 11. Transaction Ownership / IDOR Security ────────────────────────────────

class TransactionOwnershipTest(APITestCase):

    def setUp(self):
        self.user1 = create_user(username='user1', email='u1@example.com')
        self.user2 = create_user(username='user2', email='u2@example.com')
        self.headers1 = auth_header(self.user1)
        self.headers2 = auth_header(self.user2)

        # user1 makes a deposit — store the transaction id
        resp = self.client.post(
            reverse('wallet-deposit'),
            {'amount': '800.00'},
            format='json',
            **self.headers1,
        )
        self.user1_txn_id = resp.data['transaction']['id']

    def test_user2_cannot_access_user1_transaction(self):
        """IDOR: user2 tries to access user1's transaction by ID."""
        url = reverse('transaction-detail', kwargs={'pk': self.user1_txn_id})
        response = self.client.get(url, **self.headers2)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user2_transaction_list_excludes_user1_transactions(self):
        response = self.client.get(reverse('transaction-list'), **self.headers2)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # user2 has no transactions
        self.assertEqual(response.data['count'], 0)

    def test_users_cannot_share_wallet(self):
        """Each user has their own wallet, independent balance."""
        # Deposit to user1 wallet
        self.client.post(
            reverse('wallet-deposit'),
            {'amount': '500.00'},
            format='json',
            **self.headers1,
        )
        # user2 balance is still 0
        resp = self.client.get(reverse('wallet-balance'), **self.headers2)
        self.assertEqual(resp.data['balance'], '0.00')


# ─── 12. Multiple Transactions Balance Consistency ────────────────────────────

class BalanceConsistencyTest(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.headers = auth_header(self.user)

    def test_multiple_operations_update_balance_correctly(self):
        deposit_url = reverse('wallet-deposit')
        withdraw_url = reverse('wallet-withdraw')
        balance_url = reverse('wallet-balance')

        # Start with 0
        self.client.post(deposit_url, {'amount': '1000.00'}, format='json', **self.headers)
        self.client.post(deposit_url, {'amount': '500.00'}, format='json', **self.headers)
        self.client.post(withdraw_url, {'amount': '300.00'}, format='json', **self.headers)
        self.client.post(deposit_url, {'amount': '200.00'}, format='json', **self.headers)
        self.client.post(withdraw_url, {'amount': '100.00'}, format='json', **self.headers)

        # Expected: 1000 + 500 - 300 + 200 - 100 = 1300
        resp = self.client.get(balance_url, **self.headers)
        self.assertEqual(resp.data['balance'], '1300.00')

    def test_balance_after_transaction_stored_correctly(self):
        deposit_url = reverse('wallet-deposit')
        self.client.post(deposit_url, {'amount': '400.00'}, format='json', **self.headers)
        self.client.post(deposit_url, {'amount': '600.00'}, format='json', **self.headers)

        txns = Transaction.objects.filter(
            wallet__user=self.user
        ).order_by('created_at')

        self.assertEqual(txns[0].balance_after_transaction, Decimal('400.00'))
        self.assertEqual(txns[1].balance_after_transaction, Decimal('1000.00'))
