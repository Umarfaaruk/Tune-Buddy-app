"""Chat history in Firestore.

Layout:
    chats/{chat_id}                   owner, title, dify_conversation_id, updated_at
    chats/{chat_id}/messages/{auto}   role, content, position, timestamp

The parent chat document must be written explicitly. Firestore does not return
documents that exist only as a path to a subcollection when listing "chats".
"""

import json

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from google.oauth2 import service_account

TITLE_LENGTH = 40


def make_title(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= TITLE_LENGTH else text[: TITLE_LENGTH - 1].rstrip() + "…"


class ChatHistory:
    def __init__(self, db: firestore.Client):
        self._db = db

    @classmethod
    def from_service_account(cls, key_json: str) -> "ChatHistory":
        info = json.loads(key_json)
        credentials = service_account.Credentials.from_service_account_info(info)
        return cls(firestore.Client(project=info["project_id"], credentials=credentials))

    def list_chats(self, owner: str) -> list[dict]:
        """Chats that belong to this owner, newest first."""
        query = self._db.collection("chats").where(filter=FieldFilter("owner", "==", owner))
        chats = [{"id": doc.id, **doc.to_dict()} for doc in query.stream()]
        # Sorted here so that Firestore needs no composite index.
        return sorted(chats, key=lambda chat: chat["updated_at"], reverse=True)

    def load_messages(self, chat_id: str) -> list[dict]:
        messages = self._chat(chat_id).collection("messages").order_by("position").stream()
        return [{"role": m.get("role"), "content": m.get("content")} for m in messages]

    def save_exchange(
        self,
        chat_id: str,
        owner: str,
        messages: list[dict],
        conversation_id: str,
    ) -> None:
        """Save the last question and answer of `messages` in one atomic write."""
        chat = self._chat(chat_id)
        batch = self._db.batch()
        batch.set(
            chat,
            {
                "owner": owner,
                "title": make_title(messages[0]["content"]),
                "dify_conversation_id": conversation_id,
                "updated_at": firestore.SERVER_TIMESTAMP,
            },
            merge=True,
        )
        start = len(messages) - 2
        for position, message in enumerate(messages[start:], start=start):
            batch.set(
                chat.collection("messages").document(),
                {**message, "position": position, "timestamp": firestore.SERVER_TIMESTAMP},
            )
        batch.commit()

    def _chat(self, chat_id: str):
        return self._db.collection("chats").document(chat_id)
