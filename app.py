"""Tune Buddy: a Streamlit chat app for Telugu song recommendations."""

import logging
import uuid
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from tune_buddy.dify import DifyClient, DifyError
from tune_buddy.history import ChatHistory

logger = logging.getLogger("tune_buddy")

LOGO = str(Path(__file__).parent / "assets" / "logo.png")
AVATARS = {"assistant": LOGO, "user": None}
SUGGESTIONS = [
    "Suggest happy Telugu songs for a road trip",
    "Melody songs for a rainy evening",
    "Write a new Telugu song about friendship",
]


def get_secret(name: str) -> str:
    try:
        return st.secrets.get(name, "")
    except StreamlitSecretNotFoundError:
        return ""


@st.cache_resource(show_spinner=False)
def connect_history(key_json: str) -> ChatHistory:
    return ChatHistory.from_service_account(key_json)


def get_history() -> ChatHistory | None:
    """History is optional: without Firestore the chat still works."""
    key_json = get_secret("firestore_key")
    if not key_json:
        return None
    try:
        return connect_history(key_json)
    except Exception:
        logger.exception("Firestore connection failed")
        st.sidebar.warning("Chat history is unavailable right now.")
        return None


def get_visitor_id() -> str:
    """A random ID kept in the page URL, so each visitor sees only their own chats."""
    visitor_id = st.query_params.get("visitor")
    if not visitor_id:
        visitor_id = uuid.uuid4().hex
        st.query_params["visitor"] = visitor_id
    return visitor_id


def open_chat(chat_id: str, messages: list[dict], conversation_id: str) -> None:
    st.session_state.chat_id = chat_id
    st.session_state.messages = messages
    st.session_state.conversation_id = conversation_id


def new_chat() -> None:
    open_chat(uuid.uuid4().hex, [], "")


def show_sidebar(history: ChatHistory | None, visitor_id: str) -> None:
    st.sidebar.title("Chat history")
    st.sidebar.button("New chat", icon=":material/add:", width="stretch", on_click=new_chat)

    if history is None:
        st.sidebar.caption("Chats are not being saved.")
        return
    try:
        chats = history.list_chats(visitor_id)
        if not chats:
            st.sidebar.caption("Your chats will appear here.")
        for chat in chats:
            is_open = chat["id"] == st.session_state.chat_id
            if st.sidebar.button(
                chat["title"],
                key=f"chat-{chat['id']}",
                type="primary" if is_open else "secondary",
                width="stretch",
            ):
                messages = history.load_messages(chat["id"])
                open_chat(chat["id"], messages, chat["dify_conversation_id"])
                st.rerun()
    except Exception:
        logger.exception("Loading chat history failed")
        st.sidebar.warning("Chat history is unavailable right now.")
        return
    if chats:
        st.sidebar.caption("Bookmark this page to come back to your chats.")


def answer(prompt: str, client: DifyClient, history: ChatHistory | None, visitor_id: str) -> None:
    state = st.session_state
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar=LOGO):
        try:
            with st.spinner("Finding the perfect tune..."):
                reply = client.ask(prompt, visitor_id, state.conversation_id)
            text = st.write_stream(reply)
        except DifyError as exc:
            logger.warning("Dify request failed: %s", exc)
            st.error(str(exc))
            return

    state.conversation_id = reply.conversation_id
    state.messages += [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": text},
    ]
    if history:
        try:
            history.save_exchange(state.chat_id, visitor_id, state.messages, state.conversation_id)
        except Exception:
            logger.exception("Saving chat failed")
            st.warning("This reply could not be saved to your history.")
            return
    st.rerun()  # refresh the sidebar with the saved chat


def main() -> None:
    st.set_page_config(page_title="Tune Buddy", page_icon=LOGO, layout="centered")
    if "chat_id" not in st.session_state:
        new_chat()
    visitor_id = get_visitor_id()
    history = get_history()
    show_sidebar(history, visitor_id)

    st.title("🎵 Tune Buddy")
    st.markdown(
        "Your personal AI music companion. Tell me your mood, a genre, or an artist, "
        "and I'll find the perfect tune for you!"
    )

    api_key, api_url = get_secret("DIFY_API_KEY"), get_secret("DIFY_API_URL")
    if not api_key or not api_url:
        st.error(
            "Tune Buddy is not set up yet. "
            "Add `DIFY_API_KEY` and `DIFY_API_URL` to the app secrets."
        )
        st.stop()

    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar=AVATARS[message["role"]]):
            st.markdown(message["content"])

    typed = st.chat_input("What kind of music are you in the mood for?")
    suggestions = st.empty()
    picked = None
    if not st.session_state.messages and not typed:
        with suggestions.container():
            for text in SUGGESTIONS:
                if st.button(text, icon=":material/music_note:"):
                    picked = text
    if prompt := typed or picked:
        suggestions.empty()
        answer(prompt, DifyClient(api_key, api_url), history, visitor_id)


main()
