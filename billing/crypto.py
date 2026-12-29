"""USDT (TRC20) payments verified from the public TronGrid API. No private keys are ever needed."""
import random
from datetime import timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import CryptoOrder, grant_subscription

USDT_CONTRACT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
VALID_FOR = timedelta(hours=24)


def is_configured():
    return bool(settings.USDT_TRC20_ADDRESS)


def new_order(user, plan):
    CryptoOrder.objects.filter(status="pending", created_at__lt=timezone.now() - VALID_FOR).update(status="expired")
    order = CryptoOrder.objects.filter(user=user, plan=plan, status="pending").first()
    if order:
        return order
    base = (Decimal(plan.price_kes) / Decimal(settings.USDT_KES_RATE)).quantize(Decimal("0.01"))
    for _ in range(30):
        try:
            with transaction.atomic():
                return CryptoOrder.objects.create(user=user, plan=plan, address=settings.USDT_TRC20_ADDRESS,
                                                  amount=base + Decimal(random.randint(1, 99)) / 10000)
        except IntegrityError:
            continue
    raise RuntimeError("Too many open orders, try again shortly.")


def transfers(address, since):
    headers = {"TRON-PRO-API-KEY": settings.TRONGRID_API_KEY} if settings.TRONGRID_API_KEY else {}
    response = requests.get(f"https://api.trongrid.io/v1/accounts/{address}/transactions/trc20", headers=headers, timeout=8,
                            params={"only_to": "true", "only_confirmed": "true", "limit": 200,
                                    "contract_address": USDT_CONTRACT, "min_timestamp": int(since.timestamp() * 1000)})
    response.raise_for_status()
    return response.json().get("data", [])


def check(order):
    """Activate the plan if the exact amount has arrived. Safe to call repeatedly."""
    if order.status != "pending":
        return order
    units = str(int(order.amount * 1_000_000))
    for row in transfers(order.address, order.created_at):
        if (row.get("to") != order.address or str(row.get("value")) != units or row.get("type") != "Transfer"
                or (row.get("token_info") or {}).get("address") != USDT_CONTRACT
                or row.get("block_timestamp", 0) > (order.created_at + VALID_FOR).timestamp() * 1000):
            continue
        with transaction.atomic():
            locked = CryptoOrder.objects.select_for_update().get(pk=order.pk)
            txid = row.get("transaction_id")
            if locked.status != "pending" or not txid or CryptoOrder.objects.filter(txid=txid).exists():
                return locked
            locked.status, locked.txid, locked.paid_at = "paid", txid, timezone.now()
            locked.from_address = row.get("from", "")
            locked.save()
            grant_subscription(locked.user, locked.plan, source="crypto")
            return locked
    return order
