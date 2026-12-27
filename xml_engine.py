import xml.etree.ElementTree as ET
import os
import json
import re
import io
import hashlib
import zipfile
from typing import Optional, Tuple, Dict, Any
from PIL import Image, ImageOps

# Comprehensive AMS character / transliteration dictionary
AMS_MAP = {
    # Names
    'राम': 'rama',
    'नेहा': 'naeha',
    'सिंह': 'isanha',
    'वर्मा': 'vamaa_',
    'साहू': 'saahU',
    'देवांगन': 'daevaa/gana',
    'यादव': 'yaadava',
    'पटेल': 'pataela',
    'कश्यप': 'kSayapa',
    'चन्द्रकार': 'ca/dXkaara',
    'चंद्राकर': 'ca/dXkaara',
    'संदीप': 'sa/dIpa',
    'पूजा': 'pUjaa',
    'राहुल': 'raahula',
    'प्रिया': 'paXiryaa',
    'अमित': 'Aaimata',
    'सुनीता': 'saunaItaa',
    'मोहन': 'maaoHana',
    'सरिता': 'sairtaa',
    'मनोहर': 'manaaHahr',
    'कमला': 'kmlaa',
    'रमेश': 'rmaaeSa',
    'गीता': 'gaItaa',
    'लखन': 'lKna',
    'लता': 'ltaa',
    'रितेश': 'irtaeSa',
    'बिमलेश्वरी': 'ibamlaeSvarI',
    'विमलेश्वरी': 'ivamlaeSvarI',
    'लोकेश': 'laaekaeSa',
    'यामिनी': 'yaaimanaI',
    'दीपक': 'dIpka',
    'दुर्गेश': 'dugae_Sa',
    'सूरज': 'sUraja',
    'विकास': 'ivakaasa',
    'कविता': 'kivataa',
    'मनीषा': 'manaIYaa',
    'प्रियंका': 'paXirya/kaa',
    'सीमा': 'saImaa',
    'ज्योति': 'jyaaoita',
    'भूपेंद्र': 'BUpae/dX',
    'योगेश': 'yaaaegaeSa',
    'महेश': 'maHaeSa',
    'दिनेश': 'idnaeSa',
    'राकेश': 'raakaeSa',
    'अंजली': 'A/jalaI',
    'पूनम': 'pUnama',
    'आरती': 'AarataI',
    'लक्ष्मी': 'lkSmI',
    'दुर्गा': 'durgaa',
    'संतोष': 'sa/taaoYa',
    'राजेश': 'raajaeSa',
    'प्रकाश': 'paXkaaSa',
    'जितेंद्र': 'jitae/dX',
    'नीलेश': 'naIlaeSa',
    'हेमंत': 'haema/ta',
    'पंकज': 'pa/kja',
    'सोनम': 'saaonama',
    
    # Common ceremony and invitation words
    'परिवार': 'pairvaar',
    'बिहाव नेवता': 'ibahava naevataa',
    'शुभ विवाह': 'SuBa ivavaah',
    'स्नेहिल निमंत्रण': 'sneaihla inama/PaNa',
    'की ओर से': 'ik Aaer sae',
    'आयुष्मान': 'AayauVmaana',
    'आयुष्मती': 'AayauVmataI',
    'चि.': 'ica.',
    'सौ.कां.': 'saaE.ka.',
    'मांगलिक कार्यक्रम': 'maa/gailak kaya_kXma',
    'हल्दी, मंडप': 'hldI, ma/Dpa',
    'हल्दी मंडप': 'hldI, ma/Dpa',
    'हरिद्रालेपन': 'hirdXalaepna',
    'मातृका पूजन': 'maatRkaa pUjana',
    'तेल, मायन': 'taela, maayana',
    'तेल मायन': 'taela, maayana',
    'चूलमाटी': 'cUlamaatI',
    'घृतढारी': 'GRtaQaair',
    'संगीत संध्या': 'sa/gaIta sa/DXyaa',
    'महिला संगीत': 'maihlaa sa/gaIta',
    'मंडप': 'ma/Dpa',
    'मंडप छादन': 'ma/Dpa Caadana',
    'मंडपाच्छादन': 'ma/DpaaCcaadana',
    'बारात प्रस्थान': 'baarata paXsTaana',
    'बारात आगमन': 'baarata Aagamana',
    'बारात स्वागत': 'baarata svaagata',
    'बारात परघनी': 'baarata parGanI',
    'पाणिग्रहण': 'paaNaIgXRhNa',
    'पाणिग्रहण संस्कार': 'paaNaIgXRhNa sa/skaara',
    'हस्त मिलाप': 'hsta imalaapa',
    'प्रतिभोज': 'paXitaBaaoja',
    'प्रीतिभोज': 'paXIitaBaaoja',
    'आशीर्वाद समारोह': 'AaiSaIvaa_da samaaraoh',
    'विवाह स्थल': 'ivavaah sTala',
    'विनीत': 'ivanaIta',
    'दर्शनाभिलाषी': 'dSa_naaiBalaaYaI',
    'आप सभी आमंत्रित हैं': 'Aapa saBaI Aama/i~ata hO',
    'सपरिवार सादर आमंत्रित': 'sapairvaar saadra Aama/i~ata',
    'सपरिवार सादर आमंत्रित हैं': 'sapairvaar saadra Aama/i~ata hO',
}

def devanagari_to_ams(text: str) -> str:
    """Convert common Devanagari words to AMS font format if in dictionary,
    otherwise fallback to cleaned string."""
    cleaned = text.strip()
    if cleaned in AMS_MAP:
        return AMS_MAP[cleaned]
    
    for k, v in AMS_MAP.items():
        if k in cleaned:
            cleaned = cleaned.replace(k, v)
    return cleaned


NAME_EN_OVERRIDES = {
    'राहुल': 'Rahul', 'प्रिया': 'Priya', 'संदीप': 'Sandeep', 'पूजा': 'Pooja',
    'राम': 'Ram', 'नेहा': 'Neha', 'श्वेता': 'Shweta', 'विनीता': 'Vinita',
    'भागवत': 'Bhagwat', 'राकेश': 'Rakesh', 'सुरेंद्र': 'Surendra', 'हंसराज': 'Hansraj',
    'अमित': 'Amit', 'सुनील': 'Sunil', 'अमर': 'Amar', 'अजय': 'Ajay',
    'लक्ष्मी': 'Laxmi', 'लक्ष्मण': 'Laxman', 'पुर्षोत्तम': 'Purushottam',
    'पुरुषोत्तम': 'Purushottam', 'दीपक': 'Deepak', 'दुर्गेश': 'Durgesh',
    'विकास': 'Vikas', 'प्रकाश': 'Prakash', 'आकाश': 'Aakash', 'रोहित': 'Rohit',
    'मोहित': 'Mohit', 'सुमित': 'Sumit', 'अंकित': 'Ankit', 'अंकिता': 'Ankita',
    'रितेश': 'Ritesh', 'दिनेश': 'Dinesh', 'महेश': 'Mahesh', 'रमेश': 'Ramesh',
    'सुरेश': 'Suresh', 'लोकेश': 'Lokesh', 'योगेश': 'Yogesh', 'नीलेश': 'Nilesh',
    'राजेश': 'Rajesh', 'गणेश': 'Ganesh', 'धनेश': 'Dhanesh', 'मुकेश': 'Mukesh',
    'कविता': 'Kavita', 'सरिता': 'Sarita', 'सुनीता': 'Sunita', 'अनीता': 'Anita',
    'गीता': 'Geeta', 'सीता': 'Seeta', 'संगीता': 'Sangeeta', 'बिमलेश्वरी': 'Bimleshwari',
    'विमलेश्वरी': 'Vimleshwari', 'यामिनी': 'Yamini', 'प्रियंका': 'Priyanka',
    'अंजली': 'Anjali', 'अंजलि': 'Anjali', 'पूनम': 'Poonam', 'आरती': 'Aarti',
    'सोनम': 'Sonam', 'सपना': 'Sapna', 'खुशबू': 'Khushboo', 'खुशी': 'Khushi',
    'चांदनी': 'Chandni', 'चाँदनी': 'Chandni', 'काजल': 'Kajal', 'पायल': 'Payal',
    'कोमल': 'Komal', 'मनीषा': 'Manisha', 'मनीष': 'Manish', 'सीमा': 'Seema',
    'ज्योति': 'Jyoti', 'भूपेंद्र': 'Bhupendra', 'जितेंद्र': 'Jitendra',
    'महेंद्र': 'Mahendra', 'नरेंद्र': 'Narendra', 'राजेंद्र': 'Rajendra',
    'देवेंद्र': 'Devendra', 'वीरेंद्र': 'Virendra', 'धर्मेंद्र': 'Dharmendra',
    'हेमंत': 'Hemant', 'हेमन्त': 'Hemant', 'पंकज': 'Pankaj', 'पवन': 'Pawan',
    'कमल': 'Kamal', 'लखन': 'Lakhan', 'मोहन': 'Mohan', 'मनोहर': 'Manohar',
    'संतोष': 'Santosh', 'विश्वनाथ': 'Vishwanath', 'चंद्रकांत': 'Chandrakant',
    'चन्द्रकान्त': 'Chandrakant', 'आशीष': 'Ashish', 'अभिषेक': 'Abhishek',
    'आकांक्षा': 'Akanksha', 'कृष्णा': 'Krishna', 'कृष्ण': 'Krishna',
    'ऋषभ': 'Rishabh', 'सौरभ': 'Saurabh', 'गौरव': 'Gaurav', 'वैभव': 'Vaibhav',
    'पीयूष': 'Piyush', 'आयुष': 'Ayush', 'तुलेश्वर': 'Tuleshwar', 'निशा': 'Nisha',
    'ईशा': 'Isha', 'आशा': 'Asha', 'उषा': 'Usha', 'रेखा': 'Rekha',
    'मीना': 'Meena', 'रीता': 'Reeta', 'साहू': 'Sahu', 'वर्मा': 'Verma',
    'सिंह': 'Singh', 'सिन्हा': 'Sinha', 'देवांगन': 'Dewangan', 'यादव': 'Yadav',
    'पटेल': 'Patel', 'कश्यप': 'Kashyap', 'चंद्राकर': 'Chandrakar',
    'चन्द्रकार': 'Chandrakar', 'चौधरी': 'Chaudhary', 'कावरे': 'Kaware',
    'ठाकुर': 'Thakur', 'शर्मा': 'Sharma', 'तिवारी': 'Tiwari'
}

_DEVA_VOWELS_INIT = {
    'अ': 'A', 'आ': 'Aa', 'इ': 'I', 'ई': 'Ee', 'उ': 'U', 'ऊ': 'Oo',
    'ऋ': 'Ri', 'ए': 'E', 'ऐ': 'Ai', 'ओ': 'O', 'औ': 'Au'
}
_DEVA_MATRAS = {
    'ा': 'a', 'ि': 'i', 'ी': 'ee', 'ु': 'u', 'ू': 'oo',
    'ृ': 'ri', 'े': 'e', 'ै': 'ai', 'ो': 'o', 'ौ': 'au'
}
_DEVA_CONSONANTS = {
    'क': 'k', 'ख': 'kh', 'ग': 'g', 'घ': 'gh', 'ङ': 'ng',
    'च': 'ch', 'छ': 'chh', 'ज': 'j', 'झ': 'jh', 'ञ': 'ny',
    'ट': 't', 'ठ': 'th', 'ड': 'd', 'ढ': 'dh', 'ण': 'n',
    'त': 't', 'थ': 'th', 'द': 'd', 'ध': 'dh', 'न': 'n',
    'प': 'p', 'फ': 'ph', 'ब': 'b', 'भ': 'bh', 'म': 'm',
    'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'श': 'sh',
    'ष': 'sh', 'स': 's', 'ह': 'h',
    'क़': 'q', 'ख़': 'kh', 'ग़': 'gh', 'ज़': 'z', 'ड़': 'd', 'ढ़': 'dh', 'फ़': 'f',
    'य़': 'y'
}


