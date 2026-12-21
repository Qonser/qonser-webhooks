"""
Minimal zero-dependency Qonser webhook receiver in Python 3.

Usage:
    QONSER_WEBHOOK_SECRET="your_secret" python3 examples/python_webhook_receiver.py
"""

import hashlib
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = os.environ.get("QONSER_WEBHOOK_SECRET", "")
PORT = int(os.environ.get("PORT", "8080"))
MAX_AGE_SECONDS = 300

# In production, store processed delivery IDs in Redis or a database.
PROCESSED_DELIVERIES: set[str] = set()


def verify_signature(secret: str, timestamp: str, raw_body: bytes, signature: str) -> bool:
    if not secret or not timestamp or not signature:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > MAX_AGE_SECONDS:
        return False

    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        timestamp.encode("utf-8") + b"." + raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)

        event_type = self.headers.get("X-Console-Event", "")
        delivery_id = self.headers.get("X-Console-Delivery", "")
        timestamp = self.headers.get("X-Console-Timestamp", "")
        signature = self.headers.get("X-Console-Signature", "")

        # Skip signature verification only if SECRET is unset (e.g. during initial ping test).
        if SECRET and not verify_signature(SECRET, timestamp, raw_body, signature):
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b"invalid signature")
            return

        if delivery_id and delivery_id in PROCESSED_DELIVERIES:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"duplicate ignored")
            return

        payload = json.loads(raw_body.decode("utf-8"))

        if event_type == "ping":
            print("[qonser] received ping")
        elif event_type == "card.changed":
            changes = payload.get("changes", [])
            non_api_changes = [c for c in changes if c.get("actor") != "api"]
            if non_api_changes:
                card = payload.get("card") or {}
                print(f"[qonser] card {card.get('id')} changed: {non_api_changes}")
        elif event_type == "chat.needs_owner":
            print(f"[qonser] chat needs owner: reason={payload.get('reason')}")
        else:
            print(f"[qonser] event={event_type} id={delivery_id}")

        if delivery_id:
            PROCESSED_DELIVERIES.add(delivery_id)

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", PORT), WebhookHandler)
    print(f"Listening for Qonser webhooks on http://0.0.0.0:{PORT}")
    server.serve_forever()
