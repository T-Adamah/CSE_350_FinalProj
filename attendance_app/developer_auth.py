import hashlib
import hmac
import json
import os

from flask import current_app


def configured_admins():
    accounts_json = os.getenv('DEV_ADMIN_ACCOUNTS', '').strip()
    if accounts_json:
        try:
            configured = json.loads(accounts_json)
        except json.JSONDecodeError:
            current_app.logger.error("DEV_ADMIN_ACCOUNTS must contain a JSON email-to-hash object.")
            return {}
        if not isinstance(configured, dict) or not 1 <= len(configured) <= 20:
            current_app.logger.error("DEV_ADMIN_ACCOUNTS must contain between 1 and 20 accounts.")
            return {}
        accounts = {}
        for email, password_hash in configured.items():
            if (not isinstance(email, str) or not isinstance(password_hash, str)
                    or not email.strip() or len(email) > 100 or len(password_hash) > 255):
                current_app.logger.error("A developer account entry has invalid fields.")
                return {}
            normalized_email = email.strip().lower()
            if normalized_email in accounts:
                current_app.logger.error("DEV_ADMIN_ACCOUNTS contains duplicate normalized emails.")
                return {}
            accounts[normalized_email] = password_hash
        return accounts

    email = os.getenv('DEV_ADMIN_EMAIL', '').strip().lower()
    password_hash = os.getenv('DEV_ADMIN_PASSWORD_HASH', '')
    if bool(email) != bool(password_hash):
        current_app.logger.error("Configure both legacy developer credential variables, or neither.")
        return {}
    return {email: password_hash} if email else {}


def developer_credential_fingerprint(email, password_hash):
    secret = current_app.secret_key
    secret_bytes = secret.encode('utf-8') if isinstance(secret, str) else secret
    message = f'{email}:{password_hash}'.encode('utf-8')
    return hmac.new(secret_bytes, message, hashlib.sha256).hexdigest()