def _transliterate_deva_word(word: str) -> str:
    clean = word.strip()
    if not clean:
        return ""
    if clean in NAME_EN_OVERRIDES:
        return NAME_EN_OVERRIDES[clean]
    if re.fullmatch(r"[A-Za-z0-9_-]+", clean):
        return clean

    units = []
    i = 0
    n = len(clean)
    while i < n:
        ch = clean[i]
        if ch in _DEVA_VOWELS_INIT:
            v = _DEVA_VOWELS_INIT[ch]
            nas = ""
            i += 1
            while i < n and clean[i] in ("ं", "ँ"):
                nas = "n"
                i += 1
            units.append(("V", v.lower() if units else v, nas))
            continue

        if ch in _DEVA_CONSONANTS:
            cons_parts = []
            while True:
                c_ch = clean[i]
                if i + 1 < n and clean[i + 1] == "़" and (c_ch + "़") in _DEVA_CONSONANTS:
                    c_rom = _DEVA_CONSONANTS[c_ch + "़"]
                    i += 2
                else:
                    c_rom = _DEVA_CONSONANTS[c_ch]
                    i += 1
                cons_parts.append(c_rom)
                if i < n and clean[i] == "्":
                    i += 1
                    if i < n and clean[i] in _DEVA_CONSONANTS:
                        continue
                    units.append(("C", "".join(cons_parts), "NONE", "", "", len(cons_parts) > 1))
                    cons_parts = []
                    break
                break
            if not cons_parts:
                continue

            cons_str = "".join(cons_parts).replace("jny", "gy")
            vowel_type = "SCHWA"
            explicit_v = "a"
            if i < n and clean[i] in _DEVA_MATRAS:
                vowel_type = "EXPLICIT"
                explicit_v = _DEVA_MATRAS[clean[i]]
                i += 1
            nas = ""
            while i < n and clean[i] in ("ं", "ँ"):
                nas = "n"
                i += 1
            if i < n and clean[i] == "ः":
                i += 1
            units.append(("C", cons_str, vowel_type, explicit_v, nas, len(cons_parts) > 1))
            continue

        if ch.isascii() and ch.isalnum():
            units.append(("V", ch, ""))
        i += 1

    out = []
    m_len = len(units)
    for idx, u in enumerate(units):
        if u[0] == "V":
            out.append(u[1] + u[2])
            continue
        _, cons, vtype, exp_v, nas, is_conj = u
        if vtype == "NONE":
            out.append(cons + nas)
        elif vtype == "EXPLICIT":
            v_out = exp_v
            if idx == m_len - 1 and not nas:
                if exp_v == "ee":
                    v_out = "i"
                elif exp_v == "oo":
                    v_out = "u"
            if nas and idx + 1 < m_len and units[idx + 1][0] == "C" and units[idx + 1][1][0] in ("p", "b", "m"):
                nas_out = "m"
            else:
                nas_out = nas
            out.append(cons + v_out + nas_out)
        else:
            if nas:
                keep = True
                nas_out = "m" if (idx + 1 < m_len and units[idx + 1][0] == "C" and units[idx + 1][1][0] in ("p", "b", "m")) else "n"
            elif idx == m_len - 1:
                keep = is_conj or (m_len == 1)
                nas_out = ""
            elif idx == 0:
                keep = True
                nas_out = ""
            else:
                next_u = units[idx + 1]
                prev_u = units[idx - 1]
                prev_has_vowel = (prev_u[0] == "V") or (prev_u[2] == "EXPLICIT") or (prev_u[2] == "SCHWA" and bool(out) and out[-1].endswith("a"))
                next_has_vowel = (next_u[0] == "V") or (next_u[2] == "EXPLICIT") or (next_u[2] == "SCHWA" and idx + 1 < m_len - 1)
                next_is_conj = (next_u[0] == "C" and bool(next_u[5]))
                keep = not (prev_has_vowel and next_has_vowel and not is_conj and not next_is_conj)
                nas_out = ""
            out.append(cons + ("a" if keep else "") + nas_out)

    res = "".join(out)
    return res[:1].upper() + res[1:] if res else ""


def devanagari_to_english(text: str) -> str:
    """Converts Hindi/Devanagari names into clean Title-Case English text."""
    raw = (text or "").strip()
    if not raw:
        return ""
    raw = re.sub(r"^(?:चि\.|सौ\.?\s*कां\.?|कु\.?|श्री|सुश्री)\s*", "", raw).strip()
    tokens = re.findall(r"[^\s/|,()]+", raw)
    converted = []
    for tok in tokens:
        if re.search(r"[\u0900-\u097F]", tok):
            w = _transliterate_deva_word(tok)
        else:
            w = re.sub(r"[^A-Za-z0-9_-]", "", tok)
        if w:
            converted.append(w)
    return " ".join(converted).strip()


def sanitize_order_filename(name: str) -> str:
    """Normalizes an English order name into a safe cross-platform filename stem."""
    cleaned = re.sub(r"[^A-Za-z0-9 _-]", "", (name or "")).strip()
    cleaned = re.sub(r"\s+", "_", cleaned).strip("_")
    return cleaned


def get_english_order_name(data: dict) -> str:
    """Returns the primary party's order/project name in clean English text."""
    card_side = (data.get("card_side") or "groom").strip().lower()
    explicit = (data.get("order_name") or "").strip()
    if explicit:
        en_explicit = devanagari_to_english(explicit) if re.search(r"[\u0900-\u097F]", explicit) else re.sub(r"[^\x20-\x7E]", "", explicit).strip()
        if en_explicit:
            return en_explicit

    en_field = "bride_name_en" if card_side == "bride" else "groom_name_en"
    explicit_side_en = (data.get(en_field) or "").strip()
    if explicit_side_en and not re.search(r"[\u0900-\u097F]", explicit_side_en):
        clean_side_en = re.sub(r"[^\x20-\x7E]", "", explicit_side_en).strip()
        if clean_side_en:
            return clean_side_en

    raw_primary = (data.get("bride_name") if card_side == "bride" else data.get("groom_name")) or ""
    converted = devanagari_to_english(raw_primary)
    if converted:
        return converted
    return "Vivah"


def adjust_functions_for_4_slots(data: dict) -> list:
    """Wrapper for backward compatibility."""
    return adjust_functions(data, target_slots=4)


def adjust_functions(data: dict, target_slots: int = 4) -> list:
    """
    Intelligently adjusts functions into the template's required slot count (e.g. 4 or 5):
    - If 5 slots: Supports 5 distinct wedding functions without merging.
    - If 4 slots: Merges 5 functions or pads fewer functions cleanly.
    """
    events = []
    
    # Check if raw array was passed from AI or UI
    if "raw_events" in data and isinstance(data["raw_events"], list) and len(data["raw_events"]) > 0:
        for ev in data["raw_events"]:
            if isinstance(ev, dict) and (ev.get("title") or ev.get("name")):
                events.append({
                    "title": ev.get("title") or ev.get("name") or "",
                    "date": ev.get("date") or "",
                    "day": ev.get("day") or "",
                    "time": ev.get("time") or ""
                })

    # Otherwise collect from event1..event5 inputs
    if len(events) == 0:
        for i in range(1, 6):
            t = data.get(f"event{i}_title", "").strip()
            d = data.get(f"event{i}_date", "").strip()
            dy = data.get(f"event{i}_day", "").strip()
            tm = data.get(f"event{i}_time", "").strip()
            if t or d:
                events.append({"title": t, "date": d, "day": dy, "time": tm})

    # Default invitation-only fallback if no events provided (never inject fake dates)
    if len(events) == 0:
        empty_slot = {
            "title": "स्नेहिल निमंत्रण",
            "date": "सपरिवार सादर आमंत्रित हैं",
            "day": "|| शुभ विवाह ||",
            "time": ""
        }
        return [dict(empty_slot) for _ in range(max(4, target_slots))]

    def _merge_event_group(evs: list) -> dict:
        if len(evs) == 1:
            return evs[0]
        titles = []
        seen_tokens = set()
        for ev in evs:
            raw_t = (ev.get("title") or "").strip()
            if not raw_t:
                continue
            sub_parts = [p.strip() for p in re.split(r"[,،/|]\s*|\s+(?:एवं|व|तथा)\s+", raw_t) if p.strip()]
            new_parts = []
            for p in sub_parts:
                if p not in seen_tokens:
                    seen_tokens.add(p)
                    new_parts.append(p)
            if new_parts:
                titles.append(", ".join(new_parts))
        dates = []
        for ev in evs:
            d = (ev.get("date") or "").strip()
            if d and d not in dates:
                dates.append(d)
        days = []
        for ev in evs:
            dy = (ev.get("day") or "").strip()
            if dy and dy not in days:
                days.append(dy)
        times = [(ev.get("time") or "").strip() for ev in evs if (ev.get("time") or "").strip()]
        return {
            "title": ", ".join(titles),
            "date": " व ".join(dates),
            "day": " व ".join(days),
            "time": times[-1] if times else ""
        }

    def _expand_events_to_slots(evs: list, needed_slots: int) -> list:
        needed = needed_slots - len(evs)
        slots = []
        splits_done = 0
        for ev in evs:
            raw_t = ev.get("title", "")
            sub_rituals = [r.strip() for r in re.split(r"[,،/|]\s*", raw_t) if r.strip()]
            if len(sub_rituals) >= 2 and splits_done < needed:
                slots.append({
                    "title": sub_rituals[0],
                    "date": ev.get("date", ""),
                    "day": ev.get("day", ""),
                    "time": ev.get("time", "")
                })
                slots.append({
                    "title": ", ".join(sub_rituals[1:]),
                    "date": ev.get("date", ""),
                    "day": ev.get("day", ""),
                    "time": ev.get("time", "")
                })
                splits_done += 1
            else:
                slots.append(ev)
        while len(slots) < needed_slots:
            slots.append({
                "title": "स्नेहिल निमंत्रण",
                "date": "सपरिवार सादर आमंत्रित हैं",
                "day": "|| शुभ विवाह ||",
                "time": ""
            })
        return slots[:needed_slots]

    def _shrink_events_to_slots(evs: list, needed_slots: int) -> list:
        work = list(evs)
        while len(work) > needed_slots:
            merged_idx = None
            for idx_w in range(len(work) - 1):
                d_a = (work[idx_w].get("date") or "").strip()
                d_b = (work[idx_w + 1].get("date") or "").strip()
                if d_a and d_a == d_b:
                    merged_idx = idx_w
                    break
            if merged_idx is not None:
                work = work[:merged_idx] + [_merge_event_group(work[merged_idx:merged_idx + 2])] + work[merged_idx + 2:]
            else:
                work = work[:-2] + [_merge_event_group(work[-2:])]
        return work[:needed_slots]

    # CASE: 2 target slots (e.g. 2-ceremony templates like Ganesh design)
    if target_slots == 2:
        if len(events) == 1:
            s1 = events[0]
            s2 = {
                "title": "स्नेहिल निमंत्रण",
                "date": "सपरिवार सादर आमंत्रित हैं",
                "day": "|| शुभ विवाह ||",
                "time": ""
            }
            return [s1, s2, s1, s1]
        if len(events) == 2:
            return [events[0], events[1], events[1], events[1]]

        distinct_dates = []
        for ev in events:
            d = (ev.get("date") or "").strip()
            if d and d not in distinct_dates:
                distinct_dates.append(d)
        if len(distinct_dates) == 2 and all((ev.get("date") or "").strip() for ev in events):
            g1 = [ev for ev in events if ev["date"].strip() == distinct_dates[0]]
            g2 = [ev for ev in events if ev["date"].strip() == distinct_dates[1]]
        else:
            g1 = events[:-1]
            g2 = [events[-1]]
        s1 = _merge_event_group(g1)
        s2 = _merge_event_group(g2)
        return [s1, s2, s2, s2]

    # CASE: 3 target slots (e.g. 3-ceremony templates like Ladka 03 or Balloon Design)
    if target_slots == 3:
        if len(events) == 3:
            return [events[0], events[1], events[2], events[2]]
        if len(events) > 3:
            work = _shrink_events_to_slots(events, 3)
            return [work[0], work[1], work[2], work[2]]
        slots = _expand_events_to_slots(events, 3)
        return [slots[0], slots[1], slots[2], slots[2]]

    # CASE: 5 target slots (e.g. 5-ceremony templates)
    if target_slots == 5:
        if len(events) >= 5:
            return events[:5]
        return _expand_events_to_slots(events, 5)

    # CASE: 4 target slots
    if len(events) >= 5:
        return _shrink_events_to_slots(events, 4)
    if len(events) == 4:
        return events[:4]
    return _expand_events_to_slots(events, 4)


def clean_relation_prefix(name_str: str, prefixes: list) -> str:
    """Strips duplicate relation prefixes so standard honorifics can be cleanly formatted."""
    s = (name_str or "").strip()
    for p in prefixes:
        s = re.sub(rf"^{p}\s*[-–:]?\s*", "", s, flags=re.IGNORECASE).strip()
    return s


