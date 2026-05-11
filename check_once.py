import os
import smtplib
import requests
from email.mime.text import MIMEText

API_URL = "https://experts.afterquery.com/api/projects/rewrite/tasks/available"
FIREBASE_REFRESH_URL = "https://securetoken.googleapis.com/v1/token"

FIREBASE_API_KEY = os.environ["FIREBASE_API_KEY"]
FIREBASE_REFRESH_TOKEN = os.environ["FIREBASE_REFRESH_TOKEN"]
GMAIL_ADDRESS = os.environ["GMAIL_ADDRESS"]
GMAIL_APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]


def get_token() -> str:
    resp = requests.post(
        FIREBASE_REFRESH_URL,
        params={"key": FIREBASE_API_KEY},
        json={"grant_type": "refresh_token", "refresh_token": FIREBASE_REFRESH_TOKEN},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()["id_token"]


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


def main() -> None:
    token = get_token()
    resp = requests.get(
        API_URL,
        headers={"Authorization": f"Bearer {token}"},
        timeout=15,
    )
    resp.raise_for_status()
    count = resp.json().get("availableCount", 0)
    print(f"availableCount = {count}")

    if count > 0:
        send_email(
            subject=f"[AfterQuery] {count} task(s) available NOW!",
            body=(
                f"There are {count} task(s) available on AfterQuery.\n\n"
                f"Go claim them: https://experts.afterquery.com/projects/rewrite\n"
            ),
        )
        print("Email sent!")


if __name__ == "__main__":
    main()
