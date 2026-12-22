import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from tune_buddy.dify import DifyClient, DifyError


@pytest.fixture
def dify():
    """A local server that replays queued (status, events) responses."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.requests.append((self.path, body))
            status, events = server.replies.pop(0)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(b"event: ping\n\n")
            for event in events:
                self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.requests, server.replies = [], []
    server.url = f"http://127.0.0.1:{server.server_port}/v1"
    Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def chunk(text, kind="message"):
    return {"event": kind, "answer": text, "conversation_id": "c1"}


END = {"event": "message_end", "conversation_id": "c1"}


@pytest.mark.parametrize("kind", ["message", "agent_message"])
def test_streams_text_and_returns_conversation_id(dify, kind):
    dify.replies = [(200, [chunk("Samaja", kind), chunk("varagamana ♪", kind), END])]
    reply = DifyClient("key", dify.url).ask("melody", "visitor")
    assert "".join(reply) == "Samajavaragamana ♪"
    assert reply.conversation_id == "c1"


@pytest.mark.parametrize("suffix", ["", "/", "/chat-messages", "/chat-messages/"])
def test_accepts_base_or_full_url(dify, suffix):
    dify.replies = [(200, [chunk("ok"), END])]
    list(DifyClient("key", dify.url + suffix).ask("hi", "visitor"))
    assert dify.requests[0][0] == "/v1/chat-messages"


def test_sends_conversation_and_user(dify):
    dify.replies = [(200, [chunk("ok"), END])]
    list(DifyClient("key", dify.url).ask("hi", "visitor", "c1"))
    body = dify.requests[0][1]
    assert (body["conversation_id"], body["user"], body["query"]) == ("c1", "visitor", "hi")


def test_restarts_when_conversation_is_gone(dify):
    dify.replies = [(404, []), (200, [chunk("ok"), END])]
    assert list(DifyClient("key", dify.url).ask("hi", "visitor", "old")) == ["ok"]
    assert [body["conversation_id"] for _, body in dify.requests] == ["old", ""]


@pytest.mark.parametrize(
    "status, text",
    [(401, "API key"), (404, "DIFY_API_URL"), (429, "wait"), (500, "HTTP 500")],
)
def test_http_errors_are_explained(dify, status, text):
    dify.replies = [(status, [])]
    with pytest.raises(DifyError, match=text):
        DifyClient("key", dify.url).ask("hi", "visitor")


@pytest.mark.parametrize(
    "events",
    [[chunk("half")], [END], [chunk("half"), {"event": "error", "message": "internal"}]],
)
def test_broken_streams_raise(dify, events):
    dify.replies = [(200, events)]
    with pytest.raises(DifyError):
        list(DifyClient("key", dify.url).ask("hi", "visitor"))


def test_unreachable_server():
    with pytest.raises(DifyError, match="Could not reach"):
        DifyClient("key", "http://127.0.0.1:1").ask("hi", "visitor")