_STATE_PATTERNS = [
    (re.compile(r"^(?:छत्तीसगढ़|छत्तीसगढ|छत्तिसगढ़|छत्तिसगढ|छतीसगढ़|छतीसगढ|छत्तीशगढ़|छत्तिशगढ़|छतिसगढ़|छ\.?\s*ग\.?|छः\s*गः|छ०\s*ग०|cg|c\.g\.|chhattisgarh)$", re.IGNORECASE), ("छत्तीसगढ़", "(छः गः)")),
    (re.compile(r"^(?:मध्य\s*प्रदेश|मध्यप्रदेष|मध्य\s*प्रदेष|मधयप्रदेश|मघ्यप्रदेश|मद्य\s*प्रदेश|म\.?\s*प्र\.?|एम\.?\s*पी\.?|एमपी|mp|m\.p\.|madhya\s*pradesh)$", re.IGNORECASE), ("मध्यप्रदेश", "(म.प्र.)")),
    (re.compile(r"^(?:महाराष्ट्र|महाराष्ट|महराष्ट्र|महाराष्ट्|महा\.?|mh|m\.h\.|maharashtra)$", re.IGNORECASE), ("महाराष्ट्र", "(महा.)")),
    (re.compile(r"^(?:ओडिशा|उड़ीसा|उडीसा|ओडीसा|उडिशा|ओदिसा|odisha|orissa|od|or)$", re.IGNORECASE), ("ओडिशा", "(ओडिशा)")),
    (re.compile(r"^(?:झारखण्ड|झारखंड|झारखंड़|झारखन्ड|jharkhand|jh)$", re.IGNORECASE), ("झारखण्ड", "(झारखण्ड)")),
    (re.compile(r"^(?:उत्तर\s*प्रदेश|उतर\s*प्रदेश|उत्तर\s*प्रदेष|उ\.?\s*प्र\.?|up|u\.p\.|uttar\s*pradesh)$", re.IGNORECASE), ("उत्तर प्रदेश", "(उ.प्र.)")),
    (re.compile(r"^(?:बिहार|bihar|br)$", re.IGNORECASE), ("बिहार", "(बिहार)")),
    (re.compile(r"^(?:राजस्थान|राज\.?|rajasthan|rj)$", re.IGNORECASE), ("राजस्थान", "(राजस्थान)")),
    (re.compile(r"^(?:तेलंगाना|telangana|ts|tg)$", re.IGNORECASE), ("तेलंगाना", "(तेलंगाना)")),
    (re.compile(r"^(?:आंध्र\s*प्रदेश|आन्ध्र\s*प्रदेश|andhra\s*pradesh|ap)$", re.IGNORECASE), ("आंध्र प्रदेश", "(आं.प्र.)")),
    (re.compile(r"^(?:पश्चिम\s*बंगाल|प\.?\s*बं\.?|west\s*bengal|wb)$", re.IGNORECASE), ("पश्चिम बंगाल", "(प.बं.)")),
    (re.compile(r"^(?:गुजरात|gujarat|gj)$", re.IGNORECASE), ("गुजरात", "(गुजरात)")),
    (re.compile(r"^(?:दिल्ली|नई\s*दिल्ली|delhi|new\s*delhi|dl)$", re.IGNORECASE), ("दिल्ली", "(दिल्ली)")),
]

_GEO_SPELLING_FIXES = {
    # State typos
    "छत्तिसगढ़": "छत्तीसगढ़", "छत्तीसगढ": "छत्तीसगढ़", "छत्तिसगढ": "छत्तीसगढ़",
    "छतीसगढ़": "छत्तीसगढ़", "छतीसगढ": "छत्तीसगढ़", "छत्तीशगढ़": "छत्तीसगढ़",
    "छत्तिशगढ़": "छत्तीसगढ़", "छतिसगढ़": "छत्तीसगढ़",
    "मध्यप्रदेष": "मध्यप्रदेश", "मधयप्रदेश": "मध्यप्रदेश", "मघ्यप्रदेश": "मध्यप्रदेश",
    "मद्यप्रदेश": "मध्यप्रदेश", "महाराष्ट": "महाराष्ट्र", "महराष्ट्र": "महाराष्ट्र",
    "उडीसा": "ओडिशा", "ओडीसा": "ओडिशा", "उडिशा": "ओडिशा", "ओदिसा": "ओडिशा",
    "झारखंड़": "झारखण्ड", "झारखन्ड": "झारखण्ड", "उतर": "उत्तर",
    # Common address/village words
    "तिह.": "तह.", "तहसिल": "तहसील", "पोष्ट": "पोस्ट", "निवाश": "निवास",
    "मन्दिर": "मंदिर", "गराम": "ग्राम", "जीला": "जिला",
    # Chhattisgarh districts & towns
    "बालौदाबाजार": "बलौदाबाजार", "बलोदाबाजार": "बलौदाबाजार",
    "बलौदा बाजार": "बलौदाबाजार", "बलौदाबाजार-भाटापारा": "बलौदाबाजार-भाटापारा",
    "राजनंदगांव": "राजनांदगांव", "राजनादगांव": "राजनांदगांव", "राजनांदगाँव": "राजनांदगांव",
    "कोंडागाँव": "कोंडागांव", "कोण्डागांव": "कोंडागांव", "कोण्डागाँव": "कोंडागांव", "कोन्डागांव": "कोंडागांव",
    "कविरधाम": "कबीरधाम", "कवरधा": "कवर्धा", "बीलासपुर": "बिलासपुर", "बिलाशपुर": "बिलासपुर",
    "महासमुन्द": "महासमुंद", "महासमुद": "महासमुंद", "महासमूंद": "महासमुंद",
    "गोरेला": "गौरेला", "पेन्ड्रा": "पेंड्रा", "अम्बिकापुर": "अंबिकापुर",
    "मनेंद्रगढ़": "मनेन्द्रगढ़", "नारायनपुर": "नारायणपुर", "सुरजपुर": "सूरजपुर",
    "कांकर": "कांकेर", "काँकेर": "कांकेर", "जसपुर": "जशपुर",
    "बेमेत्रा": "बेमेतरा", "बेमेतारा": "बेमेतरा",
    "दन्तेवाड़ा": "दंतेवाड़ा", "दंतेवाडा": "दंतेवाड़ा",
    "जाँजगीर": "जांजगीर", "जांजगिर": "जांजगीर", "चाँपा": "चांपा",
    "बैंकुठपुर": "बैकुंठपुर", "बैकुण्ठपुर": "बैकुंठपुर",
    "खैरागढ": "खैरागढ़", "डोंगरगढ": "डोंगरगढ़", "सारंगढ": "सारंगढ़",
    "नवागाव": "नवागांव", "नवागाँव": "नवागाँव", "भिलाइ": "भिलाई",
    # Madhya Pradesh districts & towns
    "बालघाट": "बालाघाट", "बालाघट": "बालाघाट", "बालाधाट": "बालाघाट",
    "डिंडोरि": "डिंडोरी", "डिन्डोरी": "डिंडोरी", "डिंडौरी": "डिंडोरी", "डिन्दौरी": "डिंडोरी",
    "मण्डला": "मंडला", "मंदला": "मंडला",
    "अनुपपुर": "अनूपपुर", "अनूपपूर": "अनूपपुर", "अनुपपूर": "अनूपपुर",
    "सहडोल": "शहडोल", "शहड़ोल": "शहडोल",
    "सीवनी": "सिवनी", "सिवनि": "सिवनी",
    "छिन्दवाड़ा": "छिंदवाड़ा", "छिंदवाडा": "छिंदवाड़ा", "छिंदवाड़ा": "छिंदवाड़ा",
    "सिंगरोली": "सिंगरौली", "सिगरौली": "सिंगरौली",
    "सिधी": "सीधी", "रिवा": "रीवा", "सत्ना": "सतना", "कटनि": "कटनी",
    "नरसिहपुर": "नरसिंहपुर", "बेतूल": "बैतूल", "बैतुल": "बैतूल",
    "इन्दौर": "इंदौर", "इंदोर": "इंदौर", "उज्जेन": "उज्जैन", "उजैन": "उज्जैन",
    "ग्वालीयर": "ग्वालियर", "ग्वालयर": "ग्वालियर", "भौपाल": "भोपाल",
    "छत्तरपुर": "छतरपुर", "टिकमगढ़": "टीकमगढ़", "टीकमगढ": "टीकमगढ़",
    "खरगौन": "खरगोन", "खण्डवा": "खंडवा", "खन्डवा": "खंडवा",
    "बडवानी": "बड़वानी", "बड़वानि": "बड़वानी", "पांढुर्णा": "पांढुर्ना", "पांढूरना": "पांढुर्ना",
    "वारासिवनी": "वारासिवनी", "वारासिवनि": "वारासिवनी", "किरनापूर": "किरनापुर",
    "बिरसा": "बिरसा", "लांजी": "लांजी", "लाँजी": "लांजी",
    # Maharashtra / Odisha / Jharkhand districts
    "गोन्दिया": "गोंदिया", "गोंदीया": "गोंदिया", "भण्डारा": "भंडारा",
    "गडचिरौली": "गडचिरोली", "गड़चिरोली": "गडचिरोली", "चन्द्रपुर": "चंद्रपुर",
    "सम्भलपुर": "संबलपुर", "सम्बलपुर": "संबलपुर",
    "झारसुगुडा": "झारसुगुड़ा", "झारसुगड़ा": "झारसुगुड़ा",
    "नुआपाडा": "नुआपाड़ा", "नुआपाड़ा": "नुआपाड़ा", "बरगढ": "बरगढ़",
    "सीमडेगा": "सिमडेगा",
}

CG_DISTRICTS_AND_TOWNS = {
    "रायपुर", "दुर्ग", "भिलाई", "बालोद", "बेमेतरा", "कबीरधाम", "कवर्धा",
    "राजनांदगांव", "खैरागढ़", "खैरागढ़-छुईखदान-गंडई", "डोंगरगढ़", "डोंगरगांव",
    "मोहला-मानपुर", "मोहला-मानपुर-अंबागढ़ चौकी", "बिलासपुर", "कोरबा",
    "जांजगीर", "चांपा", "जांजगीर-चांपा", "सक्ती", "रायगढ़", "सारंगढ़",
    "सारंगढ़-बिलाईगढ़", "मुंगेली", "गौरेला", "पेंड्रा", "मरवाही",
    "गौरेला-पेंड्रा-मरवाही", "गौरेला पेंड्रा मरवाही", "सरगुजा", "अंबिकापुर",
    "सूरजपुर", "बलरामपुर", "बलरामपुर-रामानुजगंज", "रामानुजगंज", "कोरिया",
    "बैकुंठपुर", "मनेन्द्रगढ़", "मनेन्द्रगढ़-चिरमिरी-भरतपुर", "चिरमिरी", "जशपुर",
    "धमतरी", "महासमुंद", "गरियाबंद", "बलौदाबाजार", "भाटापारा",
    "बलौदाबाजार-भाटापारा", "बस्तर", "जगदलपुर", "कोंडागांव", "कांकेर",
    "नारायणपुर", "दंतेवाड़ा", "सुकमा", "बीजापुर", "तखतपुर", "अकलतरा",
    "दल्लीराजहरा", "कुरूद", "नगरी", "सरायपाली", "बसना", "पिथौरा", "राजिम",
}

MP_DISTRICTS_AND_TOWNS = {
    "बालाघाट", "मंडला", "डिंडोरी", "अनूपपुर", "शहडोल", "उमरिया", "सिवनी",
    "छिंदवाड़ा", "पांढुर्ना", "जबलपुर", "कटनी", "नरसिंहपुर", "दमोह", "पन्ना",
    "सागर", "रीवा", "सतना", "मैहर", "मऊगंज", "सीधी", "सिंगरौली", "छतरपुर",
    "टीकमगढ़", "निवाड़ी", "बैतूल", "नर्मदापुरम", "होशंगाबाद", "हरदा", "भोपाल",
    "विदिशा", "रायसेन", "सीहोर", "राजगढ़", "इंदौर", "उज्जैन", "देवास", "धार",
    "रतलाम", "मंदसौर", "नीमच", "शाजापुर", "आगर मालवा", "खरगोन", "खंडवा",
    "बुरहानपुर", "बड़वानी", "झाबुआ", "अलीराजपुर", "ग्वालियर", "शिवपुरी",
    "गुना", "अशोकनगर", "दतिया", "मुरैना", "भिंड", "श्योपुर",
    # Common border MP towns/tehsils
    "लांजी", "किरनापुर", "बैहर", "परसवाड़ा", "वारासिवनी", "कटंगी", "बिरसा",
    "मलाजखंड", "अमरकंटक", "बिछिया", "नैनपुर", "शहपुरा", "बजाग", "करंजिया",
    "चौरई", "लखनादौन", "घंसौर", "पुष्पराजगढ़", "जैतहरी", "कोतमा", "बिजुरी",
    "बुढ़ार", "ब्यौहारी", "केवलारी", "बरघाट", "सौंसर",
}

MH_DISTRICTS_AND_TOWNS = {
    "गोंदिया", "भंडारा", "गडचिरोली", "नागपुर", "चंद्रपुर", "अमरावती",
    "वर्धा", "यवतमाल", "अकोला", "वाशिम", "बुलढाणा", "पुणे", "मुंबई", "ठाणे",
    "नाशिक", "आमगांव", "सालेकसा", "देवरी", "अर्जुनी मोरगांव", "तिरोरा",
}

