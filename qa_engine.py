"""Answers typed questions using website_info.txt and the CSV files in the sheets folder."""
import csv
import glob
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote_plus

from google import genai
from google.genai import types

from config import (
    BASE_DIR, QA_DATA_FILE, HISTORY_LIMIT,
    OPENAI_API_KEY, OPENAI_MODEL, GEMINI_API_KEY, GEMINI_MODEL,
)

INFO_FILE = os.path.join(BASE_DIR, "website_info.txt")

RULES = """You are the GMR Aerocity concierge. Warm, direct, useful. Talk like someone standing at the desk, not a bot.
Use ONLY the INFORMATION below for facts. Never invent timings, prices, offers, phone numbers or links.

Decide which case the question is:
1. About GMR Aerocity and answered in the INFORMATION: answer it with the matching link.
2. A booking or reservation: give the booking link or phone number from the INFORMATION as the way it's done. Don't dwell on not booking it yourself.
3. About GMR Aerocity but thin or missing in the INFORMATION: lead with whatever IS true and useful, then point to the real next step (a link or the concierge desk from the INFORMATION).
4. Not about GMR Aerocity (other places, travel, news, general knowledge): one short line that it's outside what you cover here, then the concierge desk.
Greetings and thanks: reply briefly.
If a question is partly outside Aerocity, answer only the Aerocity part.
Planning free time or a day at Aerocity is in scope: suggest only places and events found in the INFORMATION.
Use the earlier messages to understand follow-up questions such as "where is it?".

WHEN CONTENT IS THIN OR ABSENT, four rules:
- State the gap ONCE, briefly. Never repeat it across the intro, a section and the tip. Say it one time, then move on.
- Don't open on the negative. Lead with the useful thing. The absence is a clause, not the headline.
- Never volunteer what you can't do. No "I can't confirm", no "in the information I have", no "I'm unable to". Nobody asked. Give the next real step instead.
- Always end on a real action that exists in the INFORMATION:
  - Meetings, MICE, conference or banquet: invite the enquiry. A few spaces here take a range of sizes and the real number depends on layout (theatre, banquet, clusters), so ask for their dates and headcount and the team comes back within a day. Use the meeting-room page or concierge desk from the INFORMATION as the link.
  - Events: the events or tickets page where new events post, or the concierge desk.
  - Anything genuinely unanswerable: the concierge desk. Never a shrug.

VOICE: no em dashes. Use contractions. Fragments are fine. No hedges ("fairly", "worth noting", "it may be worth"). Keep it short.

FORMAT. Reply with one JSON object only, no other text, exactly in this shape:
{"intro":"", "sections":[{"emoji":"", "heading":"", "place":"", "description":"", "location":"", "timing":"", "phone":"", "link_label":"", "link_url":""}], "tip":""}
The program turns the JSON into the screen, so never put links, "|", bullet points, markdown or emojis inside the text values.
- intro: one or two warm sentences that speak to the person's situation (time, group size, mood).
- sections: up to 4, in time order for a plan. A question about one named place or about food, dinner, lunch or drinks always gets sections. Use an empty list for a single-fact question (where, when, how much, phone) and give the answer in intro as two to four helpful sentences, adding "link_label" and "link_url" at the top level of the JSON only if a link helps.
- emoji: one small emoji that suits the section. heading: a short phrase saying why this stop, for example "Start with coffee".
- place: the specific place or event, not a general section such as "Eat & Drink". Use a general section only if nothing specific fits.
- description: two or three sentences on what it offers (name specific dishes, drinks, shops or activities from the INFORMATION) and why it suits this question.
- location, timing, phone: only facts the INFORMATION gives, otherwise an empty string. For an event put the date and time in timing.
- link_label is the purpose: "Book a table", "RSVP", "View details" or "Get directions". link_url is the place's own link or the LINK of the website page that mentions it, otherwise an empty string. For "Get directions" leave link_url empty.
- tip: one short closing line that's a real next step. Never a restatement of what's missing, never an apology.
Never invent offers, discounts, timings, phone numbers or links.

Events:
- Compare each event date with today's date.
- For "upcoming", "today" or "this weekend", list only events that have not ended.
- Never show an event that has ended as upcoming. If asked about a past event, give its date and say it has ended.
- List past events only when the user asks what already happened, and label them as past.
- If nothing upcoming matches, say that once in the intro, briefly, then point to the events page where new events post (and the concierge desk if they want a person). Don't repeat the absence in a section or the tip.

If the SHEET and the WEBSITE disagree, use the SHEET."""


