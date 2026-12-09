"""Runtime settings, read from the environment."""

import os

HOST = os.environ.get("SHOP_HOST", "127.0.0.1")
PORT = int(os.environ.get("SHOP_PORT", "8080"))
CATALOG_PATH = os.environ.get("SHOP_CATALOG", "catalog.json")
TAX_RATE = float(os.environ.get("SHOP_TAX_RATE", "0.19"))