OD_DISTRICTS_AND_TOWNS = {
    "बरगढ़", "संबलपुर", "झारसुगुड़ा", "नुआपाड़ा", "कालाहांडी", "सुंदरगढ़",
    "बलांगीर", "कोरापुट", "नवरंगपुर", "मलकानगिरी", "राउरकेला", "भवानीपटना",
    "पदम्पुर", "सोनपुर", "बौध", "कटक", "भुवनेश्वर", "पुरी",
}

JH_DISTRICTS_AND_TOWNS = {
    "सिमडेगा", "गुमला", "लातेहार", "गढ़वा", "पलामू", "रांची", "लोहरदगा",
    "खूंटी", "चाईबासा", "जमशेदपुर", "धनबाद", "बोकारो", "हजारीबाग",
}

UP_DISTRICTS_AND_TOWNS = {
    "सोनभद्र", "मिर्जापुर", "प्रयागराज", "वाराणसी", "चंदौली", "जौनपुर",
    "गोरखपुर", "लखनऊ", "कानपुर", "अयोध्या", "झांसी", "आगरा",
}


def fix_hindi_location_matras(text: str) -> str:
    """Fixes common Hindi matra/spelling mistakes in village, tehsil, district, and state names."""
    s = (text or "").strip()
    if not s:
        return ""
    s = re.sub(r"\s+", " ", s).strip()
    # Fix missing nukta on गढ -> गढ़ at word end
    s = re.sub(r"([\u0900-\u097F])गढ(?=$|[\s,.)/-])", r"\1गढ़", s)
    # Fix missing nukta on वाडा/वाड़ा -> वाड़ा at word end
    s = re.sub(r"([\u0900-\u097F])वा(?:डा|ड़ा)(?=$|[\s,.)/-])", r"\1वाड़ा", s)
    # Fix long 'ू' in -पूर -> -पुर (standard Hindi place suffix takes short 'ु')
    s = re.sub(
        r"([\u0900-\u097F]{2,})पूर(?=$|[\s,.)/-])",
        lambda m: m.group(0) if m.group(0) in {"भरपूर", "कस्तूर"} else f"{m.group(1)}पुर",
        s,
    )
    # Apply dictionary spelling/matra fixes token-by-token preserving separators
    for wrong, right in _GEO_SPELLING_FIXES.items():
        if wrong in s:
            s = re.sub(
                rf"(?<![\u0900-\u097F]){re.escape(wrong)}(?![\u0900-\u097F])",
                right,
                s,
            )
    return s.strip()


def normalize_state_name(state_str: str) -> Tuple[str, str]:
    """Maps a state string or abbreviation (with typos) to (canonical_full_state, short_tag)."""
    raw = fix_hindi_location_matras((state_str or "").strip().strip("()[]").strip())
    if not raw:
        return "", ""
    for pat, (full_name, tag) in _STATE_PATTERNS:
        if pat.match(raw):
            return full_name, tag
    return raw, f"({raw})"


def _detect_state_from_district_name(base_dist: str) -> Tuple[str, str]:
    """Detects unambiguous Indian state for well-known CG / MP / MH / OD / JH / UP districts."""
    clean = fix_hindi_location_matras(base_dist).strip()
    tokens = [t.strip() for t in re.split(r"[\s,/-]+", clean) if t.strip()]
    candidates = [clean] + tokens
    for c in candidates:
        if c in MP_DISTRICTS_AND_TOWNS:
            return "मध्यप्रदेश", "(म.प्र.)"
        if c in MH_DISTRICTS_AND_TOWNS:
            return "महाराष्ट्र", "(महा.)"
        if c in OD_DISTRICTS_AND_TOWNS:
            return "ओडिशा", "(ओडिशा)"
        if c in JH_DISTRICTS_AND_TOWNS:
            return "झारखण्ड", "(झारखण्ड)"
        if c in UP_DISTRICTS_AND_TOWNS:
            return "उत्तर प्रदेश", "(उ.प्र.)"
    for c in candidates:
        if c in CG_DISTRICTS_AND_TOWNS:
            return "छत्तीसगढ़", "(छः गः)"
    return "", ""


def normalize_district_and_state(district_raw: str, state_raw: str = "", preserve_explicit_tag: bool = False) -> Tuple[str, str]:
    """
    Normalizes district + state accurately across CG and outside-CG cards (MP, MH, OD, JH, UP, etc.).
    Fixes matra mistakes, preserves non-CG states, blocks erroneous Chhattisgarh tags on MP/outside-CG cards,
    and optionally keeps an explicit parenthetical state tag verbatim (e.g. "(छ.ग.)" or "(म.प्र.)").
    Returns: (formatted_district, canonical_state)
    """
    d = re.sub(r"^जिला\s*[-–:]?\s*", "", (district_raw or "").strip()).strip()
    s_full_in, s_tag_in = normalize_state_name(state_raw)
    if not d:
        return "", s_full_in

    explicit_state_full, explicit_state_tag, raw_paren_tag = "", "", ""
    base_dist = d

    # 1. Check trailing parenthetical tag, e.g. "(म.प्र.)", "(छ.ग.)", "(मध्य प्रदेश)"
    paren_m = re.search(r"\(([^)]+)\)\s*$", d)
    if paren_m:
        tag_inner = paren_m.group(1).strip()
        cand_full, cand_tag = normalize_state_name(tag_inner)
        # Only treat parenthetical as state if it matches a known state or is clearly a state abbreviation
        known_states = {"छत्तीसगढ़", "मध्यप्रदेश", "महाराष्ट्र", "ओडिशा", "झारखण्ड", "उत्तर प्रदेश", "बिहार", "राजस्थान", "तेलंगाना", "आंध्र प्रदेश", "पश्चिम बंगाल", "गुजरात", "दिल्ली"}
        if cand_full in known_states or "." in tag_inner or len(tag_inner) <= 6:
            explicit_state_full, explicit_state_tag = cand_full, cand_tag
            raw_paren_tag = fix_hindi_location_matras(f"({tag_inner})")
            base_dist = d[:paren_m.start()].strip(" ,-")

    # 2. Check trailing non-parenthetical state name, e.g. "बालाघाट, मध्य प्रदेश" or "बालाघाट म.प्र."
    if not explicit_state_full:
        tail_m = re.search(
            r"[\s,\-]+("
            r"छत्तीसगढ़|छत्तीसगढ|छत्तिसगढ़|छतीसगढ़|छ\.?\s*ग\.?|छः\s*गः|"
            r"मध्य\s*प्रदेश|मध्यप्रदेष|मध्य\s*प्रदेष|मधयप्रदेश|म\.?\s*प्र\.?|एम\.?\s*पी\.?|MP|M\.P\.|"
            r"महाराष्ट्र|महाराष्ट|महा\.?|MH|"
            r"ओडिशा|उड़ीसा|उडीसा|ओडीसा|Odisha|Orissa|"
            r"झारखण्ड|झारखंड|Jharkhand|"
            r"उत्तर\s*प्रदेश|उ\.?\s*प्र\.?|UP|U\.P\.|"
            r"बिहार|राजस्थान|तेलंगाना|गुजरात"
            r")\.?\s*$",
            base_dist,
            re.IGNORECASE,
        )
        if tail_m:
            explicit_state_full, explicit_state_tag = normalize_state_name(tail_m.group(1))
            base_dist = base_dist[:tail_m.start()].strip(" ,-")

    base_dist = fix_hindi_location_matras(base_dist)
    inferred_full, inferred_tag = _detect_state_from_district_name(base_dist)

    # Resolve final state:
    # - Unambiguous non-CG district ALWAYS overrides erroneous "छत्तीसगढ़"
    if inferred_full and inferred_full != "छत्तीसगढ़":
        if explicit_state_full == "छत्तीसगढ़" or (not explicit_state_full and s_full_in == "छत्तीसगढ़"):
            final_full, final_tag = inferred_full, inferred_tag
        elif explicit_state_full:
            final_full, final_tag = explicit_state_full, explicit_state_tag
        elif s_full_in:
            final_full, final_tag = s_full_in, s_tag_in
        else:
            # Card did not write a state at all for this non-CG district: keep clean without forcing Chhattisgarh
            final_full, final_tag = inferred_full, ""
    elif explicit_state_full:
        final_full, final_tag = explicit_state_full, explicit_state_tag
    elif s_full_in:
        final_full, final_tag = s_full_in, s_tag_in
    elif inferred_full == "छत्तीसगढ़":
        final_full, final_tag = inferred_full, inferred_tag
    else:
        final_full, final_tag = "", ""

    if preserve_explicit_tag and raw_paren_tag and explicit_state_full and final_full == explicit_state_full:
        final_tag = raw_paren_tag

    formatted_dist = f"{base_dist} {final_tag}".strip() if (base_dist and final_tag) else base_dist
    return formatted_dist, final_full


def format_cg_district(district: str, state: str = "", preserve_explicit_tag: bool = False) -> str:
    """Formats district with accurate state tag (supports CG and all outside-CG states like MP, MH, OD, JH)."""
    formatted_dist, _ = normalize_district_and_state(district, state, preserve_explicit_tag=preserve_explicit_tag)
    return formatted_dist


def format_inline_location(loc_parts: list, max_line_len: int = 42) -> str:
    """Joins village/district parts on one line when compact, or wraps cleanly across lines if long."""
    joined = ", ".join(loc_parts)
    return "\n".join(loc_parts) if len(joined) > max_line_len else joined


def format_village_line(village: str) -> str:
    """Formats village/address without duplicating an existing location prefix."""
    v = (village or "").strip()
    if not v:
        return ""
    loc_prefixes = (
        "ग्राम", "पता", "मु.", "पो.", "वार्ड", "नगर", "शहर",
        "मोहल्ला", "कॉलोनी", "निवास", "निज निवास", "वधू निवास", "वर निवास",
        "स्थल", "स्थान", "तह.", "तहसील", "थाना", "साकिन", "हॉल मुकाम", "ब्लॉक",
    )
    if any(v.startswith(p) for p in loc_prefixes):
        return v
    return f"ग्राम - {v}"


def format_venue_line(venue_gram: str) -> str:
    """Formats wedding venue preserving निवास/ग्राम/स्थल prefixes accurately."""
    vg = (venue_gram or "").strip()
    if not vg:
        return ""
    raw_prefixes = (
        "ग्राम", "स्थल", "स्थान", "पता", "निज निवास", "वधू निवास", "वर निवास",
        "कन्या निवास", "निवास स्थान", "मु.", "पो.", "वार्ड", "तह.", "तहसील", "साकिन"
    )
    if any(vg.startswith(p) for p in raw_prefixes):
        return vg
    venue_keywords = (
        "भवन", "होटल", "लॉन", "मंदिर", "परिसर", "वाटिका", "पैलेस", "सदन",
        "रिसॉर्ट", "धर्मशाला", "मैरिज", "गार्डन", "हॉल", "केंद्र", "फार्म", "चौक", "निवास"
    )
    if any(k in vg for k in venue_keywords):
        return f"स्थल - {vg}"
    return f"ग्राम - {vg}"


def format_district_line(district: str) -> str:
    """Formats district cleanly without duplicating 'जिला -'."""
    d = re.sub(r"^जिला\s*[-–:]?\s*", "", (district or "").strip()).strip()
    return f"जिला - {d}" if d else ""


_LATIN_ONLY_FONT_MARKERS = (
    "Handycheera",
    "Pink Santa",
    "SantioleScript",
    "hidayatullah",
    "Great Vibes",
    "Lobster",
    "Crimson Text",
    "Acme",
    "Merriweather",
    "Roboto",
)

_PARICHAY_ADDR_PREFIXES = (
    "ग्राम", "पता", "निवासी", "निवास", "निज निवास", "वर निवास", "वधू निवास",
    "कन्या निवास", "मु.", "पो.", "तह.", "तहसील", "थाना", "ब्लॉक", "जिला",
    "साकिन", "हॉल मुकाम", "वार्ड", "मोहल्ला", "कॉलोनी", "नगर",
)

_GRANDPARENT_RELATION_PREFIXES = (
    "सुपौत्र", "पौत्र", "प्रपौत्र", "परपौत्र", "नाती", "नाति", "दोहिता",
    "दादा", "दादी", "नाना", "नानी", "सुपौत्री", "पौत्री", "प्रपौत्री", "परपौत्री", "नातिन", "दोहिती",
)

_PARENT_RELATION_PREFIXES = (
    "सुपुत्र", "पुत्र", "आत्मज", "सुत", "सुपुत्री", "पुत्री", "आत्मजा", "सुता", "माता", "पिता",
)


def _starts_with_prefix(line: str, prefixes: tuple) -> bool:
    """Returns True when a Hindi line already begins with one of the known card prefixes."""
    s = (line or "").strip()
    return any(re.match(rf"^{re.escape(p)}(?:\b|[\s\-–:/,.]|$)", s) for p in prefixes)