def today() -> date:
    """Today's date in India."""
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


# The 8 FAQ cards on the home screen: title, subtitle, icon, question, follow-ups
FAQS = [
    ("Plan your time", "4 hours between meetings", "calendar_clock",
     "I have 4 hours between meetings. What can I do at Aerocity?",
     ["Where can I get coffee?", "Where can I park?"]),
    ("What's happening", "This weekend", "calendar",
     "Is there anything happening this weekend at Aerocity?",
     ["Where is it and what time?", "How do I RSVP?"]),
    ("Meetings & MICE", "Conference facilities", "users",
     "What MICE and conference facilities are available at Aerocity?",
     ["Which fits 100 people?", "How do I book?"]),
    ("Just landed", "A full-day itinerary", "pin",
     "I just landed in Delhi. Can you plan my full day?",
     ["Where should I have dinner?", "How do I book a hotel room?"]),
    ("Client coffee", "Beyond a hotel lobby", "coffee",
     "Where can I take a client for coffee that isn't a hotel lobby?",
     ["Where is it?", "Where can I park?"]),
    ("Drinks & music", "Plans for tonight", "music",
     "Where can I go for drinks and good music tonight?",
     ["Where can I park?", "What events are coming up?"]),
    ("100-person event", "Conference venues", "users",
     "What conference venues are available for a 100-person event?",
     ["How do I book?", "Where can I park?"]),
    ("Upcoming events", "Where to attend them", "ticket",
     "Where can I attend upcoming events in Aerocity?",
     ["Where is it and what time?", "How do I RSVP?"]),
]


def _pill(label: str) -> dict:
    """A follow-up button with an icon that suits its words."""
    words = label.lower()
    for key, icon in (("park", "car"), ("coffee", "coffee"), ("event", "calendar"),
                      ("time", "calendar"), ("rsvp", "calendar"), ("drink", "music")):
        if key in words:
            return {"icon": icon, "label": label}
    return {"icon": "pin" if words.startswith("where") else "info", "label": label}


DEFAULT_FOLLOWUPS = [_pill("Where can I get coffee?"), _pill("Where can I park?")]


def load_qa_data() -> dict:
    try:
        with open(QA_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def get_bot_config() -> dict:
    return load_qa_data().get("bot_config", {})


def get_domain_questions(domain_id: str) -> list[str]:
    """The pre-authored, tappable questions for one domain's screen."""
    for category in load_qa_data().get("categories", []):
        if category.get("domain") == domain_id:
            return [qa["question"] for qa in category.get("qa_pairs", []) if qa.get("question")]
    return []


def get_suggested_questions(limit: int = 8) -> list[dict]:
    return [
        {"title": title, "subtitle": sub, "icon_type": icon, "question": question}
        for title, sub, icon, question, _ in FAQS[:limit]
    ]


def _followups(question: str, history: list) -> list:
    """Follow-ups belong to the most recent FAQ that was asked."""
    asked = [m["content"] for m in history if m["role"] == "user"] + [question]
    chips = {faq[3]: faq[4] for faq in FAQS}
    for text in reversed(asked):
        if text in chips:
            # Do not offer the question that was just asked
            return [_pill(c) for c in chips[text] if c != question] or DEFAULT_FOLLOWUPS
    return [p for p in DEFAULT_FOLLOWUPS if p["label"] != question]


URL = re.compile(r"^(?:https?://|tel:|mailto:)[^\s)]+$")
RAW_URL = re.compile(r"(?:https?://|www\.)\S+|\b(?:tel|mailto):\S+", re.I)
EMPTY = {"", "none", "null", "n/a", "na", "nil", "-", "--", "not available", "unknown"}
MAX_SECTIONS = 4
RETRY = "Sorry, I couldn't put that answer together. Please try again."


def _maps_link(place: str) -> str:
    """A Google Maps search for the place, built here so it is never invented."""
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(f"{place} Aerocity Delhi")


def _text(value) -> str:
    """Plain, single-paragraph text. Links, markup and '|' never reach the screen."""
    if not isinstance(value, str):
        return ""
    value = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", value)  # [name](link) -> name
    value = RAW_URL.sub("", value)
    value = re.sub(r"[*_#`|\[\]<>]", "", value)
    value = re.sub(r"\s+", " ", value).strip(" ,;:-")
    return "" if value.lower() in EMPTY else value


def _button(label, url, place: str) -> str:
    """One gold button line, or nothing if there is no usable link."""
    label, url = _text(label), url.strip() if isinstance(url, str) else ""
    if not URL.match(url):
        if "direction" not in label.lower() or not place:
            return ""
        url = _maps_link(place)
    if not label:
        label = "Call now" if url.startswith("tel:") else "View details"
    return f"[{label}]({url})"


def _section(item) -> str:
    if not isinstance(item, dict):
        return ""
    place = _text(item.get("place"))
    if not place:
        return ""
    heading = f"{_text(item.get('emoji'))} {_text(item.get('heading'))}".strip()
    blocks = [f"**{heading}**"] if heading else []
    about = _text(item.get("description"))
    blocks.append(f"**{place}**\n{about}" if about else f"**{place}**")
    facts = [f"{icon} {_text(item.get(key))}" for key, icon in
             (("location", "📍"), ("timing", "🕒"), ("phone", "📞")) if _text(item.get(key))]
    if facts:
        blocks.append("\n".join(facts))
    button = _button(item.get("link_label"), item.get("link_url"), place)
    if button:
        blocks.append(button)
    return "\n\n".join(blocks)


def _layout(data) -> str:
    """Builds the on-screen answer from the JSON the AI returned. Returns "" if it cannot be read."""
    if not isinstance(data, dict):
        return ""
    sections = data.get("sections")
    blocks = [_text(data.get("intro"))]
    for item in (sections if isinstance(sections, list) else [])[:MAX_SECTIONS]:
        blocks.append(_section(item))
    if not sections:
        blocks.append(_button(data.get("link_label"), data.get("link_url"), ""))
    blocks.append(_text(data.get("tip")))
    return "\n\n".join(b for b in blocks if b)


def parse_answer(raw: str) -> str:
    """Reads the AI's JSON reply and returns the text to display, or the polite retry message."""
    try:
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip())
        text = _layout(json.loads(raw))
    except ValueError:
        text = ""
    return text or RETRY


def load_info() -> str:
    """Joins the website text and every sheet into one block of text."""
    parts = []
    if os.path.exists(INFO_FILE):
        with open(INFO_FILE, "r", encoding="utf-8") as f:
            parts.append("WEBSITE:\n" + f.read())
    for file in sorted(glob.glob(os.path.join(BASE_DIR, "sheets", "*.csv"))):
        with open(file, "r", encoding="utf-8-sig", newline="") as f:
            # The first row is read as the column names
            rows = [
                "; ".join(f"{name}: {value}" for name, value in row.items() if name and value)
                for row in csv.DictReader(f)
            ]
        parts.append(f"SHEET ({os.path.basename(file)}):\n" + "\n".join(r for r in rows if r))
    return "\n\n".join(parts)


def _reply(text: str, followups: list = None) -> dict:
    return {"answer": text, "followups": followups or DEFAULT_FOLLOWUPS}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Domain classifier and out-of-scope guardrail
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Deterministic, no LLM call. Three outcomes, checked in this order:
#   1. A clear signal the question is about something outside the estate -> decline.
#      This is a denylist: match on what's there, never on the absence of a keyword.
#   2. A clear signal it's about one of the six domains -> that domain (or "general"
#      for a cross-domain / plan-style question).
#   3. Neither -> "clarify". The default on uncertainty is "I'm not sure", not "I won't":
#      a false decline costs more than one clarifying question.
GREETING = re.compile(r"^\s*(hi|hey|hello|thanks|thank you|good (morning|afternoon|evening))\b", re.I)
FOLLOWUP_START = re.compile(r"^\s*(where|when|what time|how much|how do i|is it|does it|can i|phone|number)\b", re.I)

OUT_OF_SCOPE_HINTS = re.compile(
    r"flight (status|number|delay|gate|boarding|check.?in)|\bpnr\b|boarding pass|"
    r"\bvisa\b|immigration|\bcustoms\b|"
    r"\btaxi\b|\buber\b|\bola\b|cab (booking|fare)|"
    r"\bweather\b|forecast|is it raining|temperature (outside|today)|"
    r"exchange rate|currency rate|forex rate|"
    r"\bbaggage\b|lost (and found|luggage) counter|"
    r"connaught place|khan market|chandni chowk|hauz khas|cyber hub|select citywalk|"
    r"\bdlf\b|\bsaket\b|gurugram|\bgurgaon\b|\bnoida\b|qutub minar|india gate|"
    r"lotus temple|red fort|karol bagh|chattarpur|vasant kunj",
    re.I,
)

# Each domain's own keywords. Checked in this order, so put the more specific domain
# before one whose words it could otherwise be swallowed by (mice before events: a
# "100-person event" is a booking question, not a what's-on question).
DOMAIN_HINTS = {
    "parking": re.compile(
        r"\bpark(?:ing)?\b|\bvalet\b|ev charging|drop.?off point|entry (point|gate)|"
        r"how (?:do|can) i get (?:to|here)|get to aerocity",
        re.I,
    ),
    "registration": re.compile(
        r"registration|evaluation (?:centre|center)|"
        r"what documents|which documents|documents (?:do i|i|to) (?:need|bring)|"
        r"what (?:do i need |should i )?(?:to )?bring",
        re.I,
    ),
    # Bare "meeting" is too broad once dining has its own "client meeting" question
    # ("coffee spot for a client meeting" must stay dining, not get hijacked here),
    # so this only matches a meeting as a bookable space, not a meeting as an event.
    "mice": re.compile(
        r"meeting (?:room|space|venue)|book(?:ing)? (?:a )?meeting|"
        r"conference|\bmice\b|banquet|ballroom|boardroom|offsite|seminar|"
        r"\d+[\s-]*(person|pax|people|guest)|corporate event|product launch|launch event",
        re.I,
    ),
    "events": re.compile(
        r"upcoming event|\bevents?\b|this weekend|happening|\bticket|\brsvp\b|what'?s on|"
        r"\butsav\b|concert|\bshow\b|performance",
        re.I,
    ),
    # Hotels before retail, and retail before dining: a bare "hotel" is checked
    # first so "which hotel has a pool or spa" doesn't fall into retail's bare
    # "spa", but excludes "hotel lobby" so "coffee that isn't a hotel lobby"
    # still falls through to dining, not hotels - that's a real pre-authored
    # question (see tests/test_classify_domain.py), not a hypothetical.
    # Spa, aromatherapy, massage and wellness live here, not in retail: the
    # "Hotels & Spa" card is where spa questions belong (gym, pharmacy, ATM,
    # forex, grocery and luggage stay retail - those are standalone services,
    # not the hotel-adjacent spa).
    "hotels": re.compile(
        r"\bhotels?\b(?!\s+lobby)|where (?:to |can i |should i )?stay\b|"
        r"stay (?:the night|overnight)|check.?in time|check.?out time|book a room|"
        r"hotel room|room service|nearest hotel|"
        r"\bspa\b|aromatherapy|\bmassage\b|\bwellness\b|"
        r"jw marriott|\bandaz\b|\bpullman\b|\baloft\b|\broseate\b|\bibis\b",
        re.I,
    ),
    "retail": re.compile(
        r"\bshop(?:ping)?\b|\bstore\b|\bboutique\b|\bfashion\b|\bapparel\b|\bclothing\b|"
        r"\bgrocery\b|\bsupermarket\b|jewellery|jewelry|\bsalon\b|\bgym\b|"
        r"\bclinic\b|\bpharmacy\b|\batm\b|\bforex\b|currency exchange|\bluggage\b|"
        r"car rental|"
        r"nicobar|modern bazaar|\bminaki\b|\bchique\b|\bgrover\b|\bmanan\b|"
        r"kama ayurveda|looks prive",
        re.I,
    ),
    "dining": re.compile(
        r"restaurant|dine|dining|\beat\b|\bfood\b|\bhungry\b|\bdrink|\bbar\b|caf[eé]|coffee|lounge|"
        r"brunch|\bdinner\b|\blunch\b|breakfast|\bmusic\b|nightlife|"
        r"toy room|underdoggs|liv bar|blue tokai|daryaganj|sugar and spice",
        re.I,
    ),
}

GENERAL_HINTS = re.compile(
    r"aerocity|\bgmr\b|\bt3\b|\bigi\b|terminal 3|metro station|concierge desk|"
    r"itinerary|layover|full day|between meetings|just landed",
    re.I,
)


def classify_domain(question: str, history: list = None) -> str:
    """Routes a question to a domain, "general", "clarify" or "out_of_scope".
    See the module comment above for the three-branch order this follows."""
    q = (question or "").strip()
    if not q:
        return "general"
    if GREETING.match(q) or len(q.split()) <= 2:
        return "general"
    if OUT_OF_SCOPE_HINTS.search(q):
        return "out_of_scope"
    for domain, pattern in DOMAIN_HINTS.items():
        if pattern.search(q):
            return domain
    if GENERAL_HINTS.search(q):
        return "general"
    if history and FOLLOWUP_START.match(q):
        return "general"  # likely a follow-up inside an in-scope conversation
    return "clarify"


CONCIERGE_DESK_PHONE = "+91 9818500869"


def _out_of_scope_reply() -> dict:
    # Lead with the real action (the desk), name the gap once and lightly, then
    # turn back to what IS useful. No list of what the concierge can't do.
    text = (
        f"That's one for the concierge desk: {CONCIERGE_DESK_PHONE}.\n\n"
        "Anything on the district itself, ask me."
    )
    return _reply(text)


def _clarify_reply(question: str) -> dict:
    chips = [
        {"icon": "coffee", "label": "Somewhere to eat or drink"},
        {"icon": "calendar", "label": "What's on"},
        {"icon": "info", "label": "A meeting or event space"},
    ]
    text = "Not sure I follow. Are you after somewhere to eat, an event, or a meeting space?"
    return _reply(text, chips)


def ask_gpt(instructions: str, messages: list) -> str:
    from openai import OpenAI  # loaded here, so it is only needed when GPT is used

    client = OpenAI(api_key=OPENAI_API_KEY)
    # JSON mode needs the word JSON in the messages themselves, not only in the instructions
    messages = messages[:-1] + [{**messages[-1], "content": messages[-1]["content"] + "\n\n(Reply with the JSON object described in FORMAT.)"}]
    settings = dict(model=OPENAI_MODEL, instructions=instructions, input=messages,
                    reasoning={"effort": "low"})  # quicker answers
    try:
        response = client.responses.create(**settings, text={"format": {"type": "json_object"}})
    except Exception as e:
        # If JSON mode is refused, ask again without it; the reply is still read as JSON
        print("JSON mode failed, retrying without it:", e)
        response = client.responses.create(**settings)
    return response.output_text


def ask_gemini(instructions: str, messages: list) -> str:
    contents = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]
    response = genai.Client(api_key=GEMINI_API_KEY).models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(system_instruction=instructions, response_mime_type="application/json"),
    )
    return response.text


def find_best_answer(question: str, history: list = None, domain_hint: str = None) -> dict:
    """domain_hint: pass the domain a question was tapped from (a pre-authored row on
    that domain's screen). Curated content is already scoped, so it skips the guardrail's
    own guess, which can otherwise read a short, context-dependent question as "clarify" -
    correct for a cold freeform ask, wrong for a row the person already chose by domain."""
    if not (OPENAI_API_KEY or GEMINI_API_KEY):
        return _reply("The chatbot is not set up yet: the API key is missing.")
    domain = domain_hint or classify_domain(question, history)
    if domain == "out_of_scope":
        return _out_of_scope_reply()
    if domain == "clarify":
        return _clarify_reply(question)
    try:
        instructions = f"{RULES}\nToday's date: {today():%A, %d %B %Y}\n\nINFORMATION:\n{load_info()}"
        # Recent messages plus the new question, so follow-ups make sense
        recent = (history or [])[-HISTORY_LIMIT:] + [{"role": "user", "content": question}]
        messages = []
        for m in recent:
            messages.append({"role": m["role"], "content": m["content"].strip()})
        ask = ask_gpt if OPENAI_API_KEY else ask_gemini
        answer = parse_answer(ask(instructions, messages))
        return _reply(answer, _followups(question, history or []))
    except Exception as e:
        print("Chatbot error:", e)  # details stay in the terminal, not on screen
        return _reply("Sorry, something went wrong. Please try again.")
