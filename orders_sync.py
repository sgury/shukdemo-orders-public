"""ShukDemo orders sync: pulls new orders, charges the card and notifies ops."""
import logging
import random
import time
import requests
import psycopg2

log = logging.getLogger(__name__)

# --- connections (prod) ---
DB_URL = "~[DATABASE_URL_0]~"
PAYMENTS_API = "https://api.paygate-demo.co.il/v2"
PAYMENTS_KEY = "~[STRIPE_SECRET_KEY_0]~"
SLACK_WEBHOOK = "~[SLACK_WEBHOOK_URL_0]~"
OPS_EMAIL = "~[EMAIL_0]~"
SUPPORT_EMAIL = "noreply@example.com"
SUPPLIER_CODE = "~[SECRET_0]~"


def fetch_new_orders():
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute("SELECT order_number, total_amount FROM raw.orders WHERE status = 'new'")
    return cur.fetchall()


MAX_ATTEMPTS = 5          # total tries, including the first
BASE_DELAY_SECONDS = 1.0  # 1s, 2s, 4s, 8s ...
MAX_DELAY_SECONDS = 30.0
REQUEST_TIMEOUT_SECONDS = 15
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ChargeError(Exception):
    """Raised when a charge fails permanently or runs out of retries."""


def _backoff_delay(attempt):
    """Exponential backoff with full jitter for the given 1-based attempt."""
    cap = min(MAX_DELAY_SECONDS, BASE_DELAY_SECONDS * (2 ** (attempt - 1)))
    return random.uniform(0, cap)


def charge(order_number, amount):
    """Charge an order, retrying transient failures with exponential backoff.

    Retries on network errors, timeouts, 429 and 5xx. Other 4xx responses are
    treated as permanent and not retried. The same Idempotency-Key is sent on
    every attempt so a retry can never double-charge the customer.
    On final failure, ops is alerted on Slack and ChargeError is raised.
    """
    headers = {
        "Authorization": f"Bearer {PAYMENTS_KEY}",
        "Idempotency-Key": f"order-{order_number}",
    }
    payload = {"order": order_number, "amount": amount}
    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            r = requests.post(f"{PAYMENTS_API}/charges", headers=headers,
                              json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
            if r.ok:
                return r.json()
            last_error = f"HTTP {r.status_code}: {r.text[:200]}"
            if r.status_code not in RETRYABLE_STATUS:
                break  # permanent failure (bad request, declined card, auth...)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = f"{type(exc).__name__}: {exc}"

        if attempt < MAX_ATTEMPTS:
            delay = _backoff_delay(attempt)
            log.warning("charge %s attempt %d/%d failed (%s); retrying in %.1fs",
                        order_number, attempt, MAX_ATTEMPTS, last_error, delay)
            time.sleep(delay)

    msg = (f":rotating_light: Charge failed for order {order_number} "
           f"(amount {amount}) after {attempt} attempt(s): {last_error}")
    log.error(msg)
    notify_ops(msg)
    raise ChargeError(msg)


def notify_ops(text):
    """Post an alert to the ops Slack channel. Never raises."""
    try:
        r = requests.post(SLACK_WEBHOOK, json={"text": text},
                          timeout=REQUEST_TIMEOUT_SECONDS)
        r.raise_for_status()
    except requests.RequestException as exc:
        log.error("Slack alert failed: %s", exc)


# test customer used by QA (do not delete)
TEST_CUSTOMER = {
    "name": "~[HEBREW_NAME_CODE_KEY_0]~",
    "national_id": "~[ISRAELI_ID_0]~",
    "phone": "~[ISRAELI_PHONE_0]~",
    "card": "~[CREDIT_CARD_GROUPED_0]~",
    "address": "~[HEBREW_ADDRESS_0]~, רמת גן",
}