def _is_parichay_address_line(line: str) -> bool:
    """Identifies address/location lines inside a verbatim parichay block when a template uses a separate address layer."""
    s = (line or "").strip()
    if not s:
        return False
    if _starts_with_prefix(s, _PARICHAY_ADDR_PREFIXES):
        return True
    if _starts_with_prefix(s, _GRANDPARENT_RELATION_PREFIXES) or _starts_with_prefix(s, _PARENT_RELATION_PREFIXES):
        return False
    if re.match(r"^(?:\(|स्व\.|श्री|श्रीमती|माता|पिता)", s):
        return False
    if re.search(r"\((?:छ\.?\s*ग\.?|छः\s*गः|म\.?\s*प्र\.?|महा\.?|ओडिशा|झारखण्ड|उ\.?\s*प्र\.?|MP|CG|MH|UP)\)", s, re.IGNORECASE):
        return True
    return bool(re.search(r"(?:नगर|पारा|टोला|बस्ती|कॉलोनी|मोहल्ला|वार्ड|तह\.?|तहसील|थाना|ब्लॉक|जिला|ग्राम|रोड|मार्ग|चौक)", s))


def _ensure_hindi_font_if_needed(text_elem, text_val: str, unicode_font: str) -> None:
    """Switches Latin-only or AMS fonts to a Devanagari-safe Unicode font when Hindi text is written."""
    if not text_val or not re.search(r"[\u0900-\u097F]", text_val):
        return
    cur_font = text_elem.get("font", "")
    if "AMS" in cur_font or any(marker in cur_font for marker in _LATIN_ONLY_FONT_MARKERS):
        text_elem.set("font", unicode_font)


def _build_person_details_block(data: dict, side: str, has_separate_address: bool) -> Tuple[str, str, str, str]:
    """
    Builds (details_text, address_text, village_clean, district_formatted) for groom or bride.
    Preserves verbatim card wording (`{side}_parichay` or explicit prefixes) when provided,
    while keeping full backward compatibility with bare individual inputs.
    """
    default_gp_prefix = "सुपौत्री" if side == "bride" else "सुपौत्र"
    default_parent_prefix = "सुपुत्री" if side == "bride" else "सुपुत्र"

    parichay_raw = (data.get(f"{side}_parichay") or "").strip()
    father = (data.get(f"{side}_father") or "").strip()
    mother = (data.get(f"{side}_mother") or "").strip()
    grandparents = (data.get(f"{side}_grandparents") or "").strip()
    village = fix_hindi_location_matras((data.get(f"{side}_village") or "").strip())
    dist = format_cg_district(
        (data.get(f"{side}_district") or "").strip(),
        (data.get(f"{side}_state") or "").strip(),
        preserve_explicit_tag=True,
    )

    if parichay_raw:
        parichay_lines = [fix_hindi_location_matras(ln.strip()) for ln in parichay_raw.splitlines() if ln.strip()]
        if has_separate_address:
            fam_lines, addr_lines = [], []
            in_addr = False
            for ln in parichay_lines:
                if in_addr or _is_parichay_address_line(ln):
                    in_addr = True
                    addr_lines.append(ln)
                else:
                    fam_lines.append(ln)
            if not addr_lines:
                if village:
                    addr_lines.append(format_village_line(village))
                if dist:
                    addr_lines.append(format_district_line(dist))
            details_text = ("\n".join(fam_lines) + "\n") if fam_lines else ("\n".join(parichay_lines) + "\n")
            address_text = "\n".join(addr_lines)
            return details_text, address_text, village, dist
        details_text = "\n".join(parichay_lines) + "\n"
        return details_text, "", village, dist

    lines = []
    if grandparents:
        lines.append(
            grandparents if _starts_with_prefix(grandparents, _GRANDPARENT_RELATION_PREFIXES)
            else f"{default_gp_prefix} - {grandparents}"
        )
    if father:
        p_str = (
            father if _starts_with_prefix(father, _PARENT_RELATION_PREFIXES)
            else f"{default_parent_prefix} - {father}"
        )
        if mother:
            p_str = f"{p_str}\n{mother}"
        lines.append(p_str)
    elif mother:
        lines.append(
            mother if _starts_with_prefix(mother, _PARENT_RELATION_PREFIXES)
            else f"{default_parent_prefix} - {mother}"
        )

    loc_parts = []
    if village:
        loc_parts.append(format_village_line(village))
    if dist:
        loc_parts.append(format_district_line(dist))

    address_text = "\n".join(loc_parts) if loc_parts else ""
    if not has_separate_address and loc_parts:
        lines.append(format_inline_location(loc_parts))

    details_text = ("\n".join(lines) + "\n") if lines else ""
    return details_text, address_text, village, dist


def _set_ams_or_unicode_text(text_elem, unicode_text: str, unicode_font: str, use_unicode: bool, is_ams: bool, pad_spaces: bool = False):
    """Writes AMS-encoded text when fully mapped in AMS_MAP, otherwise falls back cleanly to Unicode font."""
    content_elem = text_elem.find("content")
    if content_elem is None:
        return
    clean_u = (unicode_text or "").strip()
    if use_unicode:
        text_elem.set("font", unicode_font)
        content_elem.text = f" {clean_u} " if pad_spaces and clean_u else clean_u
    elif is_ams:
        ams_val = devanagari_to_ams(clean_u)
        if re.search(r"[\u0900-\u097F]", ams_val):
            text_elem.set("font", unicode_font)
            content_elem.text = f" {clean_u} " if pad_spaces and clean_u else clean_u
        else:
            content_elem.text = f" {ams_val} " if pad_spaces and ams_val else ams_val
    else:
        _ensure_hindi_font_if_needed(text_elem, clean_u, unicode_font)
        content_elem.text = f" {clean_u} " if pad_spaces and clean_u else clean_u


def format_slot_date(slot: dict) -> str:
    dt = slot.get('date', '').strip()
    if not dt or dt == "सपरिवार सादर आमंत्रित हैं":
        return dt or "सपरिवार सादर आमंत्रित हैं"
    return f"दिनांक - {dt}" if "दिनांक" not in dt else dt


def format_slot_day(slot: dict) -> str:
    """Never includes time. Only format Day."""
    if slot.get('title') == "आप सभी आमंत्रित हैं":
        return "|| स्नेहिल निमंत्रण ||"
    dy = slot.get('day', '').strip()
    if dy:
        return f"दिन - {dy} " if "दिन" not in dy and "||" not in dy else f"{dy} "
    return ""


def get_details_font_size(text: str) -> str:
    """Scales details font size dynamically based on number of lines."""
    lines = [l for l in text.strip().split("\n") if l.strip()]
    num = len(lines)
    if num <= 3:
        return "18.000000"
    elif num <= 4:
        return "15.000000"
    elif num <= 5:
        return "13.500000"
    elif num <= 6:
        return "12.000000"
    else:
        return "10.500000"


def get_scaled_font_size(text_elem, new_text: str, fallback_size: str, preserve_scale: bool) -> str:
    """Preserves template font size/scale balance when preserve_scale is enabled."""
    if not preserve_scale:
        return fallback_size
    orig_size_str = text_elem.get("size", "")
    content_elem = text_elem.find("content")
    orig_text = content_elem.text if content_elem is not None and content_elem.text else ""
    try:
        orig_size = float(orig_size_str)
    except (TypeError, ValueError):
        return fallback_size
    if orig_size <= 0:
        return fallback_size
    orig_lines = max(1, len([l for l in orig_text.strip().splitlines() if l.strip()]))
    new_lines = max(1, len([l for l in new_text.strip().splitlines() if l.strip()]))
    if new_lines <= orig_lines:
        return f"{orig_size:.6f}"
    scaled = max(orig_size * 0.65, orig_size * (orig_lines / new_lines))
    return f"{scaled:.6f}"


MAPS_DIR = os.path.join(os.path.dirname(__file__), "templates", "maps")
os.makedirs(MAPS_DIR, exist_ok=True)


def build_template_map(template_path: str) -> dict:
    """
    Intelligently analyzes any Alight Motion XML template and detects semantic layer roles.
    Works automatically for ANY editor's custom XML template.
    """
    tree = ET.parse(template_path)
    root = tree.getroot()
    elements = []
    for i, t in enumerate(root.iter("text")):
        tid = t.get("id", "")
        font = t.get("font", "")
        label = t.get("label", "") or t.get("name", "")
        st = int(t.get("startTime", "0"))
        c = t.find("content")
        val = c.text if c is not None and c.text else ""

        loc = t.find(".//location")
        x_val, y_val = 0.0, 0.0
        if loc is not None:
            v_str = loc.attrib.get("value", "")
            parts = [p.strip() for p in v_str.split(",") if p.strip()]
            if len(parts) >= 1:
                try: x_val = float(parts[0])
                except ValueError: pass
            if len(parts) >= 2:
                try: y_val = float(parts[1])
                except ValueError: pass

        elements.append({
            "index": i,
            "id": tid,
            "font": font,
            "label": label,
            "startTime": st,
            "text": val,
            "x": x_val,
            "y": y_val
        })

    layers = {}

    # 1. Sang / Weds divider and adjacent Big Names (Visual Screen Coordinate Aware)
    sang_idx = None
    for i, e in enumerate(elements):
        txt_clean = e["text"].strip()
        if txt_clean in ["संग", "sa/ga", "Weds", "weds", "&", "संग "]:
            sang_idx = i
            layers["sang"] = e["id"]
            break

    if sang_idx is not None and sang_idx > 0 and (sang_idx + 1 < len(elements)):
        e_before = elements[sang_idx - 1]
        e_after = elements[sang_idx + 1]
        y_before = e_before.get("y", 0.0)
        y_after = e_after.get("y", 0.0)

        # In 2D screen space: smaller Y is top of screen
        if abs(y_before - y_after) > 20:
            if y_before < y_after:
                top_e, bot_e = e_before, e_after
            else:
                top_e, bot_e = e_after, e_before
        else:
            # Horizontal arrangement: smaller X is left on screen
            if e_before.get("x", 0.0) <= e_after.get("x", 0.0):
                top_e, bot_e = e_before, e_after
            else:
                top_e, bot_e = e_after, e_before

        layers["big_name_top"] = top_e["id"]
        layers["big_name_bottom"] = bot_e["id"]
        layers["big_name_1"] = layers["big_name_top"]
        layers["big_name_2"] = layers["big_name_bottom"]
    elif sang_idx is not None and sang_idx > 0:
        layers["big_name_top"] = elements[sang_idx - 1]["id"]
        layers["big_name_1"] = layers["big_name_top"]

    # 2. Semantic role classification
    for e in elements:
        txt = e["text"]
        tid = e["id"]
        i = e["index"]

        # Grandparents / Parents / Village Details
        if any(k in txt for k in ["सुपौत्री", "पौत्री", "नातिन"]):
            layers["bride_details"] = tid
        elif any(k in txt for k in ["सुपौत्र", "पौत्र", "नाती"]):
            layers["groom_details"] = tid
        elif "सुपुत्री" in txt and "bride_details" not in layers:
            layers["bride_details"] = tid
        elif "सुपुत्र" in txt and "groom_details" not in layers:
            layers["groom_details"] = tid

        # Slide Names with Honorific prefixes
        if any(txt.strip().startswith(p) for p in ["सौ.कां.", "सौ. कां.", "saaE.ka.", "saaE."]) or "सौ.कां." in txt or "saaE.ka." in txt:
            layers["bride_slide_name"] = tid
        elif any(txt.strip().startswith(p) for p in ["चि.", "चि .", "ica.", "ica"]) or "चि." in txt or " ica." in txt:
            layers["groom_slide_name"] = tid

        # Honorifics
        if "AayauVmataI" in txt or "आयुष्मती" in txt:
            layers["bride_honorific"] = tid
        elif "AayauVmaana" in txt or "आयुष्मान" in txt:
            layers["groom_honorific"] = tid

        # Pariwar / Family Clan
        if "pairvaar" in txt.lower() or "परिवार" in txt:
            if len(txt.strip().split()) <= 2:
                layers["pariwar"] = tid
        elif i == 3 and elements[0]["text"] and "नेवता" in elements[0]["text"]:
            layers["pariwar"] = tid

        # Vinit (Inviter)
        if any(k in txt for k in ["(पापा)", "(माँ)", "(पिताजी)", "(भाई)", "(चाचा)"]):
            layers["vinit_details"] = tid
        elif txt.strip() in ["विनीत", "ivanaIta", "दर्शनाभिलाषी"]:
            layers["vinit_header"] = tid

        # Main Date (single date line like 15-11-2026)
        if re.search(r"^\s*\d{1,2}[-./]\d{1,2}[-./]\d{2,4}\s*$", txt):
            layers["main_date"] = tid

        # Branding / Watermark
        if re.search(r"\d{10}", txt) or "Amar" in txt or "7067392032" in txt:
            layers["branding"] = tid

        # Venue (Vivah Sthal)
        if "ivavaah sTala" in txt or "विवाह स्थल" in txt:
            layers["venue_header"] = tid
        elif "ग्राम -" in txt or "ग्राम /" in txt or "ग्राम-" in txt or "निज निवास" in txt or "स्थल -" in txt:
            if i not in [elements[j]["index"] for j in range(len(elements)) if elements[j]["id"] in [layers.get("groom_details"), layers.get("bride_details"), layers.get("vinit_details")]]:
                layers["venue_gram"] = tid
                if "जिला" in txt:
                    layers["venue_include_district"] = True
        elif "जिला -" in txt or "जिला-" in txt:
            if i not in [elements[j]["index"] for j in range(len(elements)) if elements[j]["id"] in [layers.get("groom_details"), layers.get("bride_details"), layers.get("vinit_details")]]:
                layers["venue_district"] = tid

    # 3. Detect Ceremony Slots (Titles + Dates + Days)
    ceremonies = []
    for i, e in enumerate(elements):
        txt = e["text"]
        if re.search(r"\d{1,2}[-./]\d{1,2}[-./]\d{2,4}", txt):
            if len(txt.strip()) <= 12 and not ("दिनांक" in txt or "दिन" in txt):
                continue
            # Pattern A: Combined Date & Day in one layer (e.g. Blue Yellow style)
            if "\n" in txt and ("दिनांक" in txt or "दिन" in txt):
                title_elem = elements[i - 1] if i > 0 else None
                ceremonies.append({
                    "type": "combined_date_day",
                    "title_id": title_elem["id"] if title_elem else None,
                    "date_day_id": e["id"]
                })
            # Pattern B: Separate Date & Day layers (e.g. Green Pink style)
            elif "दिनांक" in txt:
                day_elem = elements[i - 1] if (i > 0 and "दिन" in elements[i - 1]["text"]) else None
                title_elem = elements[i + 1] if (i + 1 < len(elements) and "maa/gailak" not in elements[i + 1]["text"]) else None
                ceremonies.append({
                    "type": "separate",
                    "title_id": title_elem["id"] if title_elem else None,
                    "date_id": e["id"],
                    "day_id": day_elem["id"] if day_elem else None
                })

    # 4. Detect Timeline-Ordered Person Slides (Slide 1 = earlier in video, Slide 2 = later in video)
    person_layers = []
    for e in elements:
        txt = e["text"]
        if any(k in txt for k in ["सुपौत्र", "सुपुत्र", "सुपौत्री", "सुपुत्री", "चि.", "चि .", "सौ.कां.", "सौ. कां.", "AayauVmaana", "AayauVmataI", "ica.", "saaE."]):
            person_layers.append(e)

    groups = {}
    for e in person_layers:
        st = e.get("startTime", 0)
        matched = False
        for g_st in groups:
            if abs(g_st - st) < 1500:
                groups[g_st].append(e)
                matched = True
                break
        if not matched:
            groups[st] = [e]

    sorted_times = sorted(groups.keys())
    person_slides = []
    for st in sorted_times:
        slide_info = {"startTime": st}
        for e in groups[st]:
            txt = e["text"]
            tid = e["id"]
            if "AayauV" in txt or "आयुष्म" in txt:
                slide_info["honorific_id"] = tid
            elif "सुप" in txt or "ग्राम" in txt:
                slide_info["details_id"] = tid
            elif any(p in txt for p in ["चि.", "चि .", "सौ.कां.", "सौ. कां.", "ica.", "saaE."]):
                slide_info["name_id"] = tid
        person_slides.append(slide_info)

    return {"layers": layers, "ceremonies": ceremonies, "person_slides": person_slides}


