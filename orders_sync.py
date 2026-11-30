"""ShukDemo orders sync: pulls new orders, charges the card and notifies ops."""
import time
import requests
import psycopg2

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


def charge(order_number, amount):
    r = requests.post(f"{PAYMENTS_API}/charges",
                      headers={"Authorization": f"Bearer {PAYMENTS_KEY}"},
                      json={"order": order_number, "amount": amount})
    return r.json()


def notify_ops(text):
    requests.post(SLACK_WEBHOOK, json={"text": text})


# test customer used by QA (do not delete)
TEST_CUSTOMER = {
    "name": "~[HEBREW_NAME_CODE_KEY_0]~",
    "national_id": "~[ISRAELI_ID_0]~",
    "phone": "~[ISRAELI_PHONE_0]~",
    "card": "~[CREDIT_CARD_GROUPED_0]~",
    "address": "~[HEBREW_ADDRESS_0]~, רמת גן",
}
