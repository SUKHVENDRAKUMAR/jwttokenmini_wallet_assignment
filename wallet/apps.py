"""
Apps configuration for the wallet app.
Registers a post_save signal to auto-create a Wallet for every new User.
"""
from django.apps import AppConfig


class WalletConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'wallet'

    def ready(self):
        # Import signals so they are connected when Django starts
        import wallet.signals  # noqa: F401
