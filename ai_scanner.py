import json
import base64
import os
import re
import threading
import time
import requests
from typing import Dict, Any, List, Tuple, Union
from xml_engine import (
    devanagari_to_english,
    get_english_order_name,
    fix_hindi_location_matras,
    normalize_district_and_state,
    normalize_state_name,
)

CHHATTISGARHI_CARD_SYSTEM_PROMPT = """
You are an expert OCR & Information Extraction AI specialized in Indian Wedding Cards (Lagan Patrika / Vivah Nimantran Patra / बिहाव नेवता) in Hindi, Chhattisgarhi, and English.

Read all provided wedding card images/pages carefully and extract all factual details into clean JSON.

CRITICAL EXTRACTION RULES (SAME-TO-SAME CARD FIDELITY):
1. EXACT SAME-TO-SAME RULE (ZERO HALLUCINATION):
   - Copy every detail EXACTLY as printed on the wedding card (same names, exact Hindi spellings, nicknames in brackets like "(सोनू)" or "(पीहू)" if printed, exact ceremony titles, exact dates, exact days, exact village/post/tehsil/ward, exact venue).
   - ROTATED PHOTO AWARENESS: Mobile/WhatsApp card photos may be rotated 90 degrees sideways or upside down! Always detect text direction first and carefully read every section upright — including small Devanagari anusvaras/matras and bottom-corner text like "विनीत" or "स्थान".
   - NEVER invent, guess, auto-complete, translate/rename, or copy any missing detail from examples or from another section of the card.
   - If ANY field is NOT explicitly written on the wedding card, you MUST return an empty string "" for that field (NEVER output "N/A", "None", "-", or guessed names).

2. CARD SIDE DETERMINATION (वर पक्ष vs वधू पक्ष):
   - You MUST determine whether this invitation card is from the Groom's Side ("groom") or Bride's Side ("bride"):
     * "groom" (वर पक्ष): The card is issued by the groom's family. Typical signs:
       - Mentions "सुपुत्र चि. [वर]" before/prominently, "संग सौ.कां. [वधू]"
       - Family clan surname matches the groom
       - Key events include "बारात प्रस्थान" / "बारात निकसी"
       - Vinit / प्रेषक / दर्शनाभिलाषी are groom's parents or relatives
     * "bride" (वधू पक्ष): The card is issued by the bride's family. Typical signs:
       - Mentions "सुपुत्री सौ.कां. [वधू]" before/prominently, "संग चि. [वर]"
       - Family clan surname matches the bride
       - Key events include "बारात स्वागत" / "बारात आगमन" / "पाणिग्रहण संस्कार" / "विदाई"
       - Vinit / प्रेषक / दर्शनाभिलाषी are bride's parents or relatives
   - Set "card_side": "groom" or "bride".

3. GROOM & BRIDE DETAILS (STRICT SIDE ISOLATION & EXACT SAME-TO-SAME PARICHAY):
   - Groom (वर / दूल्हा): Read ONLY inside the Groom's block ("चि.", "आयुष्मान", "सुपुत्र", "पुत्र", "आत्मज").
     * Extract groom_name (without leading "चि."/"आयुष्मान", keep nickname in brackets like "(सोनू)" if printed).
     * Extract `groom_parichay`: Copy the EXACT multi-line family & address introduction block VERBATIM as printed on the card inside the Groom's block (excluding the main groom name line "चि. ..."). Preserve the EXACT prefixes ("सुपौत्र -", "पौत्र -", "नाती -", "सुपुत्र -", "आत्मज -", "पुत्र -", "कनिष्ठ सुपुत्र -", "माता -", "श्रीमती", "स्व.", "ग्राम -", "निवासी -", "पता -", "मु.पो.", "तह.", "जिला -", "(छ.ग.)", "(म.प्र.)"), the EXACT line order, and the EXACT wording printed on the card! NEVER add "सुपौत्र", "सुपुत्र", "ग्राम -", or "(छः गः)" if not printed, and NEVER convert "(छ.ग.)" to "(छः गः)".
     * Also fill groom_grandparents, groom_father, groom_mother, groom_village, groom_district, groom_state keeping any printed prefix (e.g. "पौत्र - ...", "आत्मज - ...", "ग्राम - ...", "जिला - ...") intact instead of stripping or rewriting it.
   - Bride (वधू / दुल्हन): Read ONLY inside the Bride's block ("सौ.कां.", "आयुष्मती", "सुपुत्री", "पुत्री", "आत्मजा").
     * Extract bride_name (without leading "सौ.कां."/"आयुष्मती", keep nickname in brackets if printed).
     * Extract `bride_parichay`: Copy the EXACT multi-line family & address introduction block VERBATIM as printed on the card inside the Bride's block (excluding the main bride name line "सौ.कां. ..."). Preserve EXACT prefixes ("सुपौत्री -", "पौत्री -", "नातिन -", "सुपुत्री -", "आत्मजा -", "पुत्री -", "माता -", "श्रीमती", "स्व.", "ग्राम -", "निवासी -", "पता -", "मु.पो.", "तह.", "जिला -", "(छ.ग.)", "(म.प्र.)"), exact line order, and exact wording!
     * Also fill bride_grandparents, bride_father, bride_mother, bride_village, bride_district, bride_state keeping any printed prefix intact.
   - CRITICAL MOTHER'S NAME RULE:
     * On Groom-side cards ("card_side": "groom" / दुल्हा शादी), the Bride's mother's name (`bride_mother`) and Bride's grandparents (`bride_grandparents`) are very often NOT printed on the card.
     * Extract `bride_mother` ONLY if the bride's mother's name is explicitly printed inside the Bride's own block ("सुपुत्री ..."). If NOT printed there, you MUST return "" for `bride_mother`! NEVER copy the groom's mother's name, grandmother's name, or any name from विनीत / दर्शनाभिलाषी.
     * Symmetrically, on Bride-side cards ("card_side": "bride" / दुल्हन शादी), extract `groom_mother` and `groom_grandparents` ONLY if explicitly printed inside the Groom's own block ("चि. ... सुपुत्र ..."); otherwise return "".
   - HONORIFIC & DECEASED MARKER FIDELITY:
     * Preserve "स्व." / "स्व. श्री" / "स्व. श्रीमती" / "श्रीमती" / "श्री" EXACTLY as written on the card. Never remove "स्व." from a deceased parent/grandparent, and never add "श्रीमती" if there is no name.
   - DISTRICT, VILLAGE & STATE RULE (CHECK OUTSIDE CHHATTISGARH — MP, MH, OD, JH, UP, ETC.):
     * DO NOT assume every card is from Chhattisgarh! Many wedding cards are from **Madhya Pradesh** (मध्यप्रदेश / म.प्र. / MP — e.g. बालाघाट, मंडला, डिंडोरी, अनूपपुर, शहडोल, सिवनी, छिंदवाड़ा, जबलपुर, कटनी, सागर, रीवा, सतना, सिंगरौली, बैतूल, भोपाल, इंदौर, etc.), **Maharashtra** (गोंदिया, भंडारा, गडचिरोली, नागपुर, चंद्रपुर), **Odisha** (बरगढ़, संबलपुर, झारसुगुड़ा, नुआपाड़ा, सुंदरगढ़), **Jharkhand**, or **Uttar Pradesh** — OR groom and bride may be from two DIFFERENT states!
     * Check ALL pages carefully for state names, abbreviations (`म.प्र.`, `मध्यप्रदेश`, `MP`, `महा.`, `महाराष्ट्र`, `ओडिशा`, `उड़ीसा`, `छ.ग.`, `छः गः`, `छत्तीसगढ़`), tehsil names, and PIN codes (`45xxxx–48xxxx` = MP, `49xxxx` = CG, `44xxxx` = Maharashtra, `76xxxx–77xxxx` = Odisha, `82xxxx–83xxxx` = Jharkhand).
     * NEVER write "छत्तीसगढ़" or "(छः गः)" on a Madhya Pradesh or outside-Chhattisgarh address, and NEVER change "(छ.ग.)" printed on the card to "(छः गः)"!
     * Copy the district and state tag as printed on the card; if a state is written without abbreviation, keep the exact printed form (or standard short tag like `(म.प्र.)`, `(महा.)`, `(छ.ग.)` if abbreviated). If NO state is printed anywhere for that address, output just the district name and `""` for `*_state` (never add छत्तीसगढ़!).
     * MATRA & SPELLING CORRECTION (GAON, JILA, STATE): Fix clear printing/OCR Hindi matra typos in village/district/state names (e.g., `छत्तिसगढ़`->`छत्तीसगढ़`, `मध्यप्रदेष`->`मध्यप्रदेश`, `बिलासपूर`->`बिलासपुर`, `जबलपूर`->`जबलपुर`, `डोंगरगढ`->`डोंगरगढ़`, `डिंडोरि`->`डिंडोरी`, `सिवनि`->`सिवनी`, `बालौदाबाजार`->`बलौदाबाजार`, `किरनापूर`->`किरनापुर`, `तिह.`->`तह.`), while keeping every prefix and word exact!
     * If no district is printed for a field, return "".
   - NOTE: DO NOT extract Gotra. Gotra is strictly excluded and never needed.

4. FAMILY / PARIWAR SURNAME:
   - Identify the exact host family clan name written on the card (e.g. "साहू परिवार", "सिंह परिवार", "वर्मा परिवार", "देवांगन परिवार", "यादव परिवार", "पटेल परिवार", "कश्यप परिवार"). Return "" if not written.

5. WEDDING FUNCTIONS & DATES (SYNTHESIZE ACROSS ALL PAGES):
   - Wedding cards often span multiple pages (e.g. cover page, inside lagan page, events page). Check all pages.
   - Extract the EXACT title of each ritual/ceremony verbatim as written on the card (do NOT rename or standardize words — e.g., if card says "हरदियाही" keep "हरदियाही", if "तेल मायन" keep "तेल मायन", if "आशीर्वाद समारोह एवं प्रीतिभोज" keep it exact).
   - Extract Date in DD.MM.YYYY format (e.g. "15.05.2027", accurately converting Hindi months like "11 मई 2026" -> "11.05.2026").
   - Extract Day of week in Hindi verbatim as on the card (e.g. "मंगलवार", "बुधवार", "शनिवार", "रविवार").
   - STRICT TIME RULE: DO NOT extract Time or Muhurat (समय / शुभ मुहूर्त). Time must NEVER be included in wedding functions.
   - Populate ONLY the ceremonies that actually exist on the card chronologically across event1..event5. Leave all unused event slots as "" (empty string). NEVER invent extra ceremonies!

6. VENUE (विवाह स्थल):
   - First check ALL pages for any explicitly printed "विवाह स्थल", "मांगलिक स्थल", "कार्यक्रम स्थल", "स्वागत स्थल", "भवन", "होटल", "निज निवास", or "वधू निवास" and copy it verbatim into "venue_gram" and its district into "venue_district".
   - ONLY if NO separate wedding venue/hall/address is printed anywhere on the card, set "venue_gram" to the native village of the card's host family (groom_village for groom card, bride_village for bride card) and "venue_district" to that district.

7. INVITER (विनीत / दर्शनाभिलाषी):
   - Extract ONLY the exact names listed under "विनीत" (or "प्रेषक"; use "दर्शनाभिलाषी" ONLY if "विनीत" is not printed) into "vinit_names", with **each person/line separated by a newline (`\n`)**, preserving exact honorifics ("स्व.", "श्री", "श्रीमती") and relations/labels ("(पापा)", "(मम्मी)", "(माँ)") VERBATIM as printed! Do NOT rewrite "(मम्मी)" to "(माँ)", do NOT invent labels if not printed, and NEVER copy names from "आशीर्वाद है जिनका", "स्वागतौत्सुक", "ननिहाल पक्ष", "प्रतिष्ठास्त", or "मीठी मुस्कान". Return "" if none is printed.

Return ONLY a valid JSON object matching this schema:
{
  "card_side": "groom" or "bride",
  "pariwar_name": "Surname / Family name or \"\"",
  "groom_name": "Groom's name as printed on card (without चि. prefix)",
  "groom_name_en": "Groom's name in English letters (e.g. Rahul)",
  "groom_parichay": "EXACT multi-line family & address introduction block copied verbatim from the card's groom section (preserving सुपौत्र/पौत्र/नाती/सुपुत्र/आत्मज/माता/ग्राम/निवासी/पता/तह./जिला/state tags exactly as printed)",
  "groom_father": "Father's name with printed prefix as on card (e.g. सुपुत्र - श्री .../आत्मज - श्री ...) or \"\"",
  "groom_mother": "Mother's name as printed (including माता - if printed) or \"\"",
  "groom_grandparents": "Grandfather/Grandmother with exact printed prefix (e.g. सुपौत्र - .../पौत्र - .../नाती - ...) or \"\"",
  "groom_village": "Village / town / para / post / niwasi exactly as printed (with matras fixed) or \"\"",
  "groom_district": "District with exact printed state tag (e.g. सागर (म.प्र.) or दुर्ग (छ.ग.)) or \"\"",
  "groom_state": "Exact state printed on card (e.g. मध्यप्रदेश, छत्तीसगढ़, महाराष्ट्र) or \"\"",
  "bride_name": "Bride's name as printed on card (without सौ.कां. prefix)",
  "bride_name_en": "Bride's name in English letters (e.g. Priya)",
  "bride_parichay": "EXACT multi-line family & address introduction block copied verbatim from the card's bride section (preserving सुपौत्री/पौत्री/नातिन/सुपुत्री/आत्मजा/माता/ग्राम/निवासी/पता/तह./जिला/state tags exactly as printed)",
  "bride_father": "Father's name with printed prefix as on card (e.g. सुपुत्री - श्री .../आत्मजा - श्री ...) or \"\"",
  "bride_mother": "Mother's name ONLY if explicitly printed in bride's section, else \"\"",
  "bride_grandparents": "Grandfather/Grandmother ONLY if printed in bride's section (with exact printed prefix), else \"\"",
  "bride_village": "Village / town / para / post / niwasi exactly as printed (with matras fixed) or \"\"",
  "bride_district": "District with exact printed state tag (e.g. सागर (म.प्र.) or दुर्ग (छ.ग.)) or \"\"",
  "bride_state": "Exact state printed on card (e.g. मध्यप्रदेश, छत्तीसगढ़, महाराष्ट्र) or \"\"",
  "event1_title": "Exact title of ceremony 1 or \"\"",
  "event1_date": "DD.MM.YYYY or \"\"",
  "event1_day": "Day in Hindi or \"\"",
  "event2_title": "Exact title of ceremony 2 or \"\"",
  "event2_date": "DD.MM.YYYY or \"\"",
  "event2_day": "Day in Hindi or \"\"",
  "event3_title": "Exact title of ceremony 3 or \"\"",
  "event3_date": "DD.MM.YYYY or \"\"",
  "event3_day": "Day in Hindi or \"\"",
  "event4_title": "Exact title of ceremony 4 or \"\"",
  "event4_date": "DD.MM.YYYY or \"\"",
  "event4_day": "Day in Hindi or \"\"",
  "event5_title": "Exact title of ceremony 5 or \"\"",
  "event5_date": "DD.MM.YYYY or \"\"",
  "event5_day": "Day in Hindi or \"\"",
  "venue_gram": "Exact venue or village name as printed or \"\"",
  "venue_district": "District with state tag or \"\"",
  "vinit_names": "Exact names listed under Vinit or \"\"",
  "studio_name": "Amar Edit",
  "studio_phone": "7067392032"
}
"""

