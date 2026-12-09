"""Payment capture. Talks to a provider through a thin adapter."""

from app.models import Cart
from app.utils import format_cents


class PaymentError(RuntimeError):
    pass


class Provider:
    def charge(self, amount_cents: int, token: str) -> str:
        raise NotImplementedError


class FakeProvider(Provider):
    def charge(self, amount_cents: int, token: str) -> str:
        if not token:
            raise PaymentError("missing payment token")
        return f"ch_{amount_cents}_{token[:6]}"


def capture(cart: Cart, total_cents: int, token: str, provider: Provider | None = None) -> dict:
    provider = provider or FakeProvider()
    if cart.is_empty():
        raise PaymentError("cart is empty")
    if total_cents <= 0:
        raise PaymentError("amount must be positive")
    reference = provider.charge(total_cents, token)
    return {"reference": reference, "amount": format_cents(total_cents)}
