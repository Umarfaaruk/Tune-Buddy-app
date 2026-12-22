"""Small client for the Dify chat API.

Replies are requested in streaming mode: Dify recommends it, it works for every
app type (Agent apps reject blocking mode), and long answers are not cut off.
"""

import json
from collections.abc import Iterator

import requests

CHAT_PATH = "/chat-messages"
# (connect, read) in seconds. The read limit applies to the gap between chunks.
TIMEOUT = (10, 90)


class DifyError(Exception):
    """A Dify failure with a message that is safe to show to the user."""


class DifyClient:
    def __init__(self, api_key: str, api_url: str):
        url = api_url.strip().rstrip("/")
        # Accept both the base URL and the full chat-messages URL.
        self.url = url if url.endswith(CHAT_PATH) else url + CHAT_PATH
        self.headers = {"Authorization": f"Bearer {api_key.strip()}"}

    def ask(self, query: str, user: str, conversation_id: str = "") -> "Reply":
        """Send a message. Pass the previous conversation_id to keep context."""
        response = self._post(query, user, conversation_id)
        if response.status_code == 404 and conversation_id:
            # The conversation was deleted on Dify's side, so start a new one.
            response.close()
            response = self._post(query, user, "")
        if not response.ok:
            status = response.status_code
            response.close()
            raise DifyError(_message_for_status(status))
        return Reply(response)

    def _post(self, query: str, user: str, conversation_id: str) -> requests.Response:
        payload = {
            "inputs": {},
            "query": query,
            "user": user,
            "conversation_id": conversation_id,
            "response_mode": "streaming",
        }
        try:
            return requests.post(
                self.url,
                headers=self.headers,
                json=payload,
                stream=True,
                timeout=TIMEOUT,
            )
        except requests.RequestException as exc:
            raise DifyError("Could not reach the music service. Please try again.") from exc


class Reply:
    """Iterate over it for text chunks, then read conversation_id."""

    def __init__(self, response: requests.Response):
        self._response = response
        self.conversation_id = ""

    def __iter__(self) -> Iterator[str]:
        received_text = False
        finished = False
        try:
            with self._response:
                for event in _events(self._response):
                    self.conversation_id = event.get("conversation_id") or self.conversation_id
                    kind = event.get("event")
                    if kind in ("message", "agent_message"):
                        if text := event.get("answer"):
                            received_text = True
                            yield text
                    elif kind == "error":
                        raise DifyError("The music service hit an error. Please try again.")
                    elif kind == "message_end":
                        finished = True
        except requests.RequestException as exc:
            raise DifyError("The connection dropped before the reply finished.") from exc
        if not finished:
            raise DifyError("The connection dropped before the reply finished.")
        if not received_text:
            raise DifyError("The music service sent an empty reply. Please try again.")


def _events(response: requests.Response) -> Iterator[dict]:
    for line in response.iter_lines():
        if not line.startswith(b"data:"):
            continue  # blank separators and keep-alive pings
        try:
            event = json.loads(line[len(b"data:") :])
        except ValueError:
            continue
        if isinstance(event, dict):
            yield event


def _message_for_status(status: int) -> str:
    if status == 401:
        return "Dify rejected the API key. Check DIFY_API_KEY in the app secrets."
    if status == 404:
        return "Dify endpoint not found. Check DIFY_API_URL in the app secrets."
    if status == 429:
        return "Too many requests right now. Please wait a moment and try again."
    return f"The music service returned an error (HTTP {status}). Please try again."
