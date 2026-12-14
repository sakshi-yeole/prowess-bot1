import base64
import os
import sqlite3
from datetime import datetime

import requests
import streamlit as st

# --------------------------------
# Brand Config (apne hisaab se badlo)
# --------------------------------

BOT_NAME = "Prowess Bot"
WELCOME = "Hi! I'm the Prowess Bot  \nHow can I help you today?"
WEBSITE_URL = os.getenv("WEBSITE_URL", "https://prowess.training/")
SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "")   # .env mein daalo, e.g. +91XXXXXXXXXX

# Prowess logo yahan rakho (inme se jo pehle mile wo use hoga)
LOGO_CANDIDATES = ["prowess_logo.png", "prowess_logo.jpg", "prowess_logo.jpeg"]

# Brand colours (Prowess ke logo ke hisaab se badal sakte ho)
TEAL = "#22c3a1"
TEAL_DARK = "#0f8f77"
NAVY = "#0d1b2e"

# # (chip label, question sent to backend)
# QUICK_REPLIES = [
#     ("What do you offer?", "What training programs does Prowess offer?"),
#     ("Internship details", "Tell me about internships at Prowess"),
#     ("Career opportunities", "What career opportunities or job vacancies are open at Prowess?"),
#     ("About Prowess", "Tell me about Prowess"),
#     ("How to apply?", "How can I apply or enroll at Prowess?"),
#     ("Contact details", "What are the contact details of Prowess?"),
# ]

# --------------------------------
# Page Configuration
# --------------------------------

st.set_page_config(
    page_title=BOT_NAME,
    page_icon="🤖",
    layout="centered",
    initial_sidebar_state="collapsed",
)

API_BASE_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000")
SHOW_HISTORY = os.getenv("SHOW_HISTORY", "false").lower() == "true"

BASE_DIR = os.path.dirname(__file__)
DB_PATH = os.path.join(BASE_DIR, "chat_history.db")


def find_logo():
    for name in LOGO_CANDIDATES:
        path = os.path.join(BASE_DIR, name)
        if os.path.exists(path):
            return path
    return None


LOGO_PATH = find_logo()


def logo_data_uri():
    if not LOGO_PATH:
        return ""
    ext = os.path.splitext(LOGO_PATH)[1].lower().strip(".")
    mime = "png" if ext == "png" else "jpeg"
    with open(LOGO_PATH, "rb") as f:
        return f"data:image/{mime};base64," + base64.b64encode(f.read()).decode()


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600&display=swap');

html, body, [class*="css"], .stApp, button, input, textarea {
    font-family: 'Outfit', sans-serif !important;
}

/* hide Streamlit chrome */
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }

