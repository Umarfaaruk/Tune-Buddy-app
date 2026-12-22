<div align="center">

<img src="assets/logo.png" alt="Tune Buddy logo" width="120">

# Tune Buddy

An AI music companion that recommends Telugu songs for your mood and writes new ones.

[**Live demo**](https://tune-buddy.streamlit.app/)

[![CI](https://github.com/Umarfaaruk/Tune-Buddy-app/actions/workflows/ci.yml/badge.svg)](https://github.com/Umarfaaruk/Tune-Buddy-app/actions/workflows/ci.yml)

<img src="assets/screenshot.png" alt="Tune Buddy start screen with suggested questions" width="720">

</div>

## Features

- **Song recommendations:** describe a mood, genre or artist in your own words.
- **Songwriter:** ask for a new song on any theme and get original lyrics.
- **Follow-up questions:** Tune Buddy remembers what you said earlier in the chat.
- **Saved chats:** reopen and continue old chats from the sidebar.

## Tech stack

| Part | Technology |
| --- | --- |
| Interface | [Streamlit](https://streamlit.io) (Python) |
| AI | A chat app on [Dify](https://dify.ai) |
| Chat history | [Google Cloud Firestore](https://firebase.google.com/docs/firestore) |
| Hosting | [Streamlit Community Cloud](https://streamlit.io/cloud) |

## Run it locally

You need Python 3.11 or newer and a published chat app on Dify.

```bash
git clone https://github.com/Umarfaaruk/Tune-Buddy-app.git
cd Tune-Buddy-app

python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\activate
pip install -r requirements.txt

cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Fill in `.streamlit/secrets.toml`, then start the app:

```bash
streamlit run app.py
```

### Secrets

| Name | Required | Value |
| --- | --- | --- |
| `DIFY_API_KEY` | Yes | API key of your Dify app (API Access page) |
| `DIFY_API_URL` | Yes | `https://api.dify.ai/v1/chat-messages`, or the same path on your own Dify server |
| `firestore_key` | No | The full Firebase service account JSON, as a string. Without it, chats are not saved. |

Never commit `secrets.toml`. It is already in `.gitignore`.

## Deploy

1. On [Streamlit Community Cloud](https://share.streamlit.io), create an app from this repository with `app.py` as the main file.
2. Paste your secrets under **App settings > Secrets**.

## Privacy of saved chats

There is no login. Each visitor gets a random ID in the page URL (`?visitor=...`), and the sidebar shows only the chats saved under that ID. Bookmark the page to return to your chats. Anyone you give that full URL to can read them, so share the plain app link instead.

## Project structure

```
app.py                  Streamlit interface
tune_buddy/dify.py      Dify API client (streaming)
tune_buddy/history.py   Chat history in Firestore
tests/                  Tests, no real API keys needed
.streamlit/             Theme and example secrets
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check . && ruff format --check .
```

## Author

Built by [Umar Faaruk](https://github.com/Umarfaaruk). Issues and pull requests are welcome.