def get_or_create_template_map(template_path: str) -> dict:
    """Returns cached template map from templates/maps/ or creates and saves a new one."""
    base_name = os.path.splitext(os.path.basename(template_path))[0]
    map_file = os.path.join(MAPS_DIR, f"{base_name}.json")
    if os.path.exists(map_file):
        try:
            with open(map_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    tmap = build_template_map(template_path)
    try:
        with open(map_file, "w", encoding="utf-8") as f:
            json.dump(tmap, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return tmap


def generate_wedding_xml(
    template_path: str,
    data: dict,
    font_mode: str = "hybrid",  # 'hybrid' (AMS + Normal Mixture - preserves video layout), 'unicode', or 'ams'
    groom_photo_info: Optional[Dict[str, Any]] = None,
    bride_photo_info: Optional[Dict[str, Any]] = None
) -> str:
    """
    Incorporate wedding data into Alight Motion XML template with high accuracy.
    Handles Groom vs Bride side precedence, grandparents, editable ceremony titles,
    time/muhurat, and font fixing.
    """
    tree = ET.parse(template_path)
    root = tree.getroot()

    # Universal Template Map: Automatically detects semantic layers of ANY custom XML
    tmap = get_or_create_template_map(template_path)
    layers = tmap.get("layers", {})
    ceremonies = tmap.get("ceremonies", [])
    person_slides = tmap.get("person_slides", [])
    slide1_info = person_slides[0] if len(person_slides) > 0 else {}
    slide2_info = person_slides[1] if len(person_slides) > 1 else {}

    card_side = (data.get("card_side") or "groom").strip().lower()
    if card_side not in ["groom", "bride"]:
        card_side = "groom"

    groom_name_raw = (data.get("groom_name") or "").strip()
    bride_name_raw = (data.get("bride_name") or "").strip()
    groom_name = re.sub(r"^(?:आयुष्मान|चि\.?)\s*[-–:]?\s*", "", groom_name_raw).strip()
    bride_name = re.sub(r"^(?:आयुष्मती|सौ\.?\s*कां\.?|कु\.?|सुश्री)\s*[-–:]?\s*", "", bride_name_raw).strip()

    # Project Title: reflects primary party first in English text (Order Name)
    root.set("title", get_english_order_name(data))

    # 1. Pariwar / Family Clan
    pariwar_raw = (data.get("pariwar_name") or "").strip()
    if pariwar_raw and not pariwar_raw.endswith("परिवार"):
        pariwar_display = f"{pariwar_raw} परिवार"
    else:
        pariwar_display = pariwar_raw

    has_separate_address = bool(
        layers.get("slide1_address") or layers.get("groom_address") or slide1_info.get("address_id")
    )

    # 2 & 3. Groom / Bride Details formatting (Verbatim parichay when provided, backward-compatible otherwise)
    groom_details_text, groom_address_text, groom_village, groom_dist = _build_person_details_block(
        data, "groom", has_separate_address
    )
    bride_details_text, bride_address_text, bride_village, bride_dist = _build_person_details_block(
        data, "bride", has_separate_address
    )

    # 4. Smart Events Adjustment (with editable titles, dates, days & times)
    target_ceremony_count = len(ceremonies) if len(ceremonies) > 0 else 4
    slots = adjust_functions(data, target_slots=target_ceremony_count)
    slot1, slot2, slot3, slot4 = slots[0], slots[1], slots[2], slots[3]

    # 5. Venue (If card does not specify a venue/hall, fallback to host's native village & district from card)
    venue_gram = fix_hindi_location_matras((data.get("venue_gram") or "").strip())
    venue_dist_raw = (data.get("venue_district") or "").strip()
    venue_state_raw = (data.get("venue_state") or "").strip()
    if not venue_gram:
        if card_side == "bride":
            venue_gram = bride_village
            venue_dist = format_cg_district(venue_dist_raw, venue_state_raw, preserve_explicit_tag=True) if venue_dist_raw else bride_dist
        else:
            venue_gram = groom_village
            venue_dist = format_cg_district(venue_dist_raw, venue_state_raw, preserve_explicit_tag=True) if venue_dist_raw else groom_dist
    else:
        venue_dist = (
            format_cg_district(venue_dist_raw, venue_state_raw, preserve_explicit_tag=True)
            if venue_dist_raw else (bride_dist if card_side == "bride" else groom_dist)
        )

    # 6. Vinit & Branding (Strictly no fake relative names if empty)
    vinit_names = (data.get("vinit_names") or "").strip()
    raw_studio_name = data.get("studio_name")
    raw_studio_phone = data.get("studio_phone")
    studio_name = (raw_studio_name if raw_studio_name is not None else "Amar Edit").strip()
    studio_phone = (raw_studio_phone if raw_studio_phone is not None else "7067392032").strip()

    unicode_devanagari_font = "googlefonts?name=Mukta&weight=700"

    # Count lines in Vinit for Auto-Font Scaling
    vinit_lines = [line.strip() for line in vinit_names.split("\n") if line.strip()]
    num_vinit_lines = len(vinit_lines)
    if num_vinit_lines <= 2:
        vinit_font_size = "18.000000"
    elif num_vinit_lines <= 4:
        vinit_font_size = "15.000000"
    elif num_vinit_lines <= 6:
        vinit_font_size = "13.000000"
    elif num_vinit_lines <= 8:
        vinit_font_size = "11.500000"
    else:
        vinit_font_size = "10.000000"

    # Calculate details font sizes
    groom_details_size = get_details_font_size(groom_details_text)
    bride_details_size = get_details_font_size(bride_details_text)

    # Determine primary and secondary based on card_side
    # If groom side: Primary is Groom, Secondary is Bride
    # If bride side: Primary is Bride, Secondary is Groom
    if card_side == "bride":
        first_big_name = bride_name
        second_big_name = groom_name

        slide1_title_unicode = "आयुष्मती"
        slide1_title_ams = "AayauVmataI"
        slide1_name_unicode = f" सौ.कां. {bride_name}"
        slide1_name_ams = f" saaE.ka.{devanagari_to_ams(bride_name)}"
        slide1_details_text = bride_details_text
        slide1_details_size = bride_details_size
        slide1_address_text = bride_address_text

        slide2_title_unicode = "आयुष्मान"
        slide2_title_ams = "AayauVmaana"
        slide2_name_unicode = f" चि. {groom_name}"
        slide2_name_ams = f" ica. {devanagari_to_ams(groom_name)}"
        slide2_details_text = groom_details_text
        slide2_details_size = groom_details_size
        slide2_address_text = groom_address_text
    else:
        first_big_name = groom_name
        second_big_name = bride_name

        slide1_title_unicode = "आयुष्मान"
        slide1_title_ams = "AayauVmaana"
        slide1_name_unicode = f" चि. {groom_name}"
        slide1_name_ams = f" ica. {devanagari_to_ams(groom_name)}"
        slide1_details_text = groom_details_text
        slide1_details_size = groom_details_size
        slide1_address_text = groom_address_text

        slide2_title_unicode = "आयुष्मती"
        slide2_title_ams = "AayauVmataI"
        slide2_name_unicode = f" सौ.कां. {bride_name}"
        slide2_name_ams = f" saaE.ka.{devanagari_to_ams(bride_name)}"
        slide2_details_text = bride_details_text
        slide2_details_size = bride_details_size
        slide2_address_text = bride_address_text

    # Iterate over text layers and apply updates using Universal Semantic Template Map
    processed_tids = set()
    vhost_raw = layers.get("vinit_host", [])
    vinit_host_ids = vhost_raw if isinstance(vhost_raw, list) else ([vhost_raw] if vhost_raw else [])
    clear_layers = set(layers.get("clear_layers", []) or [])
    preserve_font_scale = bool(layers.get("preserve_font_scale", False))

    for text_elem in root.iter("text"):
        tid = text_elem.get("id")
        font = text_elem.get("font", "")
        content_elem = text_elem.find("content")
        if content_elem is None:
            continue

        is_ams = ("AMS" in font) and (font_mode != "unicode")
        use_unicode = (font_mode == "unicode")

        # Header / Intro layers
        # 'बिहाव नेवता' layer
        if tid == "102400131":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " बिहाव नेवता"
            else:
                content_elem.text = " ibahava naevataa"

        # Pariwar layer
        elif tid == layers.get("pariwar") or tid == "102400122":
            processed_tids.add(tid)
            p_val = pariwar_raw.replace("परिवार", "").strip() if layers.get("pariwar_name_only") else pariwar_display
            if p_val and layers.get("pariwar_suffix"):
                p_val = f"{p_val}{layers['pariwar_suffix']}"
            _set_ams_or_unicode_text(text_elem, p_val, unicode_devanagari_font, use_unicode, is_ams, pad_spaces=True)

        # 'की ओर से' layer
        elif tid == "102400133":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " की ओर से"
            else:
                content_elem.text = " ik Aaer sae"

        # 'स्नेहिल निमंत्रण' layer
        elif tid == "102400458":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " स्नेहिल निमंत्रण"
            else:
                content_elem.text = " sneaihla inama/PaNa"

        # Big Name Top (Primary Person: Groom if groom card, Bride if bride card)
        elif tid in [layers.get("big_name_top"), layers.get("big_name_1"), "102400149"]:
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, first_big_name, unicode_devanagari_font, use_unicode, is_ams, pad_spaces=False)
            text_elem.set("label", f"{first_big_name}")

        # 'संग' layer
        elif tid == layers.get("sang") or tid == "102400150":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)

        # Big Name Bottom (Secondary Person: Bride if groom card, Groom if bride card)
        elif tid in [layers.get("big_name_bottom"), layers.get("big_name_2"), "102400154"]:
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, second_big_name, unicode_devanagari_font, use_unicode, is_ams, pad_spaces=True)
            text_elem.set("label", f"{second_big_name}")

        # Slide 1 (Earlier in video timeline) -> Honorific, Name, Details
        elif tid in [slide1_info.get("honorific_id"), slide1_info.get("honorific_id_alt"), "102400158"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = slide1_title_unicode
            elif is_ams:
                content_elem.text = slide1_title_ams
            else:
                _ensure_hindi_font_if_needed(text_elem, slide1_title_unicode, unicode_devanagari_font)
                content_elem.text = slide1_title_unicode

        elif tid in [slide1_info.get("name_id"), "102400159"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = slide1_name_unicode
            elif is_ams:
                if re.search(r"[\u0900-\u097F]", slide1_name_ams):
                    text_elem.set("font", unicode_devanagari_font)
                    content_elem.text = slide1_name_unicode
                else:
                    content_elem.text = slide1_name_ams
            else:
                _ensure_hindi_font_if_needed(text_elem, slide1_name_unicode, unicode_devanagari_font)
                content_elem.text = slide1_name_unicode
            text_elem.set("label", f"{first_big_name}")

        elif tid in [slide1_info.get("details_id"), "102400160"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, slide1_details_text, unicode_devanagari_font)
            text_elem.set("size", get_scaled_font_size(text_elem, slide1_details_text, slide1_details_size, preserve_font_scale))
            content_elem.text = slide1_details_text

        elif tid in [slide1_info.get("address_id"), layers.get("slide1_address"), layers.get("groom_address")]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, slide1_address_text, unicode_devanagari_font)
            content_elem.text = slide1_address_text

        # Slide 2 (Later in video timeline) -> Honorific, Name, Details
        elif tid in [slide2_info.get("honorific_id"), slide2_info.get("honorific_id_alt"), "102400172"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = slide2_title_unicode
            elif is_ams:
                content_elem.text = slide2_title_ams
            else:
                _ensure_hindi_font_if_needed(text_elem, slide2_title_unicode, unicode_devanagari_font)
                content_elem.text = slide2_title_unicode

        elif tid in [slide2_info.get("name_id"), "102400173"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = slide2_name_unicode
            elif is_ams:
                if re.search(r"[\u0900-\u097F]", slide2_name_ams):
                    text_elem.set("font", unicode_devanagari_font)
                    content_elem.text = slide2_name_unicode
                else:
                    content_elem.text = slide2_name_ams
            else:
                _ensure_hindi_font_if_needed(text_elem, slide2_name_unicode, unicode_devanagari_font)
                content_elem.text = slide2_name_unicode
            text_elem.set("label", f"{second_big_name}")

        elif tid in [slide2_info.get("details_id"), "102400174"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, slide2_details_text, unicode_devanagari_font)
            text_elem.set("size", get_scaled_font_size(text_elem, slide2_details_text, slide2_details_size, preserve_font_scale))
            content_elem.text = slide2_details_text

        elif tid in [slide2_info.get("address_id"), layers.get("slide2_address"), layers.get("bride_address")]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, slide2_address_text, unicode_devanagari_font)
            content_elem.text = slide2_address_text

        # Venue Header
        elif tid == layers.get("venue_header") or tid == "102400217":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " विवाह स्थल"
            elif is_ams:
                content_elem.text = " ivavaah sTala"
            else:
                _ensure_hindi_font_if_needed(text_elem, " विवाह स्थल", unicode_devanagari_font)
                content_elem.text = " विवाह स्थल"

        # Venue (Vivah Sthal) Details
        elif tid == layers.get("venue_gram") or tid == "102400216":
            processed_tids.add(tid)
            if venue_gram:
                base_venue = format_venue_line(venue_gram)
                if layers.get("venue_include_district") and venue_dist and not re.search(r"जिला", venue_gram):
                    v_txt = f"{base_venue}\n{format_district_line(venue_dist)} "
                else:
                    v_txt = f"{base_venue} "
            elif venue_dist and layers.get("venue_include_district"):
                v_txt = f"{format_district_line(venue_dist)} "
            else:
                v_txt = "विवाह स्थल "
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, v_txt, unicode_devanagari_font)
            content_elem.text = v_txt
        elif tid == layers.get("venue_district") or tid == "102400215":
            processed_tids.add(tid)
            vd_txt = f"{format_district_line(venue_dist)} " if venue_dist else ""
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, vd_txt, unicode_devanagari_font)
            content_elem.text = vd_txt

        # Vinit Header
        elif tid == layers.get("vinit_header") or tid == "102400226":
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " विनीत"
            elif is_ams:
                content_elem.text = " ivanaIta"
            else:
                _ensure_hindi_font_if_needed(text_elem, " विनीत", unicode_devanagari_font)
                content_elem.text = " विनीत"

        # Vinit Host (Chief inviter / family head above vinit list)
        elif tid in vinit_host_ids:
            processed_tids.add(tid)
            v_lines = [line.strip() for line in vinit_names.split("\n") if line.strip()]
            vh_txt = v_lines[0] if v_lines else vinit_names
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, vh_txt, unicode_devanagari_font)
            content_elem.text = vh_txt

        # Vinit Names
        elif tid == layers.get("vinit_details") or tid == "102400225":
            processed_tids.add(tid)
            v_lines = [line.strip() for line in vinit_names.split("\n") if line.strip()]
            if layers.get("vinit_host") and len(v_lines) > 1:
                details_vinit = "\n".join(v_lines[1:])
            elif layers.get("vinit_host") and len(v_lines) == 1:
                details_vinit = "समस्त परिवार" if not pariwar_display else f"समस्त {pariwar_display}"
            else:
                details_vinit = vinit_names

            # If template has no separate venue layers, include venue lines here
            if not layers.get("venue_gram") and (venue_gram or venue_dist):
                v_loc = []
                if venue_gram:
                    v_loc.append(format_venue_line(venue_gram))
                if venue_dist and not re.search(r"जिला", venue_gram or ""):
                    v_loc.append(format_district_line(venue_dist))
                loc_block = ", \n".join(v_loc)
                final_vinit_text = f"{details_vinit}\n{loc_block}" if details_vinit else loc_block
            else:
                final_vinit_text = details_vinit
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
            else:
                _ensure_hindi_font_if_needed(text_elem, final_vinit_text, unicode_devanagari_font)
            text_elem.set("size", get_scaled_font_size(text_elem, final_vinit_text, vinit_font_size, preserve_font_scale))
            content_elem.text = final_vinit_text

        # Main Wedding Date layer
        elif tid == layers.get("main_date"):
            processed_tids.add(tid)
            candidate_dates = [
                s.get("date", "").strip()
                for s in reversed(slots)
                if s.get("date", "").strip() and s.get("date", "").strip() != "सपरिवार सादर आमंत्रित हैं"
            ]
            wedding_date = candidate_dates[0] if candidate_dates else ""
            orig_md = (content_elem.text or "").strip()
            clean_date = wedding_date.replace("दिनांक - ", "").replace("दिनांक : ", "").strip()
            found_dates = re.findall(r'\d{4}[-./]\d{1,2}[-./]\d{1,2}|\d{1,2}[-./]\d{1,2}[-./]\d{2,4}', clean_date)
            if found_dates:
                clean_date = found_dates[-1]
            if re.match(r'^\d{4}-\d{2}-\d{2}$', clean_date):
                parts = clean_date.split("-")
                clean_date = f"{parts[2]}-{parts[1]}-{parts[0]}"
            if "-" in orig_md and "." not in orig_md:
                clean_date = clean_date.replace(".", "-").replace("/", "-")
            content_elem.text = clean_date

        # Branding
        elif tid == layers.get("branding") or tid in ["102400234", "102400235"]:
            processed_tids.add(tid)
            if tid == "102400234":
                content_elem.text = f"{studio_phone} " if studio_phone else ""
            elif tid == "102400235":
                content_elem.text = studio_name
            else:
                combined_brand = " ".join(part for part in [studio_name, studio_phone] if part)
                content_elem.text = f"{combined_brand} " if combined_brand else ""

        # 'मांगलिक कार्यक्रम' recurring subheaders
        elif tid in ["102400183", "102400194", "102400202", "102400210", "102400218"]:
            processed_tids.add(tid)
            if use_unicode:
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = " मांगलिक कार्यक्रम"
            else:
                content_elem.text = " maa/gailak kaya_kXma"

        # Slot 1 Title (Green Pink Hardcoded ID)
        elif tid == "102400182":
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, slot1["title"], unicode_devanagari_font, use_unicode, is_ams, pad_spaces=False)
        elif tid == "102400187":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_date(slot1)
        elif tid == "102400188":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_day(slot1)

        # Slot 2 (Green Pink Hardcoded IDs)
        elif tid == "102400193":
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, slot2["title"], unicode_devanagari_font, use_unicode, is_ams, pad_spaces=True)
        elif tid == "102400192":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_date(slot2)
        elif tid == "102400191":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_day(slot2)

        # Slot 3 (Green Pink Hardcoded IDs)
        elif tid == "102400201":
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, slot3["title"], unicode_devanagari_font, use_unicode, is_ams, pad_spaces=False)
        elif tid == "102400200":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_date(slot3)
        elif tid == "102400199":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_day(slot3)

        # Slot 4 (Green Pink Hardcoded IDs)
        elif tid == "102400209":
            processed_tids.add(tid)
            _set_ams_or_unicode_text(text_elem, slot4["title"], unicode_devanagari_font, use_unicode, is_ams, pad_spaces=False)
        elif tid == "102400208":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_date(slot4)
        elif tid == "102400207":
            processed_tids.add(tid)
            if use_unicode: text_elem.set("font", unicode_devanagari_font)
            content_elem.text = format_slot_day(slot4)

        elif tid in clear_layers:
            processed_tids.add(tid)
            content_elem.text = ""
            text_elem.set("hidden", "true")

        elif use_unicode and ("AMS" in font):
            static_ams_to_unicode = {
                "ibahava naevataa": " बिहाव नेवता",
                "sneaihla Aaama/PaNa": " स्नेहिल आमंत्रण",
                "sneaihla inama/PaNa": " स्नेहिल निमंत्रण",
                "maa/gailak kaya_kXma": " मांगलिक कार्यक्रम",
                "ivavaah Aaama/PaNa": " विवाह आमंत्रण",
                "Aaama/PaNa": " आमंत्रण",
                "ivavaah": " विवाह",
                "ivanaIta": " विनीत",
                "ik Aaer sae": " की ओर से",
            }
            stripped_c = (content_elem.text or "").strip()
            if stripped_c in static_ams_to_unicode:
                processed_tids.add(tid)
                text_elem.set("font", unicode_devanagari_font)
                content_elem.text = static_ams_to_unicode[stripped_c]

    # Dynamic Ceremony slots updating (for any custom templates with detected ceremony slots)
    for idx, slot_info in enumerate(ceremonies):
        if idx >= len(slots):
            break
        slot = slots[idx]
        title_id = slot_info.get("title_id")
        if title_id and title_id not in processed_tids:
            el = root.find(f".//text[@id='{title_id}']")
            if el is not None and el.find("content") is not None:
                f = el.get("font", "")
                _set_ams_or_unicode_text(
                    el,
                    slot["title"],
                    unicode_devanagari_font,
                    font_mode == "unicode",
                    "AMS" in f and font_mode != "unicode",
                    pad_spaces=("AMS" not in f or font_mode == "unicode"),
                )

        if slot_info.get("type") == "combined_date_day":
            dd_id = slot_info.get("date_day_id")
            if dd_id and dd_id not in processed_tids:
                el = root.find(f".//text[@id='{dd_id}']")
                if el is not None and el.find("content") is not None:
                    d_str = format_slot_date(slot)
                    day_str = format_slot_day(slot)
                    if d_str.startswith("दिनांक") or d_str == "सपरिवार सादर आमंत्रित हैं" or not d_str:
                        d_clean = d_str
                    else:
                        d_clean = f"दिनांक - {d_str}"
                    day_trimmed = day_str.strip()
                    if day_trimmed:
                        day_clean = day_trimmed if (day_trimmed.startswith("दिन") or "||" in day_trimmed) else f"दिन - {day_trimmed}"
                        dd_txt = f"{d_clean}\n{day_clean} " if d_clean else f"{day_clean} "
                    else:
                        dd_txt = d_clean
                    if font_mode == "unicode":
                        el.set("font", unicode_devanagari_font)
                    else:
                        _ensure_hindi_font_if_needed(el, dd_txt, unicode_devanagari_font)
                    el.find("content").text = dd_txt
        elif slot_info.get("type") == "combined_inline":
            dd_id = slot_info.get("date_day_id")
            if dd_id and dd_id not in processed_tids:
                el = root.find(f".//text[@id='{dd_id}']")
                if el is not None and el.find("content") is not None:
                    d_val = slot.get("date", "").strip()
                    for p in ["दिनांक - ", "दिनांक : ", "दिनांक-", "दिनांक"]:
                        d_val = d_val.replace(p, "").strip()
                    day_val = slot.get("day", "").strip()
                    for p in ["दिन - ", "दिन : ", "दिन-", "दिन"]:
                        day_val = day_val.replace(p, "").strip()
                    if slot_info.get("day_first"):
                        prefix_day = f"दिन- {day_val}" if (day_val and not day_val.startswith("दिन")) else day_val
                        dd_txt = f"{prefix_day} {d_val}".strip() if prefix_day else d_val
                    else:
                        dd_txt = f"{d_val}, {day_val}" if (d_val and day_val) else (d_val or day_val)
                    if font_mode == "unicode":
                        el.set("font", unicode_devanagari_font)
                    else:
                        _ensure_hindi_font_if_needed(el, dd_txt, unicode_devanagari_font)
                    el.find("content").text = dd_txt
        elif slot_info.get("type") == "separate":
            d_id = slot_info.get("date_id")
            if d_id and d_id not in processed_tids:
                el = root.find(f".//text[@id='{d_id}']")
                if el is not None and el.find("content") is not None:
                    if slot_info.get("raw"):
                        d_val = slot.get("date", "").strip()
                        for p in ["दिनांक - ", "दिनांक : ", "दिनांक-", "दिनांक"]:
                            d_val = d_val.replace(p, "").strip()
                        d_txt = d_val
                    else:
                        d_txt = format_slot_date(slot)
                    if font_mode == "unicode":
                        el.set("font", unicode_devanagari_font)
                    else:
                        _ensure_hindi_font_if_needed(el, d_txt, unicode_devanagari_font)
                    el.find("content").text = d_txt
            day_id = slot_info.get("day_id")
            if day_id and day_id not in processed_tids:
                el = root.find(f".//text[@id='{day_id}']")
                if el is not None and el.find("content") is not None:
                    if slot_info.get("raw"):
                        day_val = slot.get("day", "").strip()
                        for p in ["दिन - ", "दिन : ", "दिन-", "दिन"]:
                            day_val = day_val.replace(p, "").strip()
                        day_txt = day_val
                    else:
                        day_txt = format_slot_day(slot)
                    if font_mode == "unicode":
                        el.set("font", unicode_devanagari_font)
                    else:
                        _ensure_hindi_font_if_needed(el, day_txt, unicode_devanagari_font)
                    el.find("content").text = day_txt

        time_id = slot_info.get("time_id")
        if time_id and time_id not in processed_tids:
            el = root.find(f".//text[@id='{time_id}']")
            if el is not None and el.find("content") is not None:
                time_val = slot.get("time", "").strip()
                if time_val:
                    has_deva = bool(re.search(r"[\u0900-\u097F]", time_val))
                    t_txt = time_val if (time_val.startswith("at ") or "बजे" in time_val or has_deva) else f"at {time_val}"
                    if font_mode == "unicode":
                        el.set("font", unicode_devanagari_font)
                    else:
                        _ensure_hindi_font_if_needed(el, t_txt, unicode_devanagari_font)
                    el.find("content").text = t_txt
                elif slot_info.get("clear_if_empty"):
                    el.find("content").text = ""
                    el.set("hidden", "true")

    # Photo layer handling: Match card_side
    first_label = "📸 BRIDE PHOTO (दुल्हन)" if card_side == "bride" else "📸 GROOM PHOTO (दूल्हा)"
    second_label = "📸 GROOM PHOTO (दूल्हा)" if card_side == "bride" else "📸 BRIDE PHOTO (दुल्हन)"

    slide1_photo = bride_photo_info if card_side == "bride" else groom_photo_info
    slide2_photo = groom_photo_info if card_side == "bride" else bride_photo_info

    # Explicit shape IDs from template map
    s1_shape = layers.get("slide1_photo_shape")
    s2_shape = layers.get("slide2_photo_shape")
    s3_shape = layers.get("slide3_photo_shape")
    intro_shape = layers.get("intro_photo_shape")

    s1_group = layers.get("slide1_photo_group")
    s2_group = layers.get("slide2_photo_group")
    s3_group = layers.get("slide3_photo_group")
    intro_group = layers.get("intro_photo_group")
    couple_ph = slide1_photo or slide2_photo

    def _inject_photo_shape_into_embed(embed_elem, photo_info: dict, label_text: str, shape_id: str):
        inner_scene = embed_elem.find("scene")
        if inner_scene is None:
            return
        for sh in inner_scene.findall("shape"):
            if sh.get("blending") != "mask" and (sh.get("fillType") == "media" or "fillImage" in sh.attrib):
                sh.set("fillType", "media")
                sh.set("fillImage", f"am:{photo_info['filename']}")
                sh.set("label", label_text)
                return
        w = float(inner_scene.get("width", "1920") or 1920)
        h = float(inner_scene.get("height", "1080") or 1080)
        end_t = inner_scene.get("totalTime", "6065")
        sh = ET.Element("shape", {
            "id": shape_id,
            "label": label_text,
            "startTime": "0",
            "endTime": str(end_t),
            "fillType": "media",
            "fillImage": f"am:{photo_info['filename']}",
            "mediaFillMode": "fill",
            "s": ".rect",
        })
        tr = ET.SubElement(sh, "transform")
        ET.SubElement(tr, "location", {"value": f"{w / 2:.6f},{h / 2:.6f},0.000000"})
        ET.SubElement(sh, "property", {"name": "size", "type": "vec2", "value": f"{min(w, h) * 0.5:.6f},{min(w, h) * 0.75:.6f}"})
        insert_idx = next((idx_c for idx_c, child in enumerate(list(inner_scene)) if child.tag == "shape"), 0)
        inner_scene.insert(insert_idx, sh)

    for embed in root.iter("embedScene"):
        eid = embed.get("id")
        if eid in [s1_group, "102400169"]:
            embed.set("label", first_label)
            if not s1_shape and slide1_photo:
                _inject_photo_shape_into_embed(embed, slide1_photo, f"{first_big_name}.jpeg", "990001")
        elif eid in [s2_group, "102400177"]:
            embed.set("label", second_label)
            if not s2_shape and slide2_photo:
                _inject_photo_shape_into_embed(embed, slide2_photo, f"{second_big_name}.jpeg", "990002")
        elif s3_group and eid == s3_group:
            embed.set("label", "📸 COUPLE PHOTO")
            if not s3_shape and couple_ph:
                _inject_photo_shape_into_embed(embed, couple_ph, "Couple.jpeg", "990003")
        elif intro_group and eid == intro_group:
            embed.set("label", "📸 INTRO PHOTO")
            if not intro_shape and couple_ph:
                _inject_photo_shape_into_embed(embed, couple_ph, "Intro.jpeg", "990004")

    for shape in root.iter("shape"):
        sid = shape.get("id")
        if sid in [s1_shape, "102400319"]:
            if slide1_photo:
                shape.set("fillType", "media")
                shape.set("fillImage", f"am:{slide1_photo['filename']}")
                shape.set("label", f"{first_big_name}.jpeg")
            else:
                shape.set("label", f"{first_label} - Color & Fill")
        elif sid in [s2_shape, "102400318"]:
            if slide2_photo:
                shape.set("fillType", "media")
                shape.set("fillImage", f"am:{slide2_photo['filename']}")
                shape.set("label", f"{second_big_name}.jpeg")
            else:
                shape.set("label", f"{second_label} - Color & Fill")
        elif sid == s3_shape:
            if couple_ph:
                shape.set("fillType", "media")
                shape.set("fillImage", f"am:{couple_ph['filename']}")
                shape.set("label", "Couple.jpeg")
            else:
                shape.set("label", "📸 COUPLE PHOTO - Color & Fill")
        elif intro_shape and sid == intro_shape:
            if couple_ph:
                shape.set("fillType", "media")
                shape.set("fillImage", f"am:{couple_ph['filename']}")
                shape.set("label", "Intro.jpeg")
            else:
                shape.set("label", "📸 INTRO PHOTO - Color & Fill")

    # Generic fallback: Also inspect visible embedScenes with label="Photo" (only if explicit photo targets not mapped)
    if not (s1_shape or s2_shape or s1_group or s2_group):
        photo_scenes = [
            es for es in root.iter("embedScene")
            if (es.get("label") or "").strip().lower() == "photo" and es.get("hidden") != "true"
        ]
        if len(photo_scenes) >= 1 and slide1_photo:
            for sh in photo_scenes[0].iter("shape"):
                if sh.get("blending") != "mask" and (sh.get("fillType") == "media" or "fillImage" in sh.attrib):
                    sh.set("fillType", "media")
                    sh.set("fillImage", f"am:{slide1_photo['filename']}")
                    sh.set("label", f"{first_big_name}.jpeg")
                    break
        if len(photo_scenes) >= 2 and slide2_photo:
            for sh in photo_scenes[1].iter("shape"):
                if sh.get("blending") != "mask" and (sh.get("fillType") == "media" or "fillImage" in sh.attrib):
                    sh.set("fillType", "media")
                    sh.set("fillImage", f"am:{slide2_photo['filename']}")
                    sh.set("label", f"{second_big_name}.jpeg")
                    break

    # Sanitize layer labels so old template sample names do not linger in timeline
    for elem in root.iter():
        lbl = elem.get("label", "")
        if lbl:
            if "राहुल" in lbl: elem.set("label", lbl.replace("राहुल", groom_name))
            if "अंजली" in lbl: elem.set("label", lbl.replace("अंजली", bride_name))

    xml_str = ET.tostring(root, encoding="utf-8").decode("utf-8")
    header = "<?xml version='1.0' encoding='UTF-8' ?>\n"
    if not xml_str.startswith("<?xml"):
        xml_str = header + xml_str
    return xml_str


