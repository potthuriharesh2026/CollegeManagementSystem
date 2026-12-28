from __future__ import annotations

import os
import smtplib
import uuid
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Any, ClassVar, Protocol

import httpx


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    """Result from a channel delivery adapter."""

    success: bool
    provider: str
    provider_message_id: str = ""
    response_payload: dict[str, Any] = field(default_factory=dict)
    error: str = ""


class ChannelAdapter(Protocol):
    """Protocol implemented by all notification channel adapters."""

    provider_name: str

    def send(
        self, *, recipient: str, subject: str, body: str, metadata: dict[str, Any]
    ) -> DeliveryResult: ...


class RecordingChannelAdapter:
    """Deterministic adapter for local dev/tests; supports failure injection by recipient."""

    sent_records: ClassVar[list[dict[str, Any]]] = []
    failing_recipients: ClassVar[set[str]] = set()

    def __init__(self, provider_name: str) -> None:
        self.provider_name = provider_name

    @classmethod
    def clear(cls) -> None:
        cls.sent_records.clear()
        cls.failing_recipients.clear()

    def send(
        self, *, recipient: str, subject: str, body: str, metadata: dict[str, Any]
    ) -> DeliveryResult:
        if recipient in self.failing_recipients:
            return DeliveryResult(
                success=False,
                provider=self.provider_name,
                error=f"Simulated delivery failure for {recipient}",
            )
        msg_id = f"{self.provider_name}-{uuid.uuid4().hex[:12]}"
        self.sent_records.append(
            {
                "provider": self.provider_name,
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "metadata": metadata,
                "message_id": msg_id,
            }
        )
        return DeliveryResult(
            success=True,
            provider=self.provider_name,
            provider_message_id=msg_id,
            response_payload={"accepted": True},
        )


class SmtpEmailAdapter:
    """SMTP email delivery adapter configured via standard SMTP_* env vars."""

    provider_name = "smtp-email"

    def send(
        self, *, recipient: str, subject: str, body: str, metadata: dict[str, Any]
    ) -> DeliveryResult:
        host = os.environ.get("SMTP_HOST", "localhost")
        port = int(os.environ.get("SMTP_PORT", "587"))
        username = os.environ.get("SMTP_USER", "")
        password = os.environ.get("SMTP_PASSWORD", "")
        sender = os.environ.get("SMTP_FROM_EMAIL", "noreply@college.edu")
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = recipient
        msg.set_content(body)
        try:
            with smtplib.SMTP(host, port, timeout=10) as client:
                if os.environ.get("SMTP_USE_TLS", "true").lower() == "true":
                    client.starttls()
                if username:
                    client.login(username, password)
                client.send_message(msg)
            msg_id = f"smtp-{uuid.uuid4().hex[:12]}"
            return DeliveryResult(
                success=True,
                provider=self.provider_name,
                provider_message_id=msg_id,
                response_payload={"host": host, "port": port},
            )
        except Exception as exc:
            return DeliveryResult(success=False, provider=self.provider_name, error=str(exc)[:255])


class WebhookChannelAdapter:
    """HTTP webhook delivery adapter for external SMS / WhatsApp / FCM gateways."""

    def __init__(self, provider_name: str, env_var: str, auth_env_var: str = "") -> None:
        self.provider_name = provider_name
        self.env_var = env_var
        self.auth_env_var = auth_env_var

    def send(
        self, *, recipient: str, subject: str, body: str, metadata: dict[str, Any]
    ) -> DeliveryResult:
        import hashlib
        import hmac
        import json

        endpoint = os.environ.get(self.env_var, "").strip()
        if not endpoint:
            return DeliveryResult(
                success=False,
                provider=self.provider_name,
                error=f"{self.env_var} is not configured",
            )
        try:
            payload = {
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "metadata": metadata,
            }
            raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            headers = {"Content-Type": "application/json"}
            auth_token = os.environ.get(self.auth_env_var, "").strip() if self.auth_env_var else ""
            if auth_token:
                headers["Authorization"] = f"Bearer {auth_token}"
            signing_secret = os.environ.get("COMMUNICATION_WEBHOOK_SECRET", "").strip()
            if signing_secret:
                headers["X-Webhook-Signature"] = hmac.new(
                    signing_secret.encode("utf-8"), raw, hashlib.sha256
                ).hexdigest()
            resp = httpx.post(endpoint, content=raw, headers=headers, timeout=10.0)
            resp.raise_for_status()
            return DeliveryResult(
                success=True,
                provider=self.provider_name,
                provider_message_id=f"{self.provider_name}-{uuid.uuid4().hex[:12]}",
                response_payload={"status_code": resp.status_code},
            )
        except Exception as exc:
            return DeliveryResult(success=False, provider=self.provider_name, error=str(exc)[:255])


class InAppLiveAdapter:
    """No-op live adapter because IN_APP notifications are persisted directly in PostgreSQL."""

    provider_name = "in-app-db"

    def send(
        self, *, recipient: str, subject: str, body: str, metadata: dict[str, Any]
    ) -> DeliveryResult:
        return DeliveryResult(
            success=True,
            provider=self.provider_name,
            provider_message_id=f"in-app-{uuid.uuid4().hex[:12]}",
            response_payload={"persisted": True},
        )


_ADAPTERS: dict[str, ChannelAdapter] = {
    "EMAIL": RecordingChannelAdapter("smtp-email"),
    "SMS": RecordingChannelAdapter("sms-gateway"),
    "WHATSAPP": RecordingChannelAdapter("whatsapp-cloud"),
    "PUSH": RecordingChannelAdapter("fcm-push"),
    "IN_APP": RecordingChannelAdapter("in-app"),
}

_LIVE_ADAPTERS: dict[str, ChannelAdapter] = {
    "EMAIL": SmtpEmailAdapter(),
    "SMS": WebhookChannelAdapter("sms-gateway", "SMS_WEBHOOK_URL", "SMS_WEBHOOK_TOKEN"),
    "WHATSAPP": WebhookChannelAdapter(
        "whatsapp-cloud", "WHATSAPP_WEBHOOK_URL", "WHATSAPP_WEBHOOK_TOKEN"
    ),
    "PUSH": WebhookChannelAdapter("fcm-push", "PUSH_WEBHOOK_URL", "PUSH_WEBHOOK_TOKEN"),
    "IN_APP": InAppLiveAdapter(),
}


def get_channel_adapter(channel: str) -> ChannelAdapter:
    mode = os.environ.get("COMMUNICATION_CHANNEL_MODE", "recording").strip().lower()
    if mode == "live":
        return _LIVE_ADAPTERS[channel]
    return _ADAPTERS[channel]
