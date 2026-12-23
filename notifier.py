import os
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()


def send_email(subject, body, user=None, password=None, to=None):
    """寄達標通知。

    金鑰來源優先序：呼叫端當次傳入（使用者瀏覽器 header）> 環境變數（本機 .env）。
    金鑰只在本次呼叫使用，絕不寫入檔案/DB/log，也不印出。
    回傳 True=已寄出，False=未寄出（設定不完整或寄送失敗）。
    """
    user = (user or os.getenv("EMAIL_USER") or "").strip()
    password = (password or os.getenv("EMAIL_PASS") or "").replace(" ", "")
    to = (to or os.getenv("EMAIL_TO") or user).strip()
    if not user or not password or not to:
        return False

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True
    except Exception as e:
        # 只記錯誤類型，不印例外全文，避免任何憑證相關字串進 log
        print("Email 寄送失敗（", type(e).__name__, "）")
        return False