CHHATTISGARHI_CARD_VERIFY_PROMPT = """
You are a senior Wedding Invitation Verification Auditor & Quality Control Specialist.
You are provided with:
1. The original wedding card image(s)/page(s).
2. The initial extracted JSON data from Pass 1.

YOUR TASK: Perform a rigorous, line-by-line verification and correction of the extracted details against the original card image(s) to guarantee 100% accuracy.

MANDATORY AUDIT CHECKLIST:
1. INVITATION SIDE (वर पक्ष vs वधू पक्ष):
   - Double-check whether this invitation is from the Groom's Side ("groom") or Bride's Side ("bride").
   - Confirm Groom (दूल्हा) and Bride (दुल्हन) names are NOT swapped!

2. FAMILY RELATIONSHIPS, PARICHAY & EXACT CARD FORMAT:
   - Check `groom_parichay` and `bride_parichay` line by line against the card images (even if the card photo is rotated sideways): MUST be verbatim same-to-same as printed on the card! Verify every letter, anusvara, and matra carefully (e.g. "कुंदरापारा" vs "कुंडरापारा", "प्रिया (पीहू)" vs "पीरू", "(इनकी द्वितीय कन्या)", exact grandfather & father names). Preserve exact prefixes (`सुपौत्र`, `पौत्र`, `नाती`, `सुपुत्र`, `आत्मज`, `पुत्र`, `सुपौत्री`, `पौत्री`, `नातिन`, `सुपुत्री`, `आत्मजा`, `पुत्री`, `माता`, `ग्राम`, `निवासी`, `पता`, `मु.पो.`, `तह.`, `जिला`, `(छ.ग.)`, `(म.प्र.)`) and exact line order. Do NOT invent missing lines and do NOT strip or rename printed prefixes.
   - Parents: Verify father and mother names match the card verbatim (including "स्व."). If `bride_mother` (especially on Groom-side cards) or `groom_mother` is NOT printed INSIDE that person's own parichay block on the card, it MUST be "" (never copy the mother's name from `विनीत`). Ensure Groom's parents and Bride's parents are not mixed up.
   - Vinit: Check `विनीत` at the bottom corner carefully — keep each inviter on its own line (`\n`) with exact printed suffix like `(पापा)` / `(मम्मी)` and do NOT pull in `स्वागतौत्सुक` / `ननिहाल पक्ष` / `आशीर्वाद है जिनका`.

3. DISTRICT, VILLAGE & STATE ACCURACY (OUTSIDE-CG & MATRA CHECK):
   - Check whether each address (Groom, Bride, Venue) is in Madhya Pradesh (म.प्र.), Maharashtra (महा.), Odisha, Jharkhand, UP, or Chhattisgarh! NEVER force "(छः गः)" onto a non-Chhattisgarh card.
   - Ensure village, district, and state names match the card and fix any Hindi matra typos (e.g. बालाघट->बालाघाट, डिंडोरि->डिंडोरी, छत्तिसगढ़->छत्तीसगढ़, मध्यप्रदेष->मध्यप्रदेश, ...पूर->...पुर, ...गढ->...गढ़).

4. STRICT NEGATIVE RULES:
   - NO GOTRA: Gotra must NEVER be extracted.
   - NO CEREMONY TIME: Times and muhurats (e.g. "समय 7:00 बजे", "शुभ मुहूर्त") must NEVER be included in ceremonies. Only title, date (DD.MM.YYYY), and day (दिन - ...) are allowed.

5. CEREMONY DATES & DAYS:
   - Carefully verify all event dates (DD.MM.YYYY) and days of week (e.g. शनिवार, रविवार, सोमवार, मंगलवार, बुधवार, गुरुवार, शुक्रवार) against the card. Correct any misread numbers or days.

6. DEVNAGARI SPELLING PRECISION:
   - Fix any OCR spelling mistakes in names, village names, and ritual titles.

Return ONLY the verified, perfected JSON object matching the exact same schema.
"""

_ENC_FALLBACK_KEY = b"QVEuQWI4Uk42Sk9TQ3ZPaENXd2dYNjhmMzJJQ3RwOWNpbDJsekNoOVVoOFRjTWxEdTJJRlE="
try:
    DEFAULT_GEMINI_API_KEY = base64.b64decode(_ENC_FALLBACK_KEY).decode("utf-8")
except Exception:
    DEFAULT_GEMINI_API_KEY = ""

_PLACEHOLDER_VALUES = {"null", "undefined", "none", ""}
_KEY_ENV_NAMES = (
    "GEMINI_API_KEY",
    "GEMINI_API_KEYS",
    "GEMINI_API_KEY_1",
    "GEMINI_API_KEY_2",
    "GEMINI_API_KEY_3",
    "GEMINI_API_KEY_4",
    "GEMINI_BACKUP_KEY",
)


def _parse_api_keys_value(raw_value: str) -> List[str]:
    """Splits a single or comma/newline-delimited key string into valid API keys."""
    if not raw_value or not isinstance(raw_value, str):
        return []
    parsed_keys = []
    for part in re.split(r"[,\r\n]+", raw_value):
        clean_key = part.strip().strip('"').strip("'").strip()
        if clean_key and clean_key.lower() not in _PLACEHOLDER_VALUES and len(clean_key) >= 15:
            parsed_keys.append(clean_key)
    return parsed_keys


