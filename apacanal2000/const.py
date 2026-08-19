"""Constante pentru Apa Canal 2000."""
from datetime import timedelta

DOMAIN = "apacanal2000"
BASE_URL = "https://apacanal2000.ro"  # Ajuștează dacă domeniul diferă

CONF_USERNAME = "username"
CONF_PASSWORD = "password"

DEFAULT_SCAN_INTERVAL = timedelta(hours=12)