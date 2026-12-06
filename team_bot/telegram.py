"""Telegram HTTPS client. Tokens never appear in log messages."""
import httpx


class TelegramError(Exception):
    def __init__(self, code, description="", retry_after=0):
        self.code = code
        self.description = description.lower()
        self.retry_after = retry_after
        super().__init__(f"Telegram API: {code}")


class Telegram:
    def __init__(self, token, transport=None):
        self.client = httpx.Client(base_url=f"https://api.telegram.org/bot{token}/", transport=transport,
                                   timeout=httpx.Timeout(20, connect=7))

    def close(self):
        self.client.close()

    def call(self, method, payload, document=None):
        try:
            if document is None:
                response = self.client.post(method, json=payload)
            else:
                filename, data = document
                mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                response = self.client.post(method, data=payload, files={"document": (filename, data, mime)})
        except httpx.RequestError:
            raise TelegramError(0) from None
        try:
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError()
        except ValueError:
            raise TelegramError(response.status_code if response.is_error else 502) from None
        if not body.get("ok"):
            raise TelegramError(body.get("error_code", response.status_code), body.get("description", ""),
                                body.get("parameters", {}).get("retry_after", 0))
        return body["result"]