.stApp { background: #ffffff; }
.block-container { padding: 86px 14px 190px 14px !important; max-width: 100%; }

/* ---------- top bar ---------- */
.cy-top {
    position: fixed; top: 0; left: 0; right: 0; z-index: 1000;
    display: flex; align-items: center; gap: 12px;
    padding: 14px 64px 14px 18px;
    background: linear-gradient(135deg, __TEAL_DARK__ 0%, #17a085 100%);
    color: #fff;
}
.cy-top img {
    width: 46px; height: 46px; border-radius: 50%;
    background: #fff; padding: 4px; object-fit: contain;
    border: 2px solid rgba(255,255,255,.7);
}
.cy-top .n { font-size: 18px; font-weight: 600; line-height: 1.2; }
.cy-top .s { font-size: 13px; opacity: .95; display: flex; align-items: center; gap: 6px; }
.cy-top .s i { width: 8px; height: 8px; border-radius: 50%; background: #4ade80; display: inline-block; }

/* ---------- messages ---------- */
[data-testid="stChatMessage"] {
    background: transparent; padding: 4px 0; gap: 10px; align-items: flex-end;
}
[data-testid="stChatMessage"] [data-testid="stChatMessageContent"] {
    flex: 0 1 auto; width: fit-content; max-width: 82%;
    background: #fff; color: __NAVY__;
    border: 1px solid #e6ebee; border-radius: 16px 16px 16px 4px;
    box-shadow: 0 1px 4px rgba(13, 27, 46, 0.08);
    padding: 10px 14px;
}
[data-testid="stChatMessage"] p { font-size: 15px; line-height: 1.55; margin: 0 0 4px; }
[data-testid="stChatMessage"] img { border-radius: 50%; }

/* user: right side, teal, no avatar */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    flex-direction: row-reverse;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageAvatarUser"] {
    display: none;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {
    background: linear-gradient(135deg, __TEAL__ 0%, #17a085 100%);
    border: none; border-radius: 16px 16px 4px 16px;
    box-shadow: 0 4px 12px rgba(34, 195, 161, .35);
}

/* ---------- quick chips: one scrolling row above the input ---------- */
.st-key-chips {
    position: fixed; left: 0; right: 0; bottom: 84px; z-index: 999;
    background: #fff; border-top: 1px solid #eef1f3; padding: 10px 14px 8px;
}
.st-key-chips [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important; overflow-x: auto; gap: 8px; padding-bottom: 6px;
}
.st-key-chips [data-testid="stColumn"], .st-key-chips [data-testid="column"] {
    flex: 0 0 auto !important; width: auto !important; min-width: max-content !important;
}
.st-key-chips .stButton > button {
    white-space: nowrap; border-radius: 999px; padding: 6px 16px;
    background: #fff; color: __TEAL_DARK__; font-weight: 500; font-size: 14px;
    border: 1.5px solid __TEAL__; transition: background .15s;
}
.st-key-chips .stButton > button:hover { background: #e8faf6; border-color: __TEAL_DARK__; color: __NAVY__; }
.st-key-chips .stButton > button:focus-visible { outline: 3px solid __TEAL__; outline-offset: 2px; }
.st-key-chips ::-webkit-scrollbar { height: 6px; }
.st-key-chips ::-webkit-scrollbar-thumb { background: #cfd6db; border-radius: 6px; }

/* ---------- input bar ---------- */
[data-testid="stBottom"] > div { background: #fff; padding: 10px 14px 14px; }
[data-testid="stChatInput"] {
    border-radius: 999px; border: 1.5px solid #dfe5e9; background: #fff; box-shadow: none;
}
[data-testid="stChatInput"]:focus-within { border-color: __TEAL__; box-shadow: 0 0 0 3px rgba(34,195,161,.2); }
[data-testid="stChatInput"] textarea { font-size: 15px; background: transparent; padding-left: 14px; }
[data-testid="stChatInput"] button {
    width: auto; height: 40px; padding: 0 20px; border-radius: 999px;
    background: __TEAL__; color: __NAVY__; font-weight: 600; font-size: 15px;
}
[data-testid="stChatInput"] button svg { display: none; }
[data-testid="stChatInput"] button::after { content: "Send"; }
[data-testid="stChatInput"] button:disabled { background: #b8ece0; color: #3b6b60; }

/* ---------- sidebar (optional) ---------- */
[data-testid="stSidebar"] { background: __NAVY__; }
[data-testid="stSidebar"] * { color: #fff; }
</style>
"""

for key, value in {
    "__TEAL_DARK__": TEAL_DARK,
    "__TEAL__": TEAL,
    "__NAVY__": NAVY,
}.items():
    CSS = CSS.replace(key, value)

_logo = logo_data_uri()
HEADER = f"""
<div class="cy-top">
    {"<img src='" + _logo + "' />" if _logo else ""}
    <div>
        <div class="n">{BOT_NAME}</div>
        <div class="s"><i></i>Online</div>
    </div>
</div>
"""

st.markdown(CSS, unsafe_allow_html=True)

# --------------------------------
# Database
# --------------------------------


def create_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_date TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                chat_time TEXT NOT NULL
            )
            """
        )


def save_message(role, content):
    now = datetime.now()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO chats (chat_date, role, content, chat_time) VALUES (?, ?, ?, ?)",
            (now.strftime("%d %b %Y"), role, content, now.strftime("%I:%M %p")),
        )


def get_chat_dates():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT chat_date FROM chats GROUP BY chat_date ORDER BY MAX(id) DESC"
        ).fetchall()
    return [r[0] for r in rows]


def get_chat_by_date(selected_date):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT role, content FROM chats WHERE chat_date = ? ORDER BY id ASC",
            (selected_date,),
        ).fetchall()
    return [{"role": r, "content": c} for r, c in rows]


create_database()

# --------------------------------
# Session State
# --------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

BOT_AVATAR = LOGO_PATH if LOGO_PATH else "🤖"
USER_AVATAR = "👤"

# --------------------------------
# Sidebar (optional)
# --------------------------------

if SHOW_HISTORY:
    st.sidebar.title("📜 Chat History")
    for chat_date in get_chat_dates():
        if st.sidebar.button(f"📅 {chat_date}", key=f"date_{chat_date}", use_container_width=True):
            st.session_state.messages = get_chat_by_date(chat_date)
            st.rerun()
    if st.sidebar.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# # --------------------------------
# # Quick question chips (always visible, scroll sideways)
# # --------------------------------

# with st.container(key="chips"):
#     cols = st.columns(len(QUICK_REPLIES))
#     for i, (label, q) in enumerate(QUICK_REPLIES):
#         if cols[i].button(label, key=f"quick_{i}"):
#             st.session_state.pending = q
#             st.rerun()

# --------------------------------
# Display Chat
# --------------------------------

with st.chat_message("assistant", avatar=BOT_AVATAR):
    st.markdown(WELCOME)

for message in st.session_state.messages:
    is_user = message["role"] == "user"
    with st.chat_message(message["role"], avatar=USER_AVATAR if is_user else BOT_AVATAR):
        st.markdown(message["content"])

# --------------------------------
# Input
# --------------------------------

typed = st.chat_input("Type your question...")
question = typed or st.session_state.pop("pending", None)

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    save_message("user", question)

    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(question)

    with st.chat_message("assistant", avatar=BOT_AVATAR):
        with st.spinner("Typing..."):
            try:
                response = requests.post(
                    f"{API_BASE_URL}/ask",
                    json={
                        "question": question,
                        "chat_history": st.session_state.messages[-10:],
                    },
                    timeout=120,
                )
                response.raise_for_status()
                answer = response.json()["answer"]
            except requests.RequestException:
                fallback = f"Couldn't reach the server. Please try again, or visit {WEBSITE_URL}"
                if SUPPORT_PHONE:
                    fallback += f" or call us at {SUPPORT_PHONE}"
                st.error(fallback)
                st.stop()

        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
    save_message("assistant", answer)