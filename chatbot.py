import os
import re
from qdrant_client import QdrantClient, models
from langchain_groq import ChatGroq
from dotenv import load_dotenv

load_dotenv()

# --------------------------------
# Brand Config
# --------------------------------

BRAND_NAME = "Prowess"
WEBSITE_URL = os.getenv("WEBSITE_URL", "https://prowess.training/")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "prowess")
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
TOP_K = 8

CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "connect@prowess.training")
CONTACT_PHONE = os.getenv("CONTACT_PHONE", "+91 832 955 8957")
CONTACT_ADDRESS = os.getenv(
    "CONTACT_ADDRESS",
    "Plot no 2, Patil Layout, Indraprastha Nagar, "
    "Swavalambi Nagar, Nagpur, Maharashtra 440025",
)
ENQUIRY_FORM_URL = os.getenv("ENQUIRY_FORM_URL", WEBSITE_URL)

NOT_FOUND = f"I couldn't find this information in the {BRAND_NAME} data."

# --------------------------------
# Groq (temperature 0 = guess nahi karega)
# --------------------------------

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    reasoning_format="hidden",
    reasoning_effort="low",
    max_tokens=900,
    temperature=0,
)

# --------------------------------
# Qdrant Cloud
# --------------------------------

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

if not QDRANT_URL or not QDRANT_API_KEY:
    raise ValueError("QDRANT_URL or QDRANT_API_KEY missing in .env")

qdrant_client = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
    cloud_inference=True,
    timeout=60,
)

# --------------------------------
# Greetings
# --------------------------------

GREETINGS = {
    "hello", "hi", "hey", "hii", "hiii", "hlo", "hello there", "hi there",
    "namaste", "good morning", "good afternoon", "good evening",
}

GREETING_REPLY = "Hi! I'm the PROWESS Bot   \nHow can I help you today?"

# --------------------------------
# Fixed replies (sirf exact sawal par, ya jab PDF mein jawab na mile)
# --------------------------------


def location_reply():
    return f"📍 **{BRAND_NAME} office address:**\n\n{CONTACT_ADDRESS}"


def phone_reply():
    return f"📞 You can call {BRAND_NAME} at **{CONTACT_PHONE}**."


def email_reply():
    return f"✉️ You can email {BRAND_NAME} at **{CONTACT_EMAIL}**."


def contact_reply():
    return (
        f"You can reach {BRAND_NAME} here:\n\n"
        f"📞 **Phone:** {CONTACT_PHONE}\n\n"
        f"✉️ **Email:** {CONTACT_EMAIL}\n\n"
        f"📍 **Address:** {CONTACT_ADDRESS}\n\n"
        f"🌐 **Website:** {WEBSITE_URL}"
    )


def talk_reply():
    return (
        f"To talk to a Performance Coach or the {BRAND_NAME} team, "
        f"please contact us directly:\n\n"
        f"📞 **Phone:** {CONTACT_PHONE}\n\n"
        f"✉️ **Email:** {CONTACT_EMAIL}\n\n"
        f"📍 **Address:** {CONTACT_ADDRESS}"
    )


def apply_reply():
    return (
        f"I couldn't find an online application or enrollment link on the "
        f"{BRAND_NAME} website.\n\n"
        f"To apply, enroll or ask about programs, please contact the team directly:\n\n"
        f"📞 **Phone:** {CONTACT_PHONE}\n\n"
        f"✉️ **Email:** {CONTACT_EMAIL}"
    )


def vacancy_reply():
    return (
        f"I couldn't find any job vacancy or careers information on the "
        f"{BRAND_NAME} website.\n\n"
        f"For job-related queries, you can write to **{CONTACT_EMAIL}** "
        f"or call **{CONTACT_PHONE}**."
    )


def default_reply():
    return (
        f"{NOT_FOUND}\n\n"
        f"You can contact the team at **{CONTACT_EMAIL}** "
        f"or **{CONTACT_PHONE}**."
    )


# Bilkul exact sawal (chips + common phrasing) -> seedha jawab
EXACT_REPLIES = {
    "where is your office": location_reply,
    "where is your office located": location_reply,
    "where is the office": location_reply,
    "office address": location_reply,
    "address": location_reply,
    "contact number": phone_reply,
    "phone number": phone_reply,
    "mobile number": phone_reply,
    "email": email_reply,
    "email id": email_reply,
    "contact details": contact_reply,
    "contact": contact_reply,
    "contact us": contact_reply,
}

# PDF mein jawab na mile tab sirf in sawalon ke liye ye fallback chalega
INTENTS = [
    ("vacancy", ["vacancy", "vacancies", "openings", "hiring", "careers", "resume"]),
    ("talk", ["talk to", "speak to", "speak with", "talk with"]),
    ("apply", ["apply", "enroll", "enrol", "register", "registration", "admission"]),
    ("location", ["office", "address", "location", "located"]),
    ("phone", ["phone", "mobile", "whatsapp", "call"]),
    ("email", ["email", "mail"]),
    ("contact", ["contact", "reach"]),
]