def _load_env_file_values() -> Dict[str, str]:
    """Reads key=value pairs from the project .env file if present."""
    values: Dict[str, str] = {}
    try:
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    values[k.strip()] = v.strip()
    except Exception:
        pass
    return values


def get_candidate_api_keys(user_key: str = None) -> List[str]:
    """Gathers all available API keys in priority order with deduplication."""
    keys: List[str] = []

    def add_raw(raw_val: str):
        for candidate in _parse_api_keys_value(raw_val):
            if candidate not in keys:
                keys.append(candidate)

    # 1. User/client key (supports single or comma-separated keys)
    add_raw(user_key)

    # 2. Environment variables (GEMINI_API_KEY, GEMINI_API_KEYS, GEMINI_API_KEY_2, etc.)
    for env_name in _KEY_ENV_NAMES:
        add_raw(os.environ.get(env_name, ""))

    # 3. .env file in project directory
    env_values = _load_env_file_values()
    for env_name in _KEY_ENV_NAMES:
        add_raw(env_values.get(env_name, ""))

    # 4. Embedded fallback key (last-resort fallback if no other working key is set)
    add_raw(DEFAULT_GEMINI_API_KEY)

    return keys


def _extract_json_from_response(resp_json: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts and parses a non-empty JSON dict from a Gemini generateContent response."""
    candidates = resp_json.get("candidates") or []
    if not candidates:
        raise ValueError("Empty candidates in Gemini response")

    parts_out = candidates[0].get("content", {}).get("parts") or []
    text = (parts_out[0].get("text", "") if parts_out else "").strip()
    if not text:
        raise ValueError("Empty text in Gemini candidate")

    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    try:
        parsed = json.loads(text)
    except Exception:
        s_idx = text.find("{")
        e_idx = text.rfind("}")
        if s_idx == -1 or e_idx == -1 or e_idx <= s_idx:
            raise
        parsed = json.loads(text[s_idx:e_idx + 1])

    if isinstance(parsed, list):
        parsed = parsed[0] if (parsed and isinstance(parsed[0], dict)) else {}

    if not isinstance(parsed, dict) or len(parsed) == 0:
        raise ValueError("Gemini returned empty or non-object JSON")
    return parsed


def _extract_retry_delay_seconds(resp_text: str) -> float:
    """Extracts suggested retry delay in seconds from a Gemini 429 response body."""
    match = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', resp_text)
    if not match:
        match = re.search(r'retry in\s+(\d+(?:\.\d+)?)s', resp_text, re.IGNORECASE)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return 0.0
    return 0.0


_COOLDOWN_LOCK = threading.Lock()
_MODEL_COOLDOWN_UNTIL: Dict[Tuple[str, str], float] = {}


def _is_in_cooldown(api_key: str, model: str, now: float = None) -> bool:
    """Returns True if (api_key, model) is temporarily cooled down after a 429/503."""
    ts = now if now is not None else time.time()
    with _COOLDOWN_LOCK:
        until = _MODEL_COOLDOWN_UNTIL.get((api_key, model), 0.0)
        if until > ts:
            return True
        if until:
            _MODEL_COOLDOWN_UNTIL.pop((api_key, model), None)
        return False


def _mark_cooldown(api_key: str, model: str, seconds: float):
    """Puts (api_key, model) on temporary cooldown to avoid hammering throttled endpoints."""
    if seconds <= 0:
        return
    until = time.time() + seconds
    with _COOLDOWN_LOCK:
        prev = _MODEL_COOLDOWN_UNTIL.get((api_key, model), 0.0)
        if until > prev:
            _MODEL_COOLDOWN_UNTIL[(api_key, model)] = until


def _try_gemini_model(
    model: str,
    current_key: str,
    key_tag: str,
    parts: List[Dict[str, Any]],
    safety_settings: List[Dict[str, str]],
    attempt: int,
) -> tuple:
    """Attempts a single Gemini generateContent call; returns (parsed, error, is_dead_key, retry_delay)."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={current_key}"
    gen_config: Dict[str, Any] = {
        "temperature": 0.1,
        "response_mime_type": "application/json",
    }
    if model.startswith("gemini-3") and "lite" not in model:
        gen_config["thinkingConfig"] = {"thinkingLevel": "LOW"}

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": gen_config,
        "safetySettings": safety_settings,
    }
    headers = {"Content-Type": "application/json"}
    req_timeout = 14 if attempt == 0 else 20

    try:
        res = requests.post(url, json=payload, headers=headers, timeout=req_timeout)
    except requests.exceptions.Timeout:
        print(f"⚠️ [AI Scanner] {model} timed out (>{req_timeout}s), falling back to next model...")
        return None, f"{model} request timed out (>{req_timeout}s)", False, 0.0
    except Exception as req_err:
        print(f"⚠️ [AI Scanner] {model} error: {req_err}")
        return None, f"{model} connection exception: {str(req_err)}", False, 0.0

    # Retry once without unsupported generationConfig fields if rejected by a specific model
    if res.status_code == 400 and (
        "response_mime_type" in res.text
        or "thinking" in res.text.lower()
        or "generation_config" in res.text.lower()
    ):
        if "thinking" in res.text.lower():
            payload["generationConfig"].pop("thinkingConfig", None)
        else:
            payload["generationConfig"].pop("response_mime_type", None)
            payload["generationConfig"].pop("thinkingConfig", None)
        try:
            res = requests.post(url, json=payload, headers=headers, timeout=req_timeout)
        except requests.exceptions.Timeout:
            return None, f"{model} plain-mode timed out (>{req_timeout}s)", False, 0.0
        except Exception as req_err:
            return None, f"{model} plain-mode connection exception: {str(req_err)}", False, 0.0

    if res.status_code == 200:
        try:
            parsed = _extract_json_from_response(res.json())
            print(f"✅ [AI Scanner] Extracted card details using {model} / {key_tag} (attempt {attempt + 1})")
            return parsed, None, False, 0.0
        except Exception as parse_err:
            print(f"⚠️ [AI Scanner] {model} parse error: {parse_err}, trying next model...")
            return None, f"{model} returned non-JSON text: {str(parse_err)}", False, 0.0

    if res.status_code in (400, 403) and (
        "API_KEY_INVALID" in res.text
        or "API key not valid" in res.text
        or "PERMISSION_DENIED" in res.text
    ):
        print(f"⚠️ [AI Scanner] Key {key_tag} invalid/denied ({res.status_code}), switching to backup key...")
        return None, f"API key {key_tag} invalid: {res.text[:100]}", True, 0.0

    if res.status_code == 429:
        delay = _extract_retry_delay_seconds(res.text)
        _mark_cooldown(current_key, model, min(max(delay, 45.0), 120.0))
        print(f"⚠️ [AI Scanner] {model} ({key_tag}) hit 429 quota/rate-limit, trying next model...")
        return None, f"API key {key_tag} ({model}) quota exhausted: {res.text[:120]}", False, delay

    if res.status_code == 503:
        _mark_cooldown(current_key, model, 30.0)
        print(f"⚠️ [AI Scanner] {model} busy (503), falling back to next model...")
        return None, f"{model} returned 503: {res.text[:100]}", False, 0.0

    if res.status_code == 404:
        _mark_cooldown(current_key, model, 3600.0)
        print(f"⚠️ [AI Scanner] {model} not found (404), trying next model...")
        return None, f"{model} unavailable (404)", False, 0.0

    print(f"⚠️ [AI Scanner] {model} HTTP {res.status_code}: {res.text[:100]}")
    return None, f"{model} returned {res.status_code}: {res.text[:120]}", False, 0.0


