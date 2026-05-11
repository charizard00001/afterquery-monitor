import os
import time
import smtplib
import requests
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://experts.afterquery.com/api/projects/rewrite/tasks/available"
FIREBASE_REFRESH_URL = "https://securetoken.googleapis.com/v1/token"
POLL_INTERVAL = 120         # seconds between normal checks
COOLDOWN_AFTER_ALERT = 600  # seconds to wait after sending a task alert
TOKEN_REFRESH_INTERVAL = 55 * 60  # refresh token every 55 minutes

FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY")
FIREBASE_REFRESH_TOKEN = os.getenv("FIREBASE_REFRESH_TOKEN")
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

_current_token = None
_token_fetched_at = 0


def refresh_id_token() -> str:
    resp = requests.post(
        FIREBASE_REFRESH_URL,
        params={"key": FIREBASE_API_KEY},
        json={"grant_type": "refresh_token", "refresh_token": FIREBASE_REFRESH_TOKEN},
        timeout=15,
    )
    resp.raise_for_status()
    token = resp.json()["id_token"]
    print("[AUTH] Token refreshed successfully.")
    return token


def get_token() -> str:
    global _current_token, _token_fetched_at
    if _current_token is None or (time.time() - _token_fetched_at) > TOKEN_REFRESH_INTERVAL:
        _current_token = refresh_id_token()
        _token_fetched_at = time.time()
    return _current_token


def send_email(subject: str, body: str) -> None:
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = GMAIL_ADDRESS

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.ehlo()
        server.starttls()
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_ADDRESS, GMAIL_ADDRESS, msg.as_string())
    print(f"[EMAIL SENT] {subject}")


def check_tasks() -> int | None:
    try:
        token = get_token()
    except Exception as e:
        print(f"[ERROR] Could not refresh token: {e}")
        return None

    headers = {"Authorization": f"Bearer {token}"}
    try:
        resp = requests.get(API_URL, headers=headers, timeout=15)
    except requests.RequestException as e:
        print(f"[ERROR] Request failed: {e}")
        return None

    if resp.status_code == 401:
        global _current_token
        _current_token = None  # force refresh next call
        print("[WARN] Got 401, will retry with fresh token next cycle.")
        return None

    if resp.status_code != 200:
        print(f"[WARN] Unexpected status {resp.status_code}")
        return None

    return resp.json().get("availableCount", 0)


def main() -> None:
    print("AfterQuery monitor started. Polling every 2 minutes...")
    while True:
        count = check_tasks()

        if count is None:
            time.sleep(POLL_INTERVAL)
            continue

        print(f"[OK] availableCount = {count}")

        if count > 0:
            send_email(
                subject=f"[AfterQuery] {count} task(s) available NOW!",
                body=(
                    f"There are {count} task(s) available on AfterQuery.\n\n"
                    f"Go claim them: https://experts.afterquery.com/projects/rewrite\n"
                ),
            )
            print(f"[COOLDOWN] Waiting {COOLDOWN_AFTER_ALERT // 60} minutes before next alert...")
            time.sleep(COOLDOWN_AFTER_ALERT)
        else:
            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
