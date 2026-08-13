"""Клиент T-Kassa (Тинькофф Эквайринг) — минимально необходимый для приёма
одноразовых платежей за курс. Документация: https://developer.tbank.ru/eacq/scenarios/payments/
"""
from __future__ import annotations

import hashlib
from decimal import Decimal
from typing import Any

import requests
from django.conf import settings


class TBankError(Exception):
    pass


class TBankClient:
    def __init__(self) -> None:
        self.terminal_key = settings.TBANK_TERMINAL_KEY
        self.password = settings.TBANK_PASSWORD
        self.api_url = settings.TBANK_API_URL.rstrip("/") + "/"

    def _token(self, params: dict[str, Any]) -> str:
        # По документации Token = SHA-256 от конкатенации значений корневых
        # полей (без вложенных объектов/массивов) вместе с Password, отсортированных
        # по имени. Receipt, DATA и сам Token в вычислении не участвуют.
        flat = {
            k: v for k, v in params.items()
            if not isinstance(v, (dict, list)) and k not in ("Token", "Receipt", "DATA")
        }
        flat["Password"] = self.password
        concat = "".join(_to_str(flat[k]) for k in sorted(flat))
        return hashlib.sha256(concat.encode("utf-8")).hexdigest()

    def init(
        self,
        *,
        order_id: str,
        amount_rub: Decimal,
        description: str,
        notification_url: str,
        success_url: str,
        fail_url: str,
        receipt: dict | None = None,
    ) -> dict:
        if not self.terminal_key or not self.password:
            raise TBankError("TBANK_TERMINAL_KEY / TBANK_PASSWORD не заданы в .env")
        params: dict[str, Any] = {
            "TerminalKey": self.terminal_key,
            "Amount": int((Decimal(amount_rub) * 100).to_integral_value()),
            "OrderId": str(order_id),
            "Description": description[:250],
            "NotificationURL": notification_url,
            "SuccessURL": success_url,
            "FailURL": fail_url,
        }
        params["Token"] = self._token(params)
        if receipt:
            params["Receipt"] = receipt
        try:
            r = requests.post(self.api_url + "Init", json=params, timeout=15)
        except requests.RequestException as e:
            raise TBankError(f"Сеть: {e}") from e
        try:
            data = r.json()
        except ValueError as e:
            raise TBankError(f"Некорректный ответ провайдера ({r.status_code}): {r.text[:200]}") from e
        if not data.get("Success"):
            raise TBankError(
                f"{data.get('ErrorCode')}: {data.get('Message')} — {data.get('Details') or ''}"
            )
        return data

    def verify_notification(self, payload: dict) -> bool:
        received = payload.get("Token", "")
        expected = self._token(payload)
        return bool(received) and received == expected


def _to_str(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _normalize_phone(raw: str) -> str:
    """T-Kassa требует телефон в формате +7XXXXXXXXXX. Оставляем только цифры и +."""
    if not raw:
        return ""
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not digits:
        return ""
    if digits.startswith("8") and len(digits) == 11:
        digits = "7" + digits[1:]
    if not digits.startswith("7"):
        digits = "7" + digits
    return "+" + digits


def build_receipt(order, email: str, phone: str = "") -> dict:
    """Формирует фискальный чек для передачи в Init (54-ФЗ)."""
    amount_kop = int((Decimal(order.amount_rub) * 100).to_integral_value())
    receipt: dict[str, Any] = {
        "Taxation": settings.TBANK_TAXATION,
        "Items": [
            {
                "Name": (order.product.title or "Курс")[:128],
                "Price": amount_kop,
                "Quantity": 1.00,
                "Amount": amount_kop,
                "Tax": settings.TBANK_NDS,
                "PaymentMethod": "full_payment",
                "PaymentObject": "service",
            }
        ],
    }
    if email:
        receipt["Email"] = email
    normalized_phone = _normalize_phone(phone)
    if normalized_phone:
        receipt["Phone"] = normalized_phone
    return receipt