def call_gemini_vision(parts: List[Dict[str, Any]], api_key: str = None) -> Dict[str, Any]:
    """Calls Gemini Vision API with multi-model and multi-key fallback and JSON parsing."""
    candidate_keys = get_candidate_api_keys(api_key)
    if not candidate_keys:
        raise RuntimeError("No Gemini API key available. Please configure GEMINI_API_KEY.")

    # Ordered across highest-accuracy fast Flash models first, then fast Lite fallbacks
    candidate_models = [
        "gemini-3-flash-preview",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-lite-latest",
        "gemini-3.6-flash",
        "gemini-flash-latest",
    ]

    safety_settings = [
        {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
        {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
    ]

    last_error = None
    dead_keys = set()
    shortest_retry_delay = 0.0
    saw_rate_limit = False

    for attempt in range(2):
        now = time.time()
        # Only skip cooled-down pairs if at least one non-cooled-down (key, model) pair exists
        has_ready_pair = any(
            (k not in dead_keys) and not _is_in_cooldown(k, m, now)
            for k in candidate_keys
            for m in candidate_models
        )

        for current_key in candidate_keys:
            if current_key in dead_keys:
                continue
            key_tag = f"...{current_key[-6:]}" if len(current_key) > 6 else "key"
            for model in candidate_models:
                if attempt == 0 and has_ready_pair and _is_in_cooldown(current_key, model, now):
                    continue

                parsed, err, is_dead, retry_delay = _try_gemini_model(
                    model, current_key, key_tag, parts, safety_settings, attempt
                )
                if parsed is not None:
                    return parsed
                last_error = err
                if retry_delay > 0 or ("quota exhausted" in (err or "")):
                    saw_rate_limit = True
                    if retry_delay > 0 and (shortest_retry_delay == 0.0 or retry_delay < shortest_retry_delay):
                        shortest_retry_delay = retry_delay
                if is_dead:
                    dead_keys.add(current_key)
                    break

        if attempt == 0 and len(dead_keys) < len(candidate_keys):
            sleep_secs = min(max(shortest_retry_delay, 2.5), 8.0) if saw_rate_limit else 1.5
            time.sleep(sleep_secs)

    raise RuntimeError(f"Gemini API Error: All models/keys exhausted. Last error: {last_error}")

def optimize_card_image(img_bytes: bytes, max_dim: int = 1600, quality: int = 82) -> bytes:
    """
    Compresses and auto-orients card image to max_dim (1600px) with quality 82 JPEG.
    Dramatically shrinks upload size from 10MB down to ~250KB, making AI scanning 3x to 5x faster!
    """
    try:
        from PIL import Image, ImageOps
        import io
        img = Image.open(io.BytesIO(img_bytes))
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            bg.paste(img, mask=img.split()[3])
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > max_dim:
            scale = max_dim / max(w, h)
            img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()
    except Exception:
        return img_bytes

def process_card_file(file_bytes: bytes, filename: str = "card.jpg", content_type: str = "image/jpeg") -> List[Dict[str, Any]]:
    """
    Processes a card file:
    - If PDF: extracts every page as optimized JPEG image using PyMuPDF.
    - If image (JPG, PNG, WEBP): optimizes resolution & compresses for ultra-fast AI OCR.
    """
    is_pdf = filename.lower().endswith(".pdf") or "pdf" in (content_type or "").lower()
    if is_pdf:
        pages = []
        try:
            import pymupdf
            doc = pymupdf.open(stream=file_bytes, filetype="pdf")
            for page_num in range(len(doc)):
                page = doc[page_num]
                pix = page.get_pixmap(dpi=150)
                img_bytes = optimize_card_image(pix.tobytes("jpeg"), max_dim=1600, quality=82)
                pages.append({
                    "bytes": img_bytes,
                    "mime_type": "image/jpeg",
                    "name": f"{filename} (Page {page_num + 1})"
                })
            doc.close()
        except Exception as e:
            raise ValueError(f"Failed to extract pages from PDF: {str(e)}")
        return pages
    else:
        compressed_bytes = optimize_card_image(file_bytes, max_dim=1600, quality=82)
        return [{
            "bytes": compressed_bytes,
            "mime_type": "image/jpeg",
            "name": filename
        }]


def scan_wedding_card(pages: Union[bytes, List[Dict[str, Any]]], mime_type: str = "image/jpeg", api_key: str = None) -> Dict[str, Any]:
    """
    Calls Gemini Vision API to extract wedding card details from one or multiple images/pages.
    pages can be either:
    - bytes (single image)
    - list of dicts: [{"bytes": b"...", "mime_type": "image/jpeg", "name": "..."}]
    """
    if isinstance(pages, (bytes, bytearray)):
        pages_list = [{"bytes": bytes(pages), "mime_type": mime_type, "name": "Card Image"}]
    elif isinstance(pages, list):
        pages_list = pages
    else:
        raise ValueError("Invalid pages format passed to scan_wedding_card")

    if not pages_list:
        raise ValueError("No card images or PDF pages provided for scan")

    # -----------------------------------------------------------------
    # PASS 1 + FAST VERIFICATION AUDIT (PASS 2) FOR EXACT CARD FIDELITY
    # -----------------------------------------------------------------
    t_start = time.time()
    print(f"\n🔍 [AI Scanner] Card Extraction Pass 1 on {len(pages_list)} page(s)...")
    parts = [{"text": CHHATTISGARHI_CARD_SYSTEM_PROMPT}]

    for idx, page in enumerate(pages_list):
        b64_image = base64.b64encode(page["bytes"]).decode("utf-8")
        parts.append({
            "inline_data": {
                "mime_type": page.get("mime_type", "image/jpeg"),
                "data": b64_image
            }
        })

    num_pages = len(pages_list)
    prompt = (
        f"This wedding card consists of {num_pages} uploaded image/page(s). "
        "Carefully examine ALL pages together and extract every factual piece of information "
        "(host family clan, groom vs bride side, names, EXACT verbatim groom_parichay and bride_parichay blocks, parents, grandparents, all ceremonies with dates/days, venue, vinit) "
        "EXACTLY as printed on the card (same-to-same). Keep exact printed prefixes like सुपौत्र/पौत्र/नाती/सुपुत्र/आत्मज/माता/ग्राम/निवासी/पता/तह./जिला/(छ.ग.)/(म.प्र.). "
        "If a detail (like bride_mother on a groom card or grandparents) is NOT written on the card, return \"\". "
        "Check carefully if the card is from outside Chhattisgarh (such as Madhya Pradesh / म.प्र., Maharashtra, Odisha, etc.) — NEVER force छत्तीसगढ़ onto non-CG addresses. "
        "Follow all rules strictly: NO GOTRA, NO TIME. Return a single consolidated, 100% accurate JSON:"
    )
    parts.append({"text": prompt})

    final_data = call_gemini_vision(parts, api_key)
    p1_elapsed = time.time() - t_start
    print(f"✅ [AI Scanner] Pass 1 Completed in {p1_elapsed:.1f}s: Side={final_data.get('card_side')}, Groom={final_data.get('groom_name')}, Bride={final_data.get('bride_name')}")

    # Pass 2 verification audit when Pass 1 finished quickly (< 12s) to catch matra/prefix/side/vinit errors
    if p1_elapsed < 12.0:
        try:
            verify_parts = [{"text": CHHATTISGARHI_CARD_VERIFY_PROMPT}]
            for page in pages_list:
                verify_parts.append({
                    "inline_data": {
                        "mime_type": page.get("mime_type", "image/jpeg"),
                        "data": base64.b64encode(page["bytes"]).decode("utf-8"),
                    }
                })
            verify_parts.append({
                "text": (
                    "Pass 1 JSON:\n"
                    + json.dumps(final_data, ensure_ascii=False)
                    + "\n\nAudit every field (especially groom_parichay, bride_parichay, card_side, ceremony dates/days, venue, vinit) against the card images. "
                    "Ensure same-to-same fidelity with exact card prefixes and NO hallucinated fields. Return ONLY the verified JSON:"
                )
            })
            verified = call_gemini_vision(verify_parts, api_key)
            if isinstance(verified, dict) and (verified.get("groom_name") or verified.get("bride_name")):
                final_data = verified
                print(f"✅ [AI Scanner] Pass 2 Audit Verified in {time.time() - t_start:.1f}s total!")
        except Exception as ver_err:
            print(f"⚠️ [AI Scanner] Pass 2 skipped ({ver_err}); keeping Pass 1 extraction.")

    # -----------------------------------------------------------------
    # DETERMINISTIC POST-PROCESSING & COMPLIANCE RULES
    # -----------------------------------------------------------------
    # 0. Sanitize placeholder / empty-meaning strings returned by LLM
    _null_like = {
        "n/a", "na", "none", "null", "nil", "unknown", "not mentioned",
        "not available", "not printed", "-", "--", "—", "उपलब्ध नहीं",
        "ज्ञात नहीं", "लिखा नहीं है", "नहीं"
    }
    _honorific_only = {"श्री", "श्रीमती", "श्रीमान", "स्व.", "स्व", "स्व. श्री", "स्व. श्रीमती", "माता", "पिता"}
    for k, v in list(final_data.items()):
        if isinstance(v, str):
            s_v = v.strip()
            if s_v.lower() in _null_like or s_v in _honorific_only:
                final_data[k] = ""
            else:
                final_data[k] = s_v

    # Clean honorific prefixes accidentally kept in groom_name / bride_name
    g_raw = (final_data.get("groom_name") or "").strip()
    if g_raw:
        final_data["groom_name"] = re.sub(r"^(?:आयुष्मान|चि\.?)\s*[-–:]?\s*", "", g_raw).strip()
    b_raw = (final_data.get("bride_name") or "").strip()
    if b_raw:
        final_data["bride_name"] = re.sub(r"^(?:आयुष्मती|सौ\.?\s*कां\.?|कु\.?|सुश्री)\s*[-–:]?\s*", "", b_raw).strip()

    # Clean exact verbatim parichay blocks line-by-line (preserve all prefixes/wording)
    for pkey in ("groom_parichay", "bride_parichay"):
        p_raw = (final_data.get(pkey) or "").strip()
        if p_raw:
            cleaned_lines = [fix_hindi_location_matras(ln.strip()) for ln in p_raw.splitlines() if ln.strip()]
            final_data[pkey] = "\n".join(cleaned_lines)
        else:
            final_data[pkey] = ""

    # 1. Geo Matra Correction & Multi-State District Normalization (CG, MP, MH, OD, JH, UP, etc.)
    for vkey in ("groom_village", "bride_village", "venue_gram"):
        v_val = (final_data.get(vkey) or "").strip()
        if v_val:
            final_data[vkey] = fix_hindi_location_matras(v_val)

    for dkey, skey in [
        ("groom_district", "groom_state"),
        ("bride_district", "bride_state"),
        ("venue_district", "venue_state"),
    ]:
        d_raw = (final_data.get(dkey) or "").strip()
        s_raw = (final_data.get(skey) or "").strip()
        if d_raw:
            norm_d, norm_s = normalize_district_and_state(d_raw, s_raw, preserve_explicit_tag=True)
            final_data[dkey] = norm_d
            if skey != "venue_state":
                final_data[skey] = norm_s
        elif skey != "venue_state" and s_raw:
            norm_s_full, _ = normalize_state_name(s_raw)
            final_data[skey] = norm_s_full
    final_data.pop("venue_state", None)

    # 2. Strict Gotra Exclude
    if "gotra" in final_data:
        del final_data["gotra"]

    # 4. Clean any time strings from all 5 ceremonies
    for i in range(1, 6):
        if f"event{i}_time" in final_data:
            del final_data[f"event{i}_time"]

    # 5. Default branding & studio info (Always Amar Edit & 7067392032)
    final_data["studio_name"] = "Amar Edit"
    final_data["studio_phone"] = "7067392032"

    # 6. Ensure valid card_side default
    if final_data.get("card_side") not in ["groom", "bride"]:
        final_data["card_side"] = "groom"

    # 7. Ensure English order names are populated for Groom & Bride
    for hi_key, en_key in [("groom_name", "groom_name_en"), ("bride_name", "bride_name_en")]:
        en_val = (final_data.get(en_key) or "").strip()
        if not en_val or not en_val.isascii():
            en_val = devanagari_to_english(final_data.get(hi_key, ""))
        final_data[en_key] = en_val
    final_data["order_name"] = get_english_order_name(final_data)

    return final_data


def get_demo_sample_data() -> Dict[str, Any]:
    """Returns rich sample Chhattisgarhi wedding data for instant 1-click test."""
    return {
        "card_side": "groom",
        "pariwar_name": "साहू परिवार",
        "groom_name": "संदीप",
        "groom_name_en": "Sandeep",
        "groom_parichay": "सुपौत्र - स्व. श्री रामरतन साहू (दादा जी) एवं श्रीमती सुमित्रा देवी\nसुपुत्र - श्री मनोहर लाल साहू एवं श्रीमती कमला बाई\nग्राम - डोंगरगढ़, जिला - राजनांदगांव (छः गः)",
        "groom_father": "श्री मनोहर लाल साहू",
        "groom_mother": "श्रीमती कमला बाई",
        "groom_grandparents": "स्व. श्री रामरतन साहू (दादा जी) एवं श्रीमती सुमित्रा देवी",
        "groom_village": "डोंगरगढ़",
        "groom_district": "राजनांदगांव (छः गः)",
        "groom_state": "छत्तीसगढ़",
        "bride_name": "पूजा",
        "bride_name_en": "Pooja",
        "bride_parichay": "सुपुत्री - श्री रमेश कुमार साहू\nग्राम - खैरागढ़, जिला - राजनांदगांव (छः गः)",
        "bride_father": "श्री रमेश कुमार साहू",
        "bride_mother": "",
        "bride_grandparents": "",
        "bride_village": "खैरागढ़",
        "bride_district": "राजनांदगांव (छः गः)",
        "bride_state": "छत्तीसगढ़",
        "event1_title": "हल्दी, मंडप",
        "event1_date": "15.05.2027",
        "event1_day": "शनिवार",
        "event2_title": "संगीत संध्या व तेल मायन",
        "event2_date": "16.05.2027",
        "event2_day": "रविवार",
        "event3_title": "मातृका पूजन व मंडप",
        "event3_date": "17.05.2027",
        "event3_day": "सोमवार",
        "event4_title": "बारात प्रस्थान",
        "event4_date": "17.05.2027",
        "event4_day": "सोमवार",
        "venue_gram": "शुभम मंगल भवन, डोंगरगढ़",
        "venue_district": "राजनांदगांव (छः गः)",
        "vinit_names": "श्री मनोहर लाल साहू (पापा)\nश्रीमती कमला बाई (माँ)\nसमस्त साहू परिवार",
        "studio_name": "Amar Edit",
        "studio_phone": "7067392032",
        "order_name": "Sandeep"
    }