FALLBACKS = {
    "vacancy": vacancy_reply,
    "talk": talk_reply,
    "apply": apply_reply,
    "location": location_reply,
    "phone": phone_reply,
    "email": email_reply,
    "contact": contact_reply,
}

SHORT_FOLLOWUPS = {
    "details", "detail", "more", "more details", "tell me more",
    "yes", "no", "ok", "okay", "continue",
}


def clean_text(text):
    text = text.lower().strip()
    text = re.sub(r"[^\w\s.\-]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def detect_intent(question_clean):
    for intent, keywords in INTENTS:
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", question_clean):
                return intent
    return None


def fallback_reply(intent):
    if intent in FALLBACKS:
        return FALLBACKS[intent]()
    return default_reply()


def enquiry_links(question_clean):
    """PDF ke jawab ke neeche form ka link (aur zarurat par number) jodta hai."""
    is_talk = bool(re.search(r"\b(talk|speak)\b", question_clean)) and "coach" in question_clean
    is_register = bool(re.search(r"\b(register|registration|enroll|enrol)\b", question_clean))

    if is_register:
        return (
            f"\n\n🔗 **Enquiry form:** {ENQUIRY_FORM_URL}"
            f"\n\n📞 **Contact:** {CONTACT_PHONE}"
        )

    if is_talk:
        return f"\n\n🔗 **Enquiry form:** {ENQUIRY_FORM_URL}"

    return ""

# --------------------------------
# Chat History
# --------------------------------

def build_chat_history(chat_history):
    if not chat_history:
        return ""

    history = []
    for message in chat_history[-4:]:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if not role or content is None:
            continue
        if role not in ("user", "assistant"):
            continue
        history.append(f"{role}: {content}")

    return "\n".join(history)


# --------------------------------
# Get Relevant Data
# --------------------------------

def get_context(search_query, n_results=TOP_K):
    results = qdrant_client.query_points(
        collection_name=COLLECTION_NAME,
        query=models.Document(text=search_query, model=EMBEDDING_MODEL),
        limit=n_results,
        with_payload=True,
    )

    documents = []
    for point in results.points:
        if point.payload and point.payload.get("text"):
            documents.append(point.payload["text"])

    return "\n\n---\n\n".join(documents)


def is_not_found(answer):
    a = answer.strip()
    return (
        not a
        or a.upper().startswith("NOT_FOUND")
        or NOT_FOUND.lower() in a.lower()
    )


# --------------------------------
# Ask Chatbot
# --------------------------------

def ask_chatbot(question, chat_history=None):
    question_clean = clean_text(question)

    if question_clean in GREETINGS:
        return GREETING_REPLY

    if question_clean in EXACT_REPLIES:
        return EXACT_REPLIES[question_clean]()

    history = build_chat_history(chat_history)
    intent = detect_intent(question_clean)

    if question_clean in SHORT_FOLLOWUPS and history:
        search_query = f"{history}\nUser: {question}"
    else:
        search_query = question

    try:
        context = get_context(search_query)
    except Exception as e:
        print("Qdrant error:", e)
        return (
            "Sorry, I'm having trouble fetching the information right now. "
            f"Please try again, or visit {WEBSITE_URL}"
        )

    if os.getenv("DEBUG_CONTEXT") == "1":
        print("\n===== RETRIEVED DATA =====\n", context, "\n==========================\n")

    if not context:
        return fallback_reply(intent)

    prompt = f"""
You are the official {BRAND_NAME} assistant. Answer the user's question
using ONLY the {BRAND_NAME} data given below.

Previous conversation:
{history}

{BRAND_NAME} data:
{context}

User question:
{question}

STRICT RULES:

1. Use only facts that are written in the data. Never add, guess, assume or
   use outside knowledge. Never invent names, numbers, fees, dates, links,
   programs, eligibility or steps.
2. If the data answers the question, give the answer completely and
   faithfully. If the data has a list or a table, include EVERY item of it
   exactly as written. Do not shorten, merge, reorder or drop items.
3. Show tables as bullet lists grouped by their category headings.
4. If only part of the question is answered by the data, answer that part
   and do not make up the rest.
5. If the data does not contain the answer, reply with exactly: NOT_FOUND
6. Never mention "data", "context", "documents" or "retrieved". Just answer.

Answer:
"""

    try:
        response = llm.invoke(prompt)
        answer = response.content.strip()
    except Exception as e:
        print("LLM error:", e)
        return "Sorry, something went wrong while generating the answer. Please try again."

    if is_not_found(answer):
        return fallback_reply(intent)

    return answer + enquiry_links(question_clean)