"""
AeroAI Concierge — GMR Aerocity New Delhi
Warm ivory & deep navy concierge UI with FAQ home screen and interactive chat view.
"""

import base64
import os
import html
import re
import time
import streamlit as st
from qa_engine import (
    find_best_answer,
    get_bot_config,
    get_domain_questions,
    DEFAULT_FOLLOWUPS,
)
from config import PAGE_TITLE

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Page Config (must be first Streamlit call)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Session State Init
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if "messages" not in st.session_state:
    st.session_state.messages = []
if "bot_config" not in st.session_state:
    st.session_state.bot_config = get_bot_config()
if "view" not in st.session_state:
    st.session_state.view = "answer" if st.session_state.messages else "home"
if "domain" not in st.session_state:
    st.session_state.domain = None
if "question" not in st.session_state:
    st.session_state.question = None

bot_config = st.session_state.bot_config
BOT_SUBTITLE = bot_config.get(
    "subtitle", "Your smart assistant for everything at Aerocity"
)
WELCOME_MSG = bot_config.get(
    "welcome_message",
    "Hello! Welcome to GMR Aerocity. How can I help you today?",
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SVG & Data-URI Helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def _svg_uri(svg: str) -> str:
    encoded = base64.b64encode(svg.strip().encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


# Thin gold-on-cream wave that caps the flat navy header, matching docs/prototype.html.
# Rendered as an <img> on a data URI, not an inline <svg>: st.html() sanitises with
# DOMPurify's default HTML-only profile, which strips raw <svg>/<path> nodes outright.
HEADER_WAVE_URI = _svg_uri(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 390 20" preserveAspectRatio="none">'
    '<path d="M0 10 Q 98 0 195 9 T 390 6 L390 20 L0 20Z" fill="#F6F2EA"/>'
    '<path d="M0 10 Q 98 0 195 9 T 390 6" fill="none" stroke="#B88A32" stroke-width="1.4" opacity=".55"/>'
    '</svg>'
)
HEADER_WAVE_HTML = f'<img class="aero-header-wave" src="{HEADER_WAVE_URI}" alt="" aria-hidden="true">'

# Subtle Bottom-Right Champagne Wave for App Canvas
CANVAS_WAVE_SVG = _svg_uri("""
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 220" preserveAspectRatio="none">
  <path d="M120,220 C240,190 340,105 500,80 L500,220 Z" fill="#F4EDE2" fill-opacity="0.8"/>
  <path d="M230,220 C330,188 400,138 500,124 L500,220 Z" fill="#EFE6D8" fill-opacity="0.65"/>
</svg>
""")

# Multicolor Aerocity Petal Flower Emblem (via base64 img URI so DOMPurify never strips SVG)
AEROCITY_PETALS_URI = _svg_uri("""
<svg viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg">
  <path d="M20 21 C18 14, 17 7, 20 3 C23 7, 22 14, 20 21 Z" fill="#F5B82E"/>
  <path d="M20 21 C14 16, 9 11, 9 5 C14 8, 17 14, 20 21 Z" fill="#F08223"/>
  <path d="M20 21 C11 19, 4 17, 2 12 C8 12, 14 16, 20 21 Z" fill="#D9282F"/>
  <path d="M20 21 C12 24, 6 27, 4 33 C10 30, 15 26, 20 21 Z" fill="#A31C5A"/>
  <path d="M20 21 C17 28, 15 34, 18 38 C21 34, 21 28, 20 21 Z" fill="#21409A"/>
  <path d="M20 21 C24 27, 29 31, 33 29 C30 24, 25 22, 20 21 Z" fill="#008C99"/>
  <path d="M20 21 C26 22, 33 21, 37 16 C31 15, 25 17, 20 21 Z" fill="#00A4C7"/>
  <path d="M20 21 C25 16, 30 11, 31 6 C26 9, 23 15, 20 21 Z" fill="#54B948"/>
</svg>
""")

def _png_uri(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")


AEROCITY_LOGO_URI = _png_uri(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "aerocity_logo.png"))

GMR_WORDMARK_URI = _svg_uri("""
<svg viewBox="0 0 74 28" xmlns="http://www.w3.org/2000/svg">
  <text x="0" y="22" font-family="Arial, Helvetica, sans-serif" font-weight="900" font-size="22" letter-spacing="-0.5" fill="#FFFFFF">GMR</text>
  <path d="M35 5 C45 1, 56 2, 64 6" fill="none" stroke="#E1393E" stroke-width="2.1" stroke-linecap="round"/>
  <path d="M32 8 C43 4, 54 4, 62 8" fill="none" stroke="#2CA6E0" stroke-width="1.7" stroke-linecap="round"/>
</svg>
""")

SPARKLES_URI = _svg_uri("""
<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M10 3L11.6 7.4L16 9L11.6 10.6L10 15L8.4 10.6L4 9L8.4 7.4L10 3Z" fill="#C89A4B"/>
  <path d="M17.5 13L18.4 15.6L21 16.5L18.4 17.4L17.5 20L16.6 17.4L14 16.5L16.6 15.6L17.5 13Z" fill="#C89A4B"/>
</svg>
""")

HEADER_BRAND_LABEL_HTML = '<div class="aero-brand-label">AeroAI Concierge</div>'

AVATAR_BADGE_HTML = (
    '<div class="aero-avatar-circle">'
    f'<img src="{AEROCITY_PETALS_URI}" alt="AeroAI" width="21" height="21">'
    '</div>'
)

SPARKLES_HTML = (
    '<div class="ask-sparkles" aria-hidden="true">'
    f'<img src="{SPARKLES_URI}" alt="" width="20" height="20">'
    '</div>'
)

# Line-Art SVG Icon Registry
ICONS = {
    "account": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.4"/><path d="M4.5 20c.7-3.7 3.8-5.6 7.5-5.6s6.8 1.9 7.5 5.6"/></svg>'),
    "back": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5"/><path d="M12 19l-7-7 7-7"/></svg>'),
    "arrow_right_white": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="M13 6l6 6-6 6"/></svg>'),
    "arrow_right_gold": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h13"/><path d="M13 7l5 5-5 5"/></svg>'),
    "chevron_right": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#1E293B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>'),
    "sparkle_gold": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/></svg>'),
    "chevron_right_line": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#C7BCA4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>'),
    # FAQ & Venue dark-navy line icons
    "calendar_clock": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="16.5" rx="2.5"/><path d="M8 2.5v3.5M16 2.5v3.5M3 9.5h18"/><path d="M8 13h2M12 13h2M8 16.5h2M12 16.5h2"/></svg>'),
    "calendar": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="16.5" rx="2.5"/><path d="M8 2.5v3.5M16 2.5v3.5M3 9.5h18"/><path d="M8 13.5h.01M12 13.5h.01M16 13.5h.01M8 17h.01M12 17h.01"/></svg>'),
    "users": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8.5" r="3"/><path d="M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><circle cx="16.5" cy="9.5" r="2.2"/><path d="M16.5 14c2.4 0 4.2 1.6 4.2 4.3"/></svg>'),
    "pin": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 1 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>'),
    "coffee": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M5 10h11v4.5a4.5 4.5 0 0 1-4.5 4.5h-2A4.5 4.5 0 0 1 5 14.5V10z"/><path d="M16 11h1.8a2.2 2.2 0 0 1 0 4.4H16"/><path d="M4 21h13"/><path d="M8.5 5.5c0-1 .8-1.5.8-2.5M12 5.5c0-1 .8-1.5.8-2.5"/></svg>'),
    "music": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M9 17.5V6l10-2v11.5"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/></svg>'),
    "ticket": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v1.5a1.5 1.5 0 0 0 0 3V15a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-1.5a1.5 1.5 0 0 0 0-3V9z"/><path d="M9.5 7.5v9" stroke-dasharray="2 2"/></svg>'),
    "dining": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3v7a2.5 2.5 0 0 0 5 0V3M8.5 3v18"/><path d="M16 3c2 2.5 2 6.5 0 9v9M16 3v18"/></svg>'),
    "spa": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4c2.4 3 3.2 6.4 0 10.5C8.8 10.4 9.6 7 12 4z"/><path d="M12 14.5C8.5 13 6 10 5.5 7c3.2.5 5.4 3.1 6.5 7.5z"/><path d="M12 14.5c3.5-1.5 6-4.5 6.5-7.5-3.2.5-5.4 3.1-6.5 7.5z"/><path d="M4 15.5c3.2 2.6 5.6 3 8 2.5 2.4.5 4.8.1 8-2.5-2.6-1-5.2-.6-8 1-2.8-1.6-5.4-2-8-1z"/></svg>'),
    "event": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="16.5" rx="2.5"/><path d="M8 2.5v3.5M16 2.5v3.5M3 9.5h18"/><path d="M9 14l2 2 4-4"/></svg>'),
    "meeting": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8.5" r="3"/><path d="M3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5"/><circle cx="16.5" cy="9.5" r="2.2"/><path d="M16.5 14c2.4 0 4.2 1.6 4.2 4.3"/></svg>'),
    "hotel": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16"/><path d="M9 21v-4h6v4M8 7h2M14 7h2M8 11h2M14 11h2M2 21h20"/></svg>'),
    "place": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#0F2342" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 1 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>'),
    # Gold pill icons
    "pill_pin": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 1 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.2"/></svg>'),
    "pill_car": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 11l1.8-4.5A2 2 0 0 1 8.7 5.2h6.6a2 2 0 0 1 1.9 1.3L19 11"/><rect x="3" y="11" width="18" height="6.5" rx="2"/><path d="M6 17.5v1.5M18 17.5v1.5"/><circle cx="7" cy="14.2" r="0.9" fill="#BA8F47"/><circle cx="17" cy="14.2" r="0.9" fill="#BA8F47"/></svg>'),
    "pill_coffee": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 10h11v4.5a4.5 4.5 0 0 1-4.5 4.5h-2A4.5 4.5 0 0 1 5 14.5V10z"/><path d="M16 11h1.8a2.2 2.2 0 0 1 0 4.4H16"/><path d="M4 21h13"/></svg>'),
    "pill_calendar": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="16.5" rx="2.5"/><path d="M8 2.5v3.5M16 2.5v3.5M3 9.5h18"/></svg>'),
    "pill_music": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 17.5V6l10-2v11.5"/><circle cx="6.5" cy="17.5" r="2.3"/><circle cx="16.5" cy="15.5" r="2.3"/></svg>'),
    "pill_info": _svg_uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#BA8F47" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 16v-4M12 8h.01"/></svg>'),
}


def _domain_icon_uri(path: str, color: str) -> str:
    return _svg_uri(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{path}</svg>'
    )


# The six home-grid domains plus Registration, with their SVG icon paths (the
# original five were lifted verbatim from docs/prototype.html; retail and hotels
# are new, split out of the old combined "dining" domain - see the redesign
# memory log for why). Ids match what qa_engine.classify_domain() returns. List
# order is also the 3x2 home grid's reading order (row 1: dining, retail;
# row 2: hotels, events; row 3: parking, mice) since HOME_GRID_DOMAINS below
# just filters this list without reordering it.
DOMAINS = [
    {
        "id": "dining", "title": "Dining",
        "sub": "Food & drink",
        "desc": "Restaurants, cafes and bars across the district.",
        "tint": "#FBF2DC", "fg": "#8A6214",
        "path": '<path d="M5 3v7a2.5 2.5 0 005 0V3M7.5 10v11M18 3c-1.5 1.5-2 3.5-2 5.5V13h3.5V3z"/><path d="M18 13v8"/>',
    },
    {
        "id": "retail", "title": "Retail",
        "sub": "Shops & services",
        "desc": "Fashion, lifestyle and grocery, plus the practical extras: salon, pharmacy, ATM, forex and luggage storage.",
        "tint": "#F5E6EE", "fg": "#8C3F66",
        "path": '<path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 01-8 0"/>',
    },
    {
        "id": "hotels", "title": "Hotels & Spa",
        "sub": "Stay and spa",
        "desc": "Which hotel suits your stay, plus spa and wellness, and how to book it.",
        "tint": "#E3ECF2", "fg": "#315B74",
        "path": '<path d="M4 21V5a2 2 0 012-2h12a2 2 0 012 2v16"/><path d="M9 21v-4h6v4M8 7h2M14 7h2M8 11h2M14 11h2M2 21h20"/>',
    },
    {
        "id": "events", "title": "Events",
        "sub": "What's on this week",
        "desc": "Timings, prices and ticket links for everything on across the district.",
        "tint": "#EDE7F6", "fg": "#4A3D7A",
        "path": '<path d="M3 8.5A2 2 0 005 6.5h14a2 2 0 002 2 2.2 2.2 0 000 4.4 2 2 0 00-2 2H5a2 2 0 00-2-2 2.2 2.2 0 000-4.4z"/><path d="M10 7.5v9" stroke-dasharray="2 2.6"/>',
    },
    {
        "id": "parking", "title": "Parking & access",
        "sub": "Zones, charges and EV",
        "desc": "Which zone for which destination, what it costs, and how to get here.",
        "tint": "#E6F0EA", "fg": "#2E6B4F",
        "path": '<path d="M4 16v-3.2l1.8-4.3A2 2 0 017.6 7h8.8a2 2 0 011.8 1.5L20 12.8V16"/><path d="M4 16h16M6.5 16v2.2M17.5 16v2.2"/><circle cx="7.6" cy="13" r="1"/><circle cx="16.4" cy="13" r="1"/>',
    },
    {
        "id": "mice", "title": "Meetings & MICE",
        "sub": "Venues and capacity",
        "desc": "Find a venue by capacity and configuration, compare options, raise an enquiry.",
        "tint": "#E4EAF5", "fg": "#1C3862",
        "path": '<circle cx="9" cy="8" r="3"/><path d="M3 19c.6-3.2 3-4.8 6-4.8s5.4 1.6 6 4.8"/><path d="M16 5.6A3 3 0 0117 11M18 14.6c2 .7 3.2 2.2 3.6 4.4"/>',
    },
    {
        "id": "registration", "title": "Registration Centre",
        "sub": "Location, hours and documents",
        "desc": "What to bring, when to come, where to park.",
        "tint": "#F0EDE6", "fg": "#5A6273",
        "path": '<rect x="3.5" y="4.5" width="17" height="15" rx="2.4"/><circle cx="9" cy="10.5" r="2"/><path d="M5.8 16c.5-1.7 1.7-2.5 3.2-2.5s2.7.8 3.2 2.5M14.5 9.5h4M14.5 13h4"/>',
    },
]

# Home shows a clean 3x2 grid; Registration Centre has no home entry point at
# all (removed per a prior pass). It's still in DOMAINS and still has a real
# domain screen, reachable only via a typed/pre-authored question.
HOME_GRID_DOMAINS = [d for d in DOMAINS if d["id"] != "registration"]

# Per-domain card chip background + icon, built once so the big CSS block below can just drop it in.
# Uses .format() rather than an f-string so the single braces below reach the CSS output as-is;
# this string is substituted into that later f-string without being re-scanned for {{ }} escapes.
DOMAIN_CARD_CSS = "\n".join(
    '  [class*="st-key-domain_card_{id}"] button::before {{ background-color: {tint}; background-image: url("{icon}"); }}'.format(
        id=d["id"], tint=d["tint"], icon=_domain_icon_uri(d["path"], d["fg"])
    )
    for d in DOMAINS
)


def _get_domain(domain_id: str) -> dict:
    return next((d for d in DOMAINS if d["id"] == domain_id), DOMAINS[0])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# CSS Styling
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Injected via st.markdown(..., unsafe_allow_html=True), not st.html(): the
# latter special-cases content that is ONLY a <style> tag and routes it to
# Streamlit's "event" container instead of the normal persistent element tree
# (see streamlit/elements/html.py: _html_only_style_tags, added for issue
# #9388 to stop an empty style element reserving layout space) - the wrong
# path for a page-wide stylesheet that must survive every rerun. st.markdown
# doesn't run that check at all and is the long-standing pattern for this.
_APP_CSS = f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@400;500;700&family=Red+Hat+Text:wght@400;500;700&display=swap');

  :root {{
    --aero-navy: #14294B;
    --aero-gold: #B88A32;
    --aero-cream: #F6F2EA;
    --aero-hairline: #E7E0D3;
  }}

  /* ══ ROOT-CAUSE FIX: button-label alignment, ONE rule for the whole app ══
     Streamlit/Baseweb centres a button's label by default via an internal
     wrapper this page's CSS has no selector name for (confirmed by reading
     Streamlit's own compiled frontend: .stButton wraps a tooltip layer, which
     wraps the real <button> - "button *" is used here, not a guess at one
     specific wrapper, specifically so there is no gap for centring to hide in.
     This is the ONLY place that sets text-align/justify-content on a button
     or its contents anywhere in this file. No other rule in this stylesheet
     touches either property on a button, a button's label, or any of its
     descendants - if alignment ever looks wrong again, fix it HERE, don't add
     a new per-component rule. */
  .stButton button, .stFormSubmitButton button,
  .stButton button *, .stFormSubmitButton button * {{
    text-align: left !important;
    justify-content: flex-start !important;
  }}

  /* ══ ROOT-CAUSE FIX: Red Hat on Streamlit's own interactive/text elements ══
     The html/body/.stApp rule below never reached card titles, card
     subtitles or the composer input - confirmed by computed style landing
     on Streamlit's own "Source Sans" - because Streamlit's base sheet sets
     font-family on these specific components at higher specificity than a
     page-level html/body rule (same class of problem as the alignment fix
     above). Deliberately NOT a universal "*" selector: this app has no
     icon-font glyphs (every icon here is inline SVG via background-image /
     data-URI), but the selector list below is still kept to real text
     components only, not "*", so an icon font introduced later doesn't
     silently break into tofu. */
  .stButton button, .stButton button *,
  .stTextInput input, .stTextArea textarea,
  [data-testid="stChatInput"] textarea,
  .stMarkdown, .stMarkdown * {{
    font-family: 'Red Hat Text', -apple-system, BlinkMacSystemFont, sans-serif !important;
  }}

  html, body, .stApp {{
    font-family: 'Red Hat Text', -apple-system, BlinkMacSystemFont, sans-serif !important;
    background: var(--aero-cream) !important;
    color: var(--aero-navy) !important;
  }}

  /* Hide default Streamlit chrome */
  /* InputInstructions / stWidgetInstructions = the "Press Enter to submit"
     helper under inputs and form submits; both testids are included since
     Streamlit has used each across versions. */
  #MainMenu, footer, header,
  [data-testid="stToolbar"],
  [data-testid="stDecoration"],
  [data-testid="stStatusWidget"],
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="InputInstructions"],
  [data-testid="stWidgetInstructions"] {{
    display: none !important;
  }}

  .block-container {{
    max-width: 480px !important;
    padding: 1rem 0.75rem 1.5rem 0.75rem !important;
    margin: 0 auto !important;
  }}

  @media (max-width: 540px) {{
    html, body, .stApp {{
      background: var(--aero-cream) !important;
      overflow-x: hidden !important;
    }}
    .block-container, [data-testid="stMain"], [data-testid="stAppViewContainer"] {{
      max-width: 100% !important;
      padding: 0 !important;
    }}
  }}

  /* ── Main App Shell Card ───────────────────── */
  /* A fixed height (not min-height) turns the shell into a real viewport: header
     and composer are flex items that never shrink, and shell_scroll - the one
     flex item that can shrink - is where overflow-y:auto actually engages, so
     the composer stays put instead of being pushed down the page by content. */
  .st-key-aero_shell {{
    display: flex !important;
    flex-direction: column !important;
    padding: 0 !important;
    background-color: #FCF9F4 !important;
    background-image: url("{CANVAS_WAVE_SVG}") !important;
    background-position: right bottom !important;
    background-repeat: no-repeat !important;
    background-size: 100% 200px !important;
    border-radius: 28px !important;
    border: 1px solid rgba(210, 198, 180, 0.55) !important;
    box-shadow: 0 24px 60px rgba(10, 25, 50, 0.14), 0 2px 10px rgba(10, 25, 50, 0.05) !important;
    overflow: hidden !important;
    height: 680px !important;
    min-height: 680px !important;
    max-height: 680px !important;
    gap: 0 !important;
  }}
  /* The shell's real flex children are Streamlit's element-container wrapper
     divs, NOT the st-key elements inside them - measured in-browser, all three
     wrappers default to flex:0 1 auto, so nothing grew and the composer floated
     up with dead space below it. flex-grow has to go on the WRAPPER, one level
     up from .st-key-shell_scroll; :has() targets each wrapper by the st-key
     child it contains. min-height:0 is required for the middle one so it can
     shrink below content height and the inner scroll engages; overflow-y:auto
     is put on the wrapper itself (not just the inner element) so scrolling
     doesn't depend on height cascading through any further nested divs. */
  .st-key-aero_shell > div:has(.st-key-aero_header) {{
    flex: 0 0 auto !important;
  }}
  .st-key-aero_shell > div:has(.st-key-shell_scroll) {{
    flex: 1 1 auto !important;
    min-height: 0 !important;
    overflow-y: auto !important;
  }}
  .st-key-aero_shell > div:has(.st-key-bottom_bar_wrap) {{
    flex: 0 0 auto !important;
  }}
  .st-key-shell_scroll {{
    flex: 1 1 auto !important;
    min-height: 0 !important;
    overflow-y: auto !important;
  }}

  @media (max-width: 540px) {{
    /* Full-bleed breakout: whatever ancestor is reserving the side padding
       (block-container's own override above wasn't enough on its own - some
       Streamlit layout padding is set inline and isn't reachable from here),
       100vw measured from the real viewport plus a -50vw margin pins this to
       the actual screen edges regardless of it. */
    .st-key-aero_shell {{
      border-radius: 0 !important;
      border: none !important;
      box-shadow: none !important;
      height: 100vh !important;
      min-height: 100vh !important;
      max-height: 100vh !important;
      height: 100dvh !important;
      min-height: 100dvh !important;
      max-height: 100dvh !important;
      width: 100vw !important;
      position: relative !important;
      left: 50% !important;
      right: 50% !important;
      margin-left: -50vw !important;
      margin-right: -50vw !important;
    }}
    /* The shell is already full-bleed via the breakout above, so the header's
       own desktop breakout (compensating for .block-container's padding)
       would overshoot here - reset it back to a plain 100%. */
    .st-key-aero_header.st-key-aero_header {{
      margin-left: 0 !important;
      margin-right: 0 !important;
      width: 100% !important;
      max-width: 100% !important;
    }}
  }}

  /* ── Flat Navy Header + Thin Gold Wave (matches docs/prototype.html) ── */
  /* The horizontal padding lives on header_row, not on aero_header itself,
     specifically so the wave (a sibling of header_row, not a child of it) is
     never inset by it and can span the header's full width edge to edge.
     Class is DOUBLED (.st-key-aero_header.st-key-aero_header, specificity
     0,2,0) deliberately: Streamlit sets width:100%!important on vertical
     blocks at single-class specificity (0,1,0), so a plain !important ties
     and loses on source order - the width override only takes hold when it
     outranks that on specificity. Margin needs no such help (Streamlit
     doesn't set it), but it's doubled too for consistency. */
  .st-key-aero_header.st-key-aero_header {{
    background: var(--aero-navy) !important;
    padding: 14px 0 0 0 !important;
    margin-bottom: 0 !important;
    gap: 0 !important;
    flex-shrink: 0 !important;
    /* Breaks out of .block-container's own ~12px horizontal padding (one
       layer out from the shell - confirmed by measuring both in a real
       browser), so the navy bar reaches the card's actual edges rather than
       sitting inset inside it. Reset to 0 at the mobile breakpoint below,
       where that outer padding is already 0 by its own rule - applying both
       would overshoot past the shell's own edges. */
    margin-left: -12px !important;
    margin-right: -12px !important;
    width: calc(100% + 24px) !important;
    /* Streamlit's block also sets max-width:100%, which clamps the width above
       back to the parent's 456px regardless of the width value (max-width
       always beats width). Lifting it lets width:calc(100% + 24px) resolve. */
    max-width: none !important;
  }}
  .aero-header-wave {{
    display: block;
    width: 100%;
    height: 20px;
    margin-top: 8px;
  }}

  .st-key-header_row {{
    width: 100% !important;
    padding: 0 18px !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
  }}

  /* Brand Lock — one header, identical on every view */
  .st-key-header_left {{
    flex-wrap: nowrap !important;
  }}
  .aero-brand-label {{
    font-size: 14px;
    font-weight: 500;
    color: #FFFFFF;
    letter-spacing: 0.1px;
    white-space: nowrap;
  }}
  .st-key-btn_logo button {{
    width: 72px !important;
    height: 36px !important;
    min-height: 36px !important;
    padding: 0 !important;
    border-radius: 9px !important;
    background: #FFFFFF !important;
    border: none !important;
    position: relative !important;
    color: transparent !important;
    box-shadow: none !important;
    transition: transform 0.15s ease !important;
  }}
  .st-key-btn_logo button:hover {{
    transform: translateY(-1px) !important;
  }}
  .st-key-btn_logo button::before {{
    content: "";
    position: absolute;
    inset: 4px 8px;
    background-image: url("{AEROCITY_LOGO_URI}");
    background-size: contain;
    background-repeat: no-repeat;
    background-position: center;
  }}

  /* Header Circular & Icon Buttons */
  /* .st-key-X.st-key-X (the class doubled) outweighs Baseweb's own injected
     button classes on specificity, not just !important, so the navy-bar look
     actually wins instead of the native grey secondary-button fill showing
     through. */
  .st-key-btn_account.st-key-btn_account button {{
    width: 36px !important;
    height: 36px !important;
    min-height: 36px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: rgba(255, 255, 255, 0.12) !important;
    border: none !important;
    position: relative !important;
    color: transparent !important;
    box-shadow: none !important;
    transition: background 0.18s ease, transform 0.15s ease !important;
  }}
  .st-key-btn_account.st-key-btn_account button:hover {{
    background: rgba(255, 255, 255, 0.22) !important;
    transform: translateY(-1px) !important;
  }}
  .st-key-btn_account button::before {{
    content: "";
    position: absolute;
    inset: 0;
    margin: auto;
    width: 17px;
    height: 17px;
    background-size: contain;
    background-repeat: no-repeat;
    background-position: center;
    background-image: url("{ICONS['account']}");
  }}

  .st-key-btn_back button {{
    width: 34px !important;
    height: 34px !important;
    min-height: 34px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: transparent !important;
    border: none !important;
    position: relative !important;
    color: transparent !important;
    box-shadow: none !important;
  }}
  .st-key-btn_back button:hover {{
    background: rgba(255, 255, 255, 0.14) !important;
  }}
  .st-key-btn_back button::before {{
    content: "";
    position: absolute;
    inset: 0;
    margin: auto;
    width: 18px;
    height: 18px;
    background-size: contain;
    background-repeat: no-repeat;
    background-position: center;
    background-image: url("{ICONS['back']}");
  }}

  /* ── Inner Body Padding ────────────────────── */
  .st-key-home_body,
  .st-key-domain_body,
  .st-key-answer_body {{
    padding: 6px 20px 8px 20px !important;
    gap: 0 !important;
  }}
  .st-key-bottom_bar_wrap {{
    padding: 8px 20px 24px 20px !important;
    flex-shrink: 0 !important;
  }}

  /* ── Home Hero Section ─────────────────────── */
  .aero-hero {{
    margin: 2px 0 14px 0;
  }}
  .aero-hero-title {{
    font-family: 'Red Hat Display', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 30px;
    font-weight: 500;
    line-height: 1.1;
    margin: 0;
    letter-spacing: -0.4px;
  }}
  .aero-hero-title em {{
    font-style: italic;
    color: var(--aero-gold);
  }}
  .aero-hero-sub {{
    font-size: 13px;
    color: #5A6273;
    margin: 8px 0 0 0;
    line-height: 1.5;
  }}
  .aero-gold-rule {{
    width: 34px;
    height: 2px;
    background: var(--aero-gold);
    border-radius: 2px;
    margin: 16px 0 20px 0;
  }}
  .aero-sec-label {{
    font-size: 11px;
    letter-spacing: 0.9px;
    text-transform: uppercase;
    color: #8C8577;
    font-weight: 600;
    margin: 0 0 12px 0;
  }}

  /* ── Domain Cards: clean 3x2 grid, uniform half-width cards ── */
  .st-key-domain_cards {{
    display: grid !important;
    grid-template-columns: 1fr 1fr !important;
    gap: 10px !important;
  }}
  /* Every div between the grid item and the button inherits the stretched
     row height - Streamlit columns/containers don't propagate percentage
     heights through intermediate wrapper divs on their own. */
  [class*="st-key-domain_card_"] div {{
    height: 100% !important;
  }}
  [class*="st-key-domain_card_"] button {{
    display: flex !important;
    flex-direction: column !important;
    align-items: flex-start !important;
    position: relative !important;
    width: 100% !important;
    height: 100% !important;
    min-height: 110px !important;
    background: #FFFFFF !important;
    border: 1px solid var(--aero-hairline) !important;
    border-radius: 14px !important;
    padding: 14px !important;
    box-shadow: 0 3px 14px rgba(20, 41, 75, 0.04) !important;
    transition: border-color 0.16s ease, box-shadow 0.16s ease !important;
  }}
  [class*="st-key-domain_card_"] button:hover {{
    border-color: #D8CFBD !important;
    box-shadow: 0 6px 18px rgba(20, 41, 75, 0.07) !important;
  }}
  [class*="st-key-domain_card_"] button::before {{
    content: "";
    display: block;
    width: 40px;
    height: 40px !important;
    border-radius: 11px;
    background-size: 20px 20px;
    background-repeat: no-repeat;
    background-position: center;
    margin-bottom: 10px;
    flex-shrink: 0;
  }}
  /* Alignment itself is NOT set here - the global .stButton rule above owns
     it. This only sets width, so the label wraps to the card's full inside
     width instead of shrinking to its text. */
  [class*="st-key-domain_card_"] button [data-testid="stMarkdownContainer"] {{
    width: 100% !important;
  }}
  [class*="st-key-domain_card_"] button [data-testid="stMarkdownContainer"] p {{
    margin: 0 !important;
    font-size: 11.5px !important;
    line-height: 1.35 !important;
    color: #5A6273 !important;
    font-weight: 400 !important;
  }}
  [class*="st-key-domain_card_"] button [data-testid="stMarkdownContainer"] strong {{
    font-family: 'Red Hat Display', -apple-system, BlinkMacSystemFont, sans-serif !important;
    font-size: 14px !important;
    font-weight: 600 !important;
    color: var(--aero-navy) !important;
    display: block !important;
    letter-spacing: -0.1px !important;
    margin-bottom: 2px !important;
  }}

  /* Per-domain chip background + icon */
{DOMAIN_CARD_CSS}

  /* ── Domain Screen ──────────────────────────── */
  .aero-dhero {{
    display: flex;
    align-items: center;
    gap: 13px;
    margin-bottom: 4px;
  }}
  .aero-dhero-chip {{
    width: 52px;
    height: 52px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .aero-dhero-title {{
    font-family: 'Red Hat Display', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 21px;
    font-weight: 500;
    margin: 0;
    line-height: 1.2;
    color: var(--aero-navy);
  }}
  .aero-dhero-desc {{
    font-size: 12px;
    color: #5A6273;
    margin: 4px 0 0 0;
    line-height: 1.45;
  }}
  .st-key-qlist {{
    gap: 9px !important;
    margin-top: 6px !important;
  }}
  [class*="st-key-qrow_"] button {{
    position: relative !important;
    width: 100% !important;
    min-height: 0 !important;
    height: auto !important;
    background: #FFFFFF !important;
    border: 1px solid var(--aero-hairline) !important;
    border-radius: 12px !important;
    padding: 13px 40px !important;
    font-size: 13.5px !important;
    font-weight: 400 !important;
    color: #0F2342 !important;
    line-height: 1.4 !important;
    box-shadow: none !important;
    transition: border-color 0.16s ease !important;
  }}
  [class*="st-key-qrow_"] button:hover {{
    border-color: #D8CFBD !important;
  }}
  /* Alignment is NOT set here - the global .stButton rule above owns it.
     This only sets width, for correct wrapping inside the row. */
  [class*="st-key-qrow_"] button [data-testid="stMarkdownContainer"] {{
    width: 100% !important;
  }}
  [class*="st-key-qrow_"] button::before {{
    content: "";
    position: absolute;
    left: 14px;
    top: 50%;
    transform: translateY(-50%);
    width: 14px;
    height: 14px;
    background-image: url("{ICONS['sparkle_gold']}");
    background-size: contain;
    background-repeat: no-repeat;
    opacity: 0.85;
  }}
  [class*="st-key-qrow_"] button::after {{
    content: "";
    position: absolute;
    right: 14px;
    top: 50%;
    transform: translateY(-50%);
    width: 13px;
    height: 13px;
    background-image: url("{ICONS['chevron_right_line']}");
    background-size: contain;
    background-repeat: no-repeat;
  }}

  /* ── Chat Messages ─────────────────────────── */
  .st-key-chat_stream {{
    min-height: 500px !important;
    gap: 12px !important;
    padding-top: 8px !important;
    padding-bottom: 10px !important;
  }}

  /* User Bubble (right-aligned navy, matches docs/prototype.html .bub) */
  .aero-user-row {{
    display: flex;
    justify-content: flex-end;
    width: 100%;
  }}
  .aero-user-bubble {{
    background: var(--aero-navy);
    border-radius: 16px 16px 4px 16px;
    padding: 11px 16px;
    max-width: 78%;
    color: #FFFFFF;
    font-size: 13.8px;
    line-height: 1.45;
    font-weight: 400;
    box-shadow: 0 2px 8px rgba(15, 35, 66, 0.04);
    word-wrap: break-word;
  }}

  /* Assistant Row: Avatar + Bubble */
  .aero-asst-row {{
    display: flex;
    align-items: flex-start;
    gap: 10px;
    width: 100%;
    box-sizing: border-box;
    padding-right: 30px;
  }}
  .aero-avatar-circle {{
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: #FFFFFF;
    border: 1px solid #EAE4DA;
    box-shadow: 0 2px 8px rgba(15, 35, 66, 0.08);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    margin-top: 2px;
  }}
  .aero-avatar-circle img {{
    display: block;
  }}
  .aero-asst-bubble {{
    background: #FFFFFF;
    border: 1px solid #EAE4DA;
    border-radius: 16px;
    padding: 11px 16px;
    max-width: calc(100% - 44px);
    color: #18263C;
    font-size: 13.8px;
    line-height: 1.48;
    box-shadow: 0 3px 12px rgba(15, 35, 66, 0.04);
    word-wrap: break-word;
  }}
  .aero-asst-bubble p {{
    margin: 0 0 6px 0;
  }}
  .aero-asst-bubble p:last-child {{
    margin-bottom: 0;
  }}
  .aero-asst-bubble p.aero-sec-head {{
    margin: 22px 0 6px 0;
    padding-top: 16px;
    border-top: 1px solid #F1ECE4;
    font-size: 12px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: #BA8F47;
  }}
  .aero-asst-bubble p.aero-sec-head strong {{
    font-weight: 700;
  }}
  .aero-asst-bubble p.aero-sec-btn {{
    margin: 8px 0 4px 0;
  }}
  .aero-asst-bubble p.aero-sec-btn + p {{
    margin-top: 18px;
  }}
  .aero-asst-bubble p.aero-sec-btn a {{
    display: inline-block;
    padding: 5px 14px;
    border: 1px solid #BA8F47;
    border-radius: 999px;
    color: #8A6420;
    font-size: 12px;
    font-weight: 600;
    text-decoration: none;
    background: #FBF6EC;
  }}
  .aero-asst-bubble p.aero-sec-btn a:hover {{
    background: #BA8F47;
    color: #FFFFFF;
  }}
  .aero-asst-bubble a {{
    color: #BA8F47;
    font-weight: 600;
    text-decoration: underline;
  }}

  /* ── Structured Venue Recommendation Card List ─ */
  [class*="st-key-venue_group_"] {{
    margin-left: 42px !important;
    width: calc(100% - 42px) !important;
    background: #FFFFFF !important;
    border: 1px solid #EAE4DA !important;
    border-radius: 18px !important;
    box-shadow: 0 6px 22px rgba(15, 35, 66, 0.06) !important;
    overflow: hidden !important;
    gap: 0 !important;
    margin-top: -4px !important;
  }}
  [class*="st-key-venue_row_"] {{
    border-bottom: 1px solid #F1ECE4 !important;
  }}
  [class*="st-key-venue_row_"]:last-child {{
    border-bottom: none !important;
  }}
  [class*="st-key-venue_row_"] button {{
    position: relative !important;
    width: 100% !important;
    background: #FFFFFF !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 13px 38px 13px 68px !important;
    min-height: 64px !important;
    box-shadow: none !important;
    transition: background 0.15s ease !important;
  }}
  [class*="st-key-venue_row_"] button:hover {{
    background: #FCF8F1 !important;
  }}
  [class*="st-key-venue_row_"] button::before {{
    content: "";
    position: absolute;
    left: 14px;
    top: 50%;
    transform: translateY(-50%);
    width: 42px;
    height: 42px;
    border-radius: 12px;
    background-color: #F6EFE4;
    background-size: 21px 21px;
    background-repeat: no-repeat;
    background-position: center;
  }}
  [class*="st-key-venue_row_"] button::after {{
    content: "";
    position: absolute;
    right: 15px;
    top: 50%;
    transform: translateY(-50%);
    width: 16px;
    height: 16px;
    background-image: url("{ICONS['arrow_right_gold']}");
    background-size: contain;
    background-repeat: no-repeat;
  }}
  [class*="st-key-venue_row_"] button [data-testid="stMarkdownContainer"] {{
    width: 100% !important;
  }}
  [class*="st-key-venue_row_"] button [data-testid="stMarkdownContainer"] p {{
    margin: 0 !important;
    font-size: 12.2px !important;
    color: #6B7280 !important;
    line-height: 1.3 !important;
  }}
  [class*="st-key-venue_row_"] button [data-testid="stMarkdownContainer"] p:first-child {{
    margin-bottom: 1px !important;
  }}
  [class*="st-key-venue_row_"] button [data-testid="stMarkdownContainer"] strong {{
    font-size: 14px !important;
    font-weight: 700 !important;
    color: #0F2342 !important;
    display: block !important;
  }}

  /* Venue Row Icon Variants */
  [class*="st-key-venue_row_coffee"] button::before {{ background-image: url("{ICONS['coffee']}"); }}
  [class*="st-key-venue_row_dining"] button::before {{ background-image: url("{ICONS['dining']}"); }}
  [class*="st-key-venue_row_spa"] button::before {{ background-image: url("{ICONS['spa']}"); }}
  [class*="st-key-venue_row_music"] button::before {{ background-image: url("{ICONS['music']}"); }}
  [class*="st-key-venue_row_event"] button::before {{ background-image: url("{ICONS['event']}"); }}
  [class*="st-key-venue_row_meeting"] button::before {{ background-image: url("{ICONS['meeting']}"); }}
  [class*="st-key-venue_row_hotel"] button::before {{ background-image: url("{ICONS['hotel']}"); }}
  [class*="st-key-venue_row_place"] button::before {{ background-image: url("{ICONS['place']}"); }}

  /* ── Gold Follow-up Pills ──────────────────── */
  .st-key-followups_row {{
    padding: 8px 0 6px 0 !important;
    gap: 8px !important;
    flex-wrap: wrap !important;
    justify-content: center !important;
  }}
  [class*="st-key-followup_btn_"] button {{
    position: relative !important;
    background: #FFFDF9 !important;
    border: 1px solid #C89F54 !important;
    border-radius: 999px !important;
    padding: 7px 14px 7px 34px !important;
    min-height: 34px !important;
    box-shadow: 0 2px 8px rgba(186, 143, 71, 0.08) !important;
    transition: background 0.15s ease, transform 0.15s ease !important;
  }}
  [class*="st-key-followup_btn_"] button:hover {{
    background: #FAF2E4 !important;
    transform: translateY(-1px) !important;
  }}
  [class*="st-key-followup_btn_"] button::before {{
    content: "";
    position: absolute;
    left: 12px;
    top: 50%;
    transform: translateY(-50%);
    width: 15px;
    height: 15px;
    background-size: contain;
    background-repeat: no-repeat;
  }}
  [class*="st-key-followup_btn_"] button p {{
    margin: 0 !important;
    font-size: 12.2px !important;
    font-weight: 500 !important;
    color: #18263C !important;
    white-space: nowrap !important;
  }}
  [class*="st-key-followup_btn_pin"] button::before {{ background-image: url("{ICONS['pill_pin']}"); }}
  [class*="st-key-followup_btn_car"] button::before {{ background-image: url("{ICONS['pill_car']}"); }}
  [class*="st-key-followup_btn_coffee"] button::before {{ background-image: url("{ICONS['pill_coffee']}"); }}
  [class*="st-key-followup_btn_calendar"] button::before {{ background-image: url("{ICONS['pill_calendar']}"); }}
  [class*="st-key-followup_btn_music"] button::before {{ background-image: url("{ICONS['pill_music']}"); }}
  [class*="st-key-followup_btn_info"] button::before {{ background-image: url("{ICONS['pill_info']}"); }}

  /* ── Bottom Ask Pill Bar ───────────────────── */
  .st-key-ask_form {{
    margin: 0 !important;
    padding: 0 !important;
  }}
  .st-key-ask_pill_row {{
    background: #FFFFFF !important;
    border: 1px solid #DFD6C7 !important;
    border-radius: 999px !important;
    padding: 5px 5px 5px 14px !important;
    box-shadow: 0 6px 22px rgba(15, 35, 66, 0.06) !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
  }}
  .ask-sparkles {{
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .st-key-ask_input {{
    flex: 1 1 auto !important;
  }}
  .st-key-ask_input div,
  .st-key-ask_input [data-baseweb="input"],
  .st-key-ask_input [data-baseweb="base-input"] {{
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
  }}
  .st-key-ask_input input {{
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #0F2342 !important;
    font-size: 13.8px !important;
    padding: 6px 4px !important;
  }}
  .st-key-ask_input input::placeholder {{
    color: #4A5464 !important;
    opacity: 0.9 !important;
  }}
  .st-key-ask_submit.st-key-ask_submit button {{
    width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: var(--aero-navy) !important;
    border: none !important;
    color: transparent !important;
    position: relative !important;
    flex-shrink: 0 !important;
    transition: background 0.15s ease, transform 0.15s ease !important;
  }}
  .st-key-ask_submit.st-key-ask_submit button:hover {{
    background: #143361 !important;
    transform: scale(1.03) !important;
  }}
  .st-key-ask_submit button::before {{
    content: "";
    position: absolute;
    inset: 0;
    margin: auto;
    width: 18px;
    height: 18px;
    background-image: url("{ICONS['arrow_right_white']}");
    background-size: contain;
    background-repeat: no-repeat;
    background-position: center;
  }}

  /* Typing Indicator */
  .aero-typing {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 2px;
  }}
  .aero-typing span {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #BC9149;
    animation: aeroPulse 1.1s infinite ease-in-out;
  }}
  .aero-typing span:nth-child(2) {{ animation-delay: 0.18s; }}
  .aero-typing span:nth-child(3) {{ animation-delay: 0.36s; }}
  @keyframes aeroPulse {{
    0%, 80%, 100% {{ opacity: 0.28; transform: scale(0.85); }}
    40% {{ opacity: 1; transform: scale(1.1); }}
  }}
</style>
"""

# Guard so a broken/stripped stylesheet fails loudly instead of silently
# rendering the unstyled default Streamlit look (what prompted this check).
assert "--aero-navy" in _APP_CSS, "CSS injection broken: --aero-navy token missing"
assert ".stButton" in _APP_CSS, "CSS injection broken: .stButton token missing"
print(f"[app.py] injected CSS length={len(_APP_CSS)} chars, tokens present: --aero-navy, .stButton")

# _APP_CSS already includes its own <style>...</style> wrapper - passed through
# as-is, not re-wrapped.
st.markdown(_APP_CSS, unsafe_allow_html=True)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Helper: Safe Inline Formatting & Navigation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
def _format_chat_html(text: str) -> str:
    """Safely escapes text while preserving **bold**, [name](url) links, and line breaks."""
    escaped = html.escape((text or "").strip())
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)

    escaped = re.sub(r"(?<![*\w])\*([^*\n]+?)\*(?![*\w])", r"<em>\1</em>", escaped)

    def _link_repl(match):
        label, url = match.group(1), match.group(2)
        if url.startswith(("https://", "http://", "tel:", "mailto:")):
            return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{label}</a>'
        return label

    escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link_repl, escaped)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", escaped) if p.strip()]
    if not paragraphs:
        return ""
    out = []
    for p in paragraphs:
        body = p.replace(chr(10), "<br>")
        if re.fullmatch(r"<strong>[^<]*</strong>", p):
            out.append(f'<p class="aero-sec-head">{body}</p>')
        elif re.fullmatch(r"<a [^>]*>[^<]*</a>", p):
            out.append(f'<p class="aero-sec-btn">{body}</p>')
        else:
            out.append(f"<p>{body}</p>")
    return "".join(out)


def submit_question(question_text: str, domain: str = None):
    """domain: pass the domain id when the question came from a tap on that domain's
    pre-authored row, so the answer engine trusts it instead of re-guessing."""
    q = (question_text or "").strip()
    if not q:
        return
    st.session_state.messages.append({"role": "user", "content": q, "domain": domain})
    st.session_state.view = "answer"
    st.rerun()


def render_header(view: str):
    """One header, pixel-identical on every view: [back, only when view != home]
    [logo -> home] [AeroAI Concierge] ... [account]. No domain name here - the
    domain title lives in the body hero instead, so it's never shown twice."""
    with st.container(key="aero_header"):
        with st.container(
            key="header_row",
            horizontal=True,
            horizontal_alignment="distribute",
            vertical_alignment="center",
        ):
            with st.container(
                key="header_left", horizontal=True, gap="small", vertical_alignment="center", width="content"
            ):
                if view != "home":
                    if st.button(" ", key="btn_back", help="Back", width="content"):
                        if view == "answer" and st.session_state.domain:
                            st.session_state.view = "domain"
                        else:
                            st.session_state.view = "home"
                            st.session_state.domain = None
                        st.rerun()
                if st.button(" ", key="btn_logo", help="Home", width="content"):
                    st.session_state.view = "home"
                    st.session_state.domain = None
                    st.rerun()
                st.html(HEADER_BRAND_LABEL_HTML, width="content")
            st.button(" ", key="btn_account", help="Your account", width="content")
        st.html(HEADER_WAVE_HTML)


def render_bottom_ask_bar():
    with st.container(key="bottom_bar_wrap"):
        with st.form("ask_form", clear_on_submit=True, enter_to_submit=True, border=False):
            with st.container(key="ask_pill_row", horizontal=True, vertical_alignment="center", gap="small"):
                st.html(SPARKLES_HTML, width="content")
                typed = st.text_input(
                    "Ask the concierge",
                    placeholder="Ask the concierge",
                    label_visibility="collapsed",
                    key="ask_input",
                )
                submitted = st.form_submit_button(" ", key="ask_submit", width="content")
            if submitted and typed.strip():
                submit_question(typed.strip())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Main Shell Container
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
with st.container(key="aero_shell"):

    render_header(st.session_state.view)

    # shell_scroll is the ONLY scrollable region: header above and the composer
    # below both sit outside it, so they stay pinned while this area scrolls.
    scroll = st.container(key="shell_scroll")

    with scroll:
        # Separate st.empty() slots guarantee zero stale DOM nodes when switching views
        home_slot = st.empty()
        domain_slot = st.empty()
        answer_slot = st.empty()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # VIEW 1: Home
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    if st.session_state.view == "home":
        domain_slot.empty()
        answer_slot.empty()
        with home_slot.container(key="home_body"):
            st.html(
                f'<div class="aero-hero">'
                f'<h1 class="aero-hero-title">Aerocity,<br><em>at your service</em></h1>'
                f'<p class="aero-hero-sub">{html.escape(BOT_SUBTITLE)}</p>'
                f'<div class="aero-gold-rule"></div>'
                f'<p class="aero-sec-label">Where shall we start?</p>'
                f'</div>'
            )

            # Only the four grid domains show on home. Registration stays fully
            # answerable - a typed registration question still routes via
            # classify_domain and its domain screen is still reachable - it just
            # has no home-screen entry point. Nothing sits between the grid and
            # the composer.
            with st.container(key="domain_cards"):
                for d in HOME_GRID_DOMAINS:
                    label = f"**{d['title']}**\n\n{d['sub']}"
                    if st.button(label, key=f"domain_card_{d['id']}", use_container_width=True):
                        st.session_state.domain = d["id"]
                        st.session_state.view = "domain"
                        st.rerun()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # VIEW 2: Domain
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    elif st.session_state.view == "domain":
        home_slot.empty()
        answer_slot.empty()
        with domain_slot.container(key="domain_body"):
            domain = _get_domain(st.session_state.domain)
            st.html(
                '<div class="aero-dhero">'
                f'<div class="aero-dhero-chip" style="background:{domain["tint"]}">'
                f'<img src="{_domain_icon_uri(domain["path"], domain["fg"])}" width="22" height="22" alt="">'
                '</div>'
                '<div>'
                f'<h2 class="aero-dhero-title">{html.escape(domain["title"])}</h2>'
                f'<p class="aero-dhero-desc">{html.escape(domain["desc"])}</p>'
                '</div>'
                '</div>'
                '<div class="aero-gold-rule"></div>'
                '<p class="aero-sec-label">Popular requests</p>'
            )
            with st.container(key="qlist"):
                for i, q in enumerate(get_domain_questions(domain["id"])):
                    if st.button(q, key=f"qrow_{domain['id']}_{i}", use_container_width=True):
                        submit_question(q, domain=domain["id"])

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # VIEW 3: Answer / Conversation
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    else:
        home_slot.empty()
        domain_slot.empty()
        with answer_slot.container(key="answer_body"):
            with st.container(key="chat_stream"):
                if not st.session_state.messages:
                    st.html(
                        f'<div class="aero-asst-row">'
                        f'{AVATAR_BADGE_HTML}'
                        f'<div class="aero-asst-bubble">{_format_chat_html(WELCOME_MSG)}</div>'
                        f'</div>'
                    )

                for idx, msg in enumerate(st.session_state.messages):
                    if msg["role"] == "user":
                        st.html(
                            f'<div class="aero-user-row">'
                            f'<div class="aero-user-bubble">{_format_chat_html(msg["content"])}</div>'
                            f'</div>'
                        )
                    else:
                        st.html(
                            f'<div class="aero-asst-row">'
                            f'{AVATAR_BADGE_HTML}'
                            f'<div class="aero-asst-bubble">{_format_chat_html(msg["content"])}</div>'
                            f'</div>'
                        )

                        cards = msg.get("cards") or []
                        if cards:
                            with st.container(key=f"venue_group_{idx}"):
                                for c_idx, card in enumerate(cards):
                                    c_icon = card.get("icon", "place")
                                    c_title = card.get("title", "")
                                    c_sub = card.get("subtitle", "")
                                    c_label = f"**{c_title}**\n\n{c_sub}" if c_sub else f"**{c_title}**"
                                    if st.button(
                                        c_label,
                                        key=f"venue_row_{c_icon}_{idx}_{c_idx}",
                                        use_container_width=True,
                                    ):
                                        submit_question(f"Tell me more about {c_title} at Aerocity")

                pending = bool(
                    st.session_state.messages
                    and st.session_state.messages[-1]["role"] == "user"
                )
                if pending:
                    st.html(
                        f'<div class="aero-asst-row">'
                        f'{AVATAR_BADGE_HTML}'
                        f'<div class="aero-asst-bubble"><div class="aero-typing"><span></span><span></span><span></span></div></div>'
                        f'</div>'
                    )

                    user_query = st.session_state.messages[-1]["content"]
                    domain_hint = st.session_state.messages[-1].get("domain")
                    time.sleep(0.35)
                    result = find_best_answer(user_query, st.session_state.messages[:-1], domain_hint)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": result["answer"],
                        "cards": result.get("cards", []),
                        "followups": result.get("followups", DEFAULT_FOLLOWUPS),
                    })
                    st.rerun()

            latest_followups = DEFAULT_FOLLOWUPS
            for m in reversed(st.session_state.messages):
                if m["role"] == "assistant" and m.get("followups"):
                    latest_followups = m["followups"]
                    break

            with st.container(key="followups_row", horizontal=True, horizontal_alignment="center"):
                for f_idx, pill in enumerate(latest_followups[:2]):
                    p_icon = pill.get("icon", "pin")
                    p_label = pill.get("label", "")
                    if st.button(
                        p_label,
                        key=f"followup_btn_{p_icon}_{f_idx}",
                        width="content",
                    ):
                        submit_question(p_label)

    render_bottom_ask_bar()