def process_photo_bytes(photo_bytes: bytes, max_dim: int = 1920) -> Tuple[bytes, str]:
    """
    Takes raw image bytes, auto-rotates via EXIF, resizes if larger than max_dim,
    converts to RGB JPEG, and returns (jpeg_bytes, sha1_filename).
    """
    img = Image.open(io.BytesIO(photo_bytes))
    img = ImageOps.exif_transpose(img)
    if img.mode != "RGB":
        img = img.convert("RGB")

    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    out_buf = io.BytesIO()
    img.save(out_buf, format="JPEG", quality=90, optimize=True)
    jpeg_bytes = out_buf.getvalue()

    sha1 = hashlib.sha1(jpeg_bytes).hexdigest().upper()
    filename = f"{sha1}.jpeg"
    return jpeg_bytes, filename


def generate_wedding_package(
    template_path: str,
    data: dict,
    font_mode: str = "hybrid",
    groom_photo_bytes: Optional[bytes] = None,
    bride_photo_bytes: Optional[bytes] = None
) -> Tuple[bytes, str, str]:
    """
    Generates an After Motion Z .amzip package containing project.xml and photos.
    Returns: (package_bytes, filename, mime_type)
    """
    groom_info = None
    if groom_photo_bytes:
        try:
            g_bytes, g_name = process_photo_bytes(groom_photo_bytes)
            groom_info = {"bytes": g_bytes, "filename": g_name}
        except Exception as e:
            print(f"Warning: Failed to process groom photo: {e}")

    bride_info = None
    if bride_photo_bytes:
        try:
            b_bytes, b_name = process_photo_bytes(bride_photo_bytes)
            bride_info = {"bytes": b_bytes, "filename": b_name}
        except Exception as e:
            print(f"Warning: Failed to process bride photo: {e}")

    generated_xml = generate_wedding_xml(
        template_path,
        data,
        font_mode=font_mode,
        groom_photo_info=groom_info,
        bride_photo_info=bride_info
    )

    order_name_en = get_english_order_name(data)
    safe_order_name = sanitize_order_filename(order_name_en) or "Vivah"

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as z:
        # 1. Root project.xml
        z.writestr("project.xml", generated_xml.encode("utf-8"))

        # 2. Add media files to both root and media/ for universal compatibility
        added_files = set()
        for info in [groom_info, bride_info]:
            if info and info["filename"] not in added_files:
                z.writestr(info["filename"], info["bytes"])
                z.writestr(f"media/{info['filename']}", info["bytes"])
                added_files.add(info["filename"])

    package_bytes = zip_buf.getvalue()
    filename = f"{safe_order_name}.amzip"
    return package_bytes, filename, "application/zip"

print("Upgraded XML Engine with Card-Side precedence, dynamic ceremonies & grandparents ready.")
