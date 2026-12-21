"""Telephony adapters. Mock by default; Twilio is a configuration swap."""

import base64
import json
import os
import urllib.parse
import urllib.request


class TelephonyAdapter:
    def send_message(self, to: str, body: str) -> dict:
        raise NotImplementedError


class MockTelephony(TelephonyAdapter):
    def __init__(self):
        self.sent = []

    def send_message(self, to: str, body: str) -> dict:
        message = {
            "to": to,
            "body": body,
            "sid": "mock-" + str(len(self.sent)),
        }
        self.sent.append(message)
        return message


class TwilioAdapter(TelephonyAdapter):
    def __init__(
        self,
        account_sid: str,
        auth_token: str,
        from_number: str,
    ):
        self._sid = account_sid
        self._token = auth_token
        self._from = from_number

    def send_message(self, to: str, body: str) -> dict:
        auth = base64.b64encode(
            (self._sid + ":" + self._token).encode()
        ).decode()
        data = urllib.parse.urlencode(
            {"To": to, "From": self._from, "Body": body}
        ).encode()
        request = urllib.request.Request(
            "https://api.twilio.com/2010-04-01/Accounts/%s/Messages.json"
            % self._sid,
            data=data,
            headers={"Authorization": "Basic " + auth},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))


def telephony_from_config(config: dict) -> TelephonyAdapter:
    tel = config.get("telephony", {})
    if tel.get("adapter") == "twilio":
        return TwilioAdapter(
            os.environ.get(tel.get("account_sid_env", ""), ""),
            os.environ.get(tel.get("auth_token_env", ""), ""),
            tel.get("from_number", ""),
        )
    return MockTelephony()
