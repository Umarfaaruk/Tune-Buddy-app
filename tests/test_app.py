from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tune_buddy.dify import DifyClient, DifyError
from tune_buddy.history import ChatHistory, make_title

APP = str(Path(__file__).parent.parent / "app.py")


class FakeReply:
    conversation_id = "c1"

    def __iter__(self):
        yield from ["Try ", "Samajavaragamana"]


class FakeHistory:
    """In-memory stand-in for ChatHistory."""

    def __init__(self):
        self.chats = {}

    def list_chats(self, owner):
        return [c for c in self.chats.values() if c["owner"] == owner]

    def load_messages(self, chat_id):
        return self.chats[chat_id]["messages"]

    def save_exchange(self, chat_id, owner, messages, conversation_id):
        self.chats[chat_id] = {
            "id": chat_id,
            "owner": owner,
            "title": make_title(messages[0]["content"]),
            "messages": list(messages),
            "dify_conversation_id": conversation_id,
        }


@pytest.fixture
def asked(monkeypatch):
    calls = []

    def ask(self, query, user, conversation_id=""):
        calls.append((query, user, conversation_id))
        return FakeReply()

    monkeypatch.setattr(DifyClient, "ask", ask)
    return calls


@pytest.fixture
def history(monkeypatch):
    fake = FakeHistory()
    monkeypatch.setattr(ChatHistory, "from_service_account", lambda key: fake)
    return fake


def start(visitor="me", **secrets):
    app = AppTest.from_file(APP, default_timeout=20)
    app.secrets.update({"DIFY_API_KEY": "k", "DIFY_API_URL": "http://dify"} | secrets)
    if visitor:
        app.query_params["visitor"] = visitor
    return app.run()


def test_missing_secrets_show_setup_message():
    app = start(DIFY_API_KEY="", DIFY_API_URL="")
    assert not app.exception
    assert "not set up" in app.error[0].value


def test_new_visitor_gets_an_id_in_the_url():
    assert start(visitor=None).query_params["visitor"]


def test_follow_up_keeps_the_dify_conversation(asked):
    app = start()
    app.chat_input[0].set_value("melody").run()
    app.chat_input[0].set_value("one more").run()
    assert not app.exception
    assert asked == [("melody", "me", ""), ("one more", "me", "c1")]
    assert len(app.chat_message) == 4


def test_suggestion_button_asks(asked):
    app = start()
    next(b for b in app.button if "rainy" in b.label).click().run()
    assert asked[0][0] == "Melody songs for a rainy evening"
    assert not [b for b in app.button if "rainy" in b.label]


def test_failed_request_is_not_kept_as_a_reply(monkeypatch, history):
    def fail(*args):
        raise DifyError("Service is down")

    monkeypatch.setattr(DifyClient, "ask", fail)
    app = start(firestore_key="{}-fail")
    app.chat_input[0].set_value("melody").run()
    assert app.error[0].value == "Service is down"
    assert app.session_state.messages == []
    assert history.chats == {}


def test_chat_can_be_reopened_only_by_its_visitor(asked, history):
    app = start(firestore_key="{}-reopen")
    app.chat_input[0].set_value("melody").run()
    app.button[0].click().run()  # New chat
    assert len(app.chat_message) == 0

    next(b for b in app.button if b.label == "melody").click().run()
    assert len(app.chat_message) == 2
    app.chat_input[0].set_value("one more").run()
    assert asked[-1] == ("one more", "me", "c1")

    other = start(visitor="someone-else", firestore_key="{}-reopen")
    assert "melody" not in [b.label for b in other.button]


def test_broken_firestore_key_does_not_stop_the_chat(asked):
    app = start(firestore_key="not json")
    assert app.sidebar.warning
    app.chat_input[0].set_value("melody").run()
    assert not app.exception
    assert len(app.chat_message) == 2


def test_titles_are_short_single_lines():
    assert make_title("hello\n  world") == "hello world"
    assert len(make_title("x" * 100)) == 40
