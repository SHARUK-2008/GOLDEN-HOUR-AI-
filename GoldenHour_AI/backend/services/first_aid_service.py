"""Safety-first validated first-aid knowledge base with red-flag precedence.

Fixes P0.1: Priority red-flag rules (unresponsive, not breathing, unknown
breathing, choking, severe bleeding) ALWAYS execute before general keyword or
BM25 retrieval so a generic word like "accident" never hides a breathing or
cardiac emergency. Handles negation ("not bleeding", "no bleeding") across
English, Tamil, Telugu, and Hindi plus common code-mixed forms.

NOTE: All cards carry review_status='requires_clinician_review' and must be
signed off by local clinical leads before public deployment.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Literal

SupportedLanguage = Literal["en", "ta", "te", "hi"]
CARD_VERSION = "2.0-draft"
REVIEW_STATUS = "requires_clinician_review"

# Strict clinical priority order (highest urgency first).
PRIORITY_ORDER: tuple[str, ...] = (
    "cardiac_arrest",
    "choking",
    "bleeding",
    "burns",
    "fracture",
    "general_emergency",
)

FIRST_AID_KB: dict[str, dict] = {
    "cardiac_arrest": {
        "keywords": [
            "cardiac", "heart", "chest pain", "unconscious", "unresponsive",
            "not breathing", "no breath", "stopped breathing", "unknown breathing",
            "breathing unknown", "not waking", "no pulse", "collapse", "cpr",
            "breathless", "difficulty breathing", "gasping",
            # Tanglish / Hinglish / Tenglish & native script
            "சுவாசம் இல்லை", "மூச்சு இல்லை", "மயக்கம்", "நெஞ்சு வலி", "moochu illa", "mayakkam",
            "శ్వాస లేదు", "స్పృహ లేదు", "ఛాతీ నొప్పి", "spruha ledu", "swasa ledu",
            "सांस नहीं", "साँस नहीं", "बेहोश", "सीने में दर्द", "behosh", "saans nahi",
        ],
        "en": {
            "title": "Unresponsive / Breathing / Cardiac Priority",
            "steps": [
                "Ensure scene safety and keep calling for professional emergency help (108 / 112).",
                "Check responsiveness by tapping shoulders and shouting clearly.",
                "Check for normal breathing for no more than 10 seconds.",
                "If unresponsive and not breathing normally, trained responders should begin chest compressions (center of chest, 100–120/min).",
                "If breathing is uncertain, stay on the line with 108 / 112 and follow dispatcher guidance; bring an AED if available.",
            ],
            "warnings": [
                "Do not give food, water, or medicine to an unresponsive or chest-pain patient.",
                "Do not leave the patient alone while waiting for help.",
            ],
        },
        "ta": {
            "title": "மயக்கம் / சுவாசம் / இதய அவசர முன்னுரிமை",
            "steps": [
                "இடம் பாதுகாப்பாக உள்ளதா எனப் பார்த்து 108 / 112 அவசர எண்ணைத் தொடர்பு கொள்ளவும்.",
                "தோள்களைத் தட்டி உரக்கக் கூப்பிட்டு உணர்வு உள்ளதா எனச் சரிபார்க்கவும்.",
                "10 வினாடிகளுக்கு மிகாமல் சாதாரண சுவாசம் உள்ளதா எனப் பார்க்கவும்.",
                "சுவாசம் இல்லாவிட்டால் பயிற்சி பெற்றவர்கள் மார்பின் நடுப்பகுதியில் அழுத்தம் (நிமிடத்திற்கு 100–120) தொடங்கவும்.",
                "சுவாசம் குறித்து சந்தேகம் இருந்தால் 108 / 112 ஆபரேட்டரின் வழிகாட்டுதலைப் பின்பற்றவும்; AED இருந்தால் கொண்டு வரவும்.",
            ],
            "warnings": [
                "மயக்கமடைந்த அல்லது நெஞ்சு வலி உள்ளவர்களுக்கு உணவு, தண்ணீர் அல்லது மருந்து கொடுக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "స్పృహ లేకపోవడం / శ్వాస / గుండె అత్యవసర ప్రాధాన్యం",
            "steps": [
                "పరిసరాలు సురక్షితంగా ఉన్నాయని నిర్ధారించుకుని 108 / 112 కు కాల్ చేయండి.",
                "భుజాలను తట్టి గట్టిగా పిలిచి స్పందిస్తున్నారో లేదో చూడండి.",
                "10 సెకన్లలోపు సాధారణ శ్వాస ఉందో లేదో పరిశీలించండి.",
                "శ్వాస ఆగిపోయినట్లయితే శిక్షణ పొందినవారు ఛాతీ మధ్యలో నొక్కులు (నిమిషానికి 100–120) ప్రారంభించండి.",
                "శ్వాసపై అనుమానం ఉంటే 108 / 112 ఆపరేటర్ సూచనలను పాటించండి; AED అందుబాటులో ఉంటే తీసుకురండి.",
            ],
            "warnings": [
                "స్పృహ లేని లేదా ఛాతీ నొప్పి ఉన్న రోగికి ఆహారం, నీరు లేదా మందులు ఇవ్వవద్దు.",
            ],
        },
        "hi": {
            "title": "बेहोशी / साँस / हृदय आपातकालीन प्राथमिकता",
            "steps": [
                "स्थान सुरक्षित सुनिश्चित करें और 108 / 112 आपातकालीन सेवा को तुरंत कॉल करें।",
                "कंधों को थपथपाकर और ज़ोर से बोलकर प्रतिक्रिया जाँचें।",
                "10 सेकंड से अधिक समय लिए बिना सामान्य साँस जाँचें।",
                "यदि साँस नहीं चल रही है तो प्रशिक्षित व्यक्ति छाती के बीच दबाव (100–120 प्रति मिनट) शुरू करें।",
                "यदि साँस अनिश्चित है तो 108 / 112 ऑपरेटर के निर्देशों का पालन करें; उपलब्ध हो तो AED लाएँ।",
            ],
            "warnings": [
                "बेहोश या सीने के दर्द वाले व्यक्ति को खाना, पानी या दवा न दें।",
            ],
        },
    },
    "choking": {
        "keywords": [
            "chok", "airway blocked", "swallowed", "cannot breathe", "can't breathe",
            "தொண்டையில் சிக்கி", "గొంతులో ఇరుక్కుని", "गले में फंस",
        ],
        "en": {
            "title": "Choking / Airway Obstruction",
            "steps": [
                "Ask if the person can cough or speak.",
                "If they can cough forcefully, encourage continued coughing and monitor closely.",
                "If they cannot breathe, speak, or cough, call 108 / 112 immediately and follow dispatcher instructions.",
                "Stay with the patient; if they become unresponsive, follow Breathing / Cardiac priority steps.",
            ],
            "warnings": [
                "Do not hit the back of someone who is coughing effectively.",
                "Do not blindly push fingers into the mouth.",
            ],
        },
        "ta": {
            "title": "தொண்டை அடைப்பு முதலுதவி",
            "steps": [
                "நோயாளியால் இருமவோ பேசவோ முடிகிறதா எனக் கேளுங்கள்.",
                "பலமாக இரும முடிந்தால் தொடர்ந்து இரும ஊக்குவிக்கவும்.",
                "பேசவோ சுவாசிக்கவோ முடியாவிட்டால் உடனே 108 / 112 அழைத்து வழிகாட்டுதல் பெறவும்.",
                "நோயாளி மயக்கமடைந்தால் சுவாச/இதய முன்னுரிமை படிகளைப் பின்பற்றவும்.",
            ],
            "warnings": ["வாய்க்குள் விரலை விட்டு குருட்டாம்போக்காக எடுக்க முயற்சிக்க வேண்டாம்."],
        },
        "te": {
            "title": "గొంతులో ఇరుక్కోవడం ప్రథమ చికిత్స",
            "steps": [
                "రోగి దగ్గగలరా లేదా మాట్లాడగలరా అని అడగండి.",
                "బలంగా దగ్గుతుంటే దగ్గమని ప్రోత్సహిస్తూ గమనించండి.",
                "శ్వాస లేదా మాట రాకపోతే వెంటనే 108 / 112 కు కాల్ చేసి సూచనలు పాటించండి.",
                "స్పృహ కోల్పోతే శ్వాస / గుండె ప్రాధాన్యత సూచనలను పాటించండి.",
            ],
            "warnings": ["నోటిలోకి వేళ్లు పెట్టి బలవంతంగా తీయడానికి ప్రయత్నించవద్దు."],
        },
        "hi": {
            "title": "गला घुटने (चोकिंग) की प्राथमिक चिकित्सा",
            "steps": [
                "पूछें कि क्या व्यक्ति खाँस या बोल सकता है।",
                "यदि वह ज़ोर से खाँस रहा है, तो खाँसते रहने को कहें और नज़र रखें।",
                "यदि साँस या बोलना बंद है, तो तुरंत 108 / 112 पर कॉल कर निर्देश लें।",
                "बेहोश होने पर साँस / हृदय प्राथमिकता के चरण अपनाएँ।",
            ],
            "warnings": ["मुँह में बिना देखे उंगली डालकर निकालने की कोशिश न करें।"],
        },
    },
    "bleeding": {
        # NOTE: generic words "accident" and "trauma" intentionally removed (fixes P0.1).
        "keywords": [
            "bleed", "blood", "laceration", "deep cut", "wound", "hemorrhage", "gushing",
            "இரத்தம்", "ரத்தம்", "raththam", "raktham", "రక్తం", "రక్తస్రావం", "खून", "रक्तस्राव", "khoon",
        ],
        "en": {
            "title": "Severe Bleeding First Aid",
            "steps": [
                "Ensure scene safety before approaching; call 108 / 112 for heavy bleeding.",
                "Apply firm, direct pressure to the wound with a clean cloth or sterile dressing.",
                "Do not remove soaked cloths; add fresh layers on top and keep pressing.",
                "Keep the patient lying down, calm, and warm until emergency crews arrive.",
            ],
            "warnings": [
                "Do not remove deeply embedded objects from a wound.",
                "Do not apply a tourniquet unless trained and bleeding is life-threatening.",
            ],
        },
        "ta": {
            "title": "கடுமையான இரத்தப்போக்கு முதலுதவி",
            "steps": [
                "இடம் பாதுகாப்பாக உள்ளதா என உறுதிப்படுத்தி 108 / 112 அழைக்கவும்.",
                "சுத்தமான துணி கொண்டு காயத்தின் மீது நேரடியாக உறுதியான அழுத்தம் கொடுக்கவும்.",
                "நனைந்த துணியை அகற்றாமல் அதன் மேல் புதிய துணி வைத்து அழுத்தவும்.",
                "குழு வரும் வரை நோயாளியை அமைதியாகவும் சூடாகவும் படுக்க வைத்திருக்கவும்.",
            ],
            "warnings": ["ஆழமான காயத்தில் சிக்கிய பொருட்களை வெளியே எடுக்க வேண்டாம்."],
        },
        "te": {
            "title": "తీవ్రమైన రక్తస్రావం ప్రథమ చికిత్స",
            "steps": [
                "పరిసరాలు సురక్షితంగా ఉన్నాయని నిర్ధారించుకుని 108 / 112 కు కాల్ చేయండి.",
                "శుభ్రమైన గుడ్డతో గాయంపై నేరుగా గట్టిగా నొక్కి పట్టుకోండి.",
                "తడిసిన గుడ్డను తీయకుండా దానిపై మరో గుడ్డ వేసి నొక్కండి.",
                "అంబులెన్స్ వచ్చే వరకు రోగిని ప్రశాంతంగా పడుకోబెట్టి వెచ్చగా ఉంచండి.",
            ],
            "warnings": ["గాయంలో గుచ్చుకున్న వస్తువులను బయటకు తీయవద్దు."],
        },
        "hi": {
            "title": "गंभीर रक्तस्राव प्राथमिक चिकित्सा",
            "steps": [
                "स्थान सुरक्षित सुनिश्चित करें और भारी रक्तस्राव के लिए 108 / 112 पर कॉल करें।",
                "साफ़ कपड़े से घाव पर सीधा और मज़बूत दबाव बनाए रखें।",
                "भीगे कपड़े को न हटाएँ; उसके ऊपर नया कपड़ा रखकर दबाएँ।",
                "टीम आने तक मरीज़ को शांत लिटाकर गर्म रखें।",
            ],
            "warnings": ["गहरे घाव में फंसी किसी भी चीज़ को बाहर न निकालें।"],
        },
    },
    "burns": {
        "keywords": ["burn", "fire", "scald", "electric shock", "acid", "தீக்காயம்", "కాలిన", "जलन", "जला"],
        "en": {
            "title": "Burns First Aid",
            "steps": [
                "Move the person away from the heat/electrical source only if safe.",
                "Cool the burn gently under cool (not ice-cold) running water for up to 20 minutes.",
                "Remove tight rings/watches near the area before swelling starts if not stuck.",
                "Cover loosely with a clean non-fluffy cloth or sterile dressing.",
            ],
            "warnings": [
                "Do not apply ice, butter, oil, toothpaste, or turmeric.",
                "Do not pop blisters or peel stuck clothing.",
            ],
        },
        "ta": {
            "title": "தீக்காயம் முதலுதவி",
            "steps": [
                "பாதுகாப்பாக இருந்தால் மட்டுமே தீ/மின் மூலத்திலிருந்து நகர்த்தவும்.",
                "சாதாரண குளிர்ந்த (ஐஸ் அல்ல) ஓடும் நீரில் 20 நிமிடங்கள் வரை குளிர்விக்கவும்.",
                "ஒட்டிக்கொள்ளாத நகைகள்/கடிகாரங்களை அகற்றவும்.",
                "சுத்தமான துணியால் தளர்வாக மூடவும்.",
            ],
            "warnings": ["ஐஸ், எண்ணெய், வெண்ணெய் அல்லது பற்பசை பூச வேண்டாம்."],
        },
        "te": {
            "title": "కాలిన గాయాలు ప్రథమ చికిత్స",
            "steps": [
                "సురక్షితంగా ఉంటేనే వేడి/విద్యుత్ మూలం నుండి దూరంగా తరలించండి.",
                "సాధారణ చల్లని (ఐస్ కాదు) పారే నీటి కింద 20 నిమిషాల వరకు చల్లబరచండి.",
                "అంటుకోకపోతే ఉంగరాలు లేదా వాచీలను తీసేయండి.",
                "శుభ్రమైన గుడ్డతో వదులుగా కప్పండి.",
            ],
            "warnings": ["ఐస్, నూనె, వెన్న లేదా టూత్‌పేస్ట్ పూయవద్దు."],
        },
        "hi": {
            "title": "जलने पर प्राथमिक चिकित्सा",
            "steps": [
                "सुरक्षित होने पर ही आग या बिजली के स्रोत से दूर हटाएँ।",
                "सामान्य ठंडे (बर्फ़ नहीं) बहते पानी में 20 मिनट तक ठंडा करें।",
                "अगर चिपका न हो तो घड़ी या अंगूठी उतार दें।",
                "साफ़ कपड़े से ढीला ढँक दें।",
            ],
            "warnings": ["बर्फ़, तेल, घी, मक्खन या टूथपेस्ट न लगाएँ।"],
        },
    },
    "fracture": {
        "keywords": ["fracture", "broken bone", "sprain", "spine", "neck injury", "எலும்பு", "ఎముక", "हड्डी", "फ्रैक्चर"],
        "en": {
            "title": "Suspected Fracture / Spine Safety",
            "steps": [
                "Do not move the injured person unless there is immediate danger (fire/traffic).",
                "Support the injured limb in the position found using folded cloth if comfortable.",
                "Keep the head, neck, and back aligned if a fall or road crash occurred.",
                "Monitor breathing and responsiveness continuously until EMS arrives.",
            ],
            "warnings": [
                "Do not attempt to straighten or realign a broken bone.",
            ],
        },
        "ta": {
            "title": "எலும்பு முறிவு / முதுகெலும்பு பாதுகாப்பு",
            "steps": [
                "உடனடி ஆபத்து இல்லாவிட்டால் நோயாளியை நகர்த்த வேண்டாம்.",
                "காயமடைந்த பகுதியை உள்ள நிலையிலேயே ஆதாரமாகப் பிடித்து வைக்கவும்.",
                "தலை, கழுத்து, முதுகை அசைக்காமல் வைத்திருக்கவும்.",
                "ஆம்புலன்ஸ் வரும் வரை சுவாசத்தைக் கண்காணிக்கவும்.",
            ],
            "warnings": ["உடைந்த எலும்பை நேராக்க முயற்சிக்க வேண்டாம்."],
        },
        "te": {
            "title": "ఎముక విరుగుడు / వెన్నెముక భద్రత",
            "steps": [
                "తక్షణ ప్రమాదం లేకపోతే రోగిని కదపవద్దు.",
                "గాయపడిన భాగాన్ని ఉన్న స్థితిలోనే ఆసరాగా ఉంచండి.",
                "తల, మెడ, వెన్నెముక కదలకుండా జాగ్రత్త వహించండి.",
                "అంబులెన్స్ వచ్చే వరకు శ్వాసను గమనిస్తూ ఉండండి.",
            ],
            "warnings": ["విరిగిన ఎముకను సరిచేయడానికి ప్రయత్నించవద్దు."],
        },
        "hi": {
            "title": "फ्रैक्चर / रीढ़ सुरक्षा",
            "steps": [
                "तत्काल ख़तरा न हो तो घायल व्यक्ति को बिल्कुल न हिलाएँ।",
                "चोट वाले अंग को उसी स्थिति में सहारा दें।",
                "सिर, गर्दन और रीढ़ को स्थिर रखें।",
                "टीम आने तक साँस और चेतना पर नज़र रखें।",
            ],
            "warnings": ["टूटी हुई हड्डी को सीधा करने की कोशिश न करें।"],
        },
    },
    "general_emergency": {
        "keywords": [],
        "en": {
            "title": "General Emergency Support",
            "steps": [
                "Ensure the scene is safe for you and the patient before approaching.",
                "Call 108 / 112 immediately and share your nearest landmark and travel direction.",
                "Keep the patient still, calm, and breathing comfortably.",
                "Watch continuously for changes in breathing or consciousness until help arrives.",
            ],
            "warnings": [
                "Do not give food, water, or unprescribed medicine.",
                "Do not move a crash victim unnecessarily if spinal trauma is possible.",
            ],
        },
        "ta": {
            "title": "பொது அவசர உதவி",
            "steps": [
                "இடம் பாதுகாப்பாக உள்ளதா என உறுதிப்படுத்தவும்.",
                "உடனே 108 / 112 அழைத்து அடையாளம் மற்றும் திசையை தெரிவிக்கவும்.",
                "நோயாளியை அமைதியாகவும் அசைவில்லாமலும் வைத்திருக்கவும்.",
                "சுவாசம் அல்லது உணர்வு மாற்றங்களைக் கண்காணிக்கவும்.",
            ],
            "warnings": ["உணவு, தண்ணீர் அல்லது பரிந்துரைக்கப்படாத மருந்து கொடுக்க வேண்டாம்."],
        },
        "te": {
            "title": "సాధారణ అత్యవసర సహాయం",
            "steps": [
                "పరిసరాలు సురక్షితంగా ఉన్నాయని నిర్ధారించుకోండి.",
                "వెంటనే 108 / 112 కు కాల్ చేసి ల్యాండ్‌మార్క్ మరియు దిశను చెప్పండి.",
                "రోగిని ప్రశాంతంగా, కదలకుండా ఉంచండి.",
                "శ్వాస లేదా స్పృహలో మార్పులను గమనిస్తూ ఉండండి.",
            ],
            "warnings": ["ఆహారం, నీరు లేదా సూచించని మందులు ఇవ్వవద్దు."],
        },
        "hi": {
            "title": "सामान्य आपातकालीन सहायता",
            "steps": [
                "आसपास का स्थान सुरक्षित सुनिश्चित करें।",
                "तुरंत 108 / 112 पर कॉल कर लैंडमार्क और दिशा बताएँ।",
                "मरीज़ को शांत और स्थिर रखें।",
                "साँस और चेतना में किसी भी बदलाव पर नज़र रखें।",
            ],
            "warnings": ["खाना, पानी या बिना सलाह की दवा न दें।"],
        },
    },
}

# Negation markers checked locally around bleeding/burns/fracture (never used to dismiss breathing risk!).
_NEGATION_PATTERNS = {
    "bleeding": [
        r"\bno\s+(?:visible\s+)?bleed\w*",
        r"\bnot\s+bleed\w*",
        r"\bwithout\s+bleed\w*",
        r"இரத்தம்\s+இல்லை",
        r"రక్తం\s+లేదు",
        r"खून\s+नहीं",
    ],
    "burns": [r"\bno\s+burn\w*", r"\bnot\s+burn\w*"],
    "fracture": [r"\bno\s+fracture\w*", r"\bnot\s+broken\b"],
}

# High-priority breathing/consciousness uncertainty ALWAYS escalates to cardiac_arrest priority.
_CRITICAL_RED_FLAG_PATTERNS: list[str] = [
    r"\bnot\s+breath\w*",
    r"\bno\s+breath\w*",
    r"\bstopped\s+breath\w*",
    r"\bunknown\s+breath\w*",
    r"\bunsure\s+(?:if\s+)?breath\w*",
    r"\bbreath\w*\s+(?:unknown|unclear|unsure|stopped|absent)",
    r"\bunconscious\b",
    r"\bunresponsive\b",
    r"\bnot\s+waking\b",
    r"\bno\s+pulse\b",
    r"\bchest\s+pain\b",
    r"\bheart\s+attack\b",
    r"\bcardiac\s+arrest\b",
    r"\bgasping\b",
    r"சுவாசம்\s+இல்லை",
    r"மூச்சு\s+இல்லை",
    r"மயக்கம்",
    r"శ్వాస\s+లేదు",
    r"స్పృహ\s+లేదు",
    r"सांस\s+नहीं",
    r"साँस\s+नहीं",
    r"बेहोश",
    r"moochu\s+illa",
    r"mayakkam",
    r"spruha\s+ledu",
    r"swasa\s+ledu",
    r"saans\s+nahi",
]


def normalize_language(language: str | None) -> SupportedLanguage:
    if not language:
        return "en"
    lang = language.strip().lower()
    mapping: dict[str, SupportedLanguage] = {
        "en": "en", "english": "en",
        "ta": "ta", "tamil": "ta",
        "te": "te", "telugu": "te",
        "hi": "hi", "hindi": "hi",
    }
    return mapping.get(lang, "en")


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+", (text or "").lower())


def _is_negated(combined: str, category: str) -> bool:
    return any(re.search(pat, combined) for pat in _NEGATION_PATTERNS.get(category, []))


def _bm25_category_match(combined: str) -> str | None:
    """Lightweight BM25 fallback across validated category keyword corpora."""
    query_tokens = _tokenize(combined)
    if not query_tokens:
        return None
    docs: dict[str, list[str]] = {}
    for cat in PRIORITY_ORDER:
        if cat == "general_emergency" or _is_negated(combined, cat):
            continue
        corpus_text = " ".join(FIRST_AID_KB[cat]["keywords"]) + " " + FIRST_AID_KB[cat]["en"]["title"]
        docs[cat] = _tokenize(corpus_text)

    if not docs:
        return None
    n_docs = len(docs)
    avgdl = sum(len(v) for v in docs.values()) / max(n_docs, 1)
    k1, b = 1.5, 0.75
    best_cat, best_score = None, 0.0

    for cat, doc_tokens in docs.items():
        counts = Counter(doc_tokens)
        dl = len(doc_tokens)
        score = 0.0
        for q in query_tokens:
            if q not in counts:
                continue
            df = sum(1 for d in docs.values() if q in d)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            tf = counts[q]
            score += idf * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / max(avgdl, 1.0)))
        if score > best_score:
            best_score = score
            best_cat = cat
    return best_cat if best_score > 0.3 else None


def match_first_aid_with_meta(
    emergency_type: str,
    patient_condition: str = "",
    injury_details: str | None = None,
) -> dict:
    """Match deterministically using red-flag precedence before BM25 retrieval."""
    combined = " ".join(
        part for part in [emergency_type, patient_condition, injury_details or ""] if part
    ).lower()

    # Step 1: Hard red-flag rule layer ALWAYS wins over lower-priority matches.
    matched_flags = [pat for pat in _CRITICAL_RED_FLAG_PATTERNS if re.search(pat, combined)]
    if matched_flags:
        return {
            "category": "cardiac_arrest",
            "match_reason": "red_flag_priority_override",
            "suppressed_lower_priority": any(
                kw in combined for kw in FIRST_AID_KB["bleeding"]["keywords"]
            ),
            "negations_detected": [
                cat for cat in _NEGATION_PATTERNS if _is_negated(combined, cat)
            ],
        }

    # Step 2: Strict priority-ordered keyword check honoring negation.
    for category in PRIORITY_ORDER:
        if category == "general_emergency":
            continue
        if _is_negated(combined, category):
            continue
        if any(kw in combined for kw in FIRST_AID_KB[category]["keywords"]):
            return {
                "category": category,
                "match_reason": "priority_keyword_rule",
                "suppressed_lower_priority": False,
                "negations_detected": [
                    cat for cat in _NEGATION_PATTERNS if _is_negated(combined, cat)
                ],
            }

    # Step 3: Lightweight BM25 fallback.
    bm25_cat = _bm25_category_match(combined)
    if bm25_cat:
        return {
            "category": bm25_cat,
            "match_reason": "bm25_local_retrieval",
            "suppressed_lower_priority": False,
            "negations_detected": [
                cat for cat in _NEGATION_PATTERNS if _is_negated(combined, cat)
            ],
        }

    return {
        "category": "general_emergency",
        "match_reason": "safe_general_fallback",
        "suppressed_lower_priority": False,
        "negations_detected": [
            cat for cat in _NEGATION_PATTERNS if _is_negated(combined, cat)
        ],
    }


def match_first_aid_category(
    emergency_type: str,
    patient_condition: str = "",
    injury_details: str | None = None,
) -> str:
    return match_first_aid_with_meta(emergency_type, patient_condition, injury_details)["category"]


def get_first_aid_guidance(
    emergency_type: str,
    patient_condition: str = "",
    injury_details: str | None = None,
    language: str | None = "en",
) -> dict:
    """Return versioned, review-tagged guidance in the requested language."""
    lang_code = normalize_language(language)
    meta = match_first_aid_with_meta(emergency_type, patient_condition, injury_details)
    entry = FIRST_AID_KB[meta["category"]]
    localized = entry.get(lang_code, entry["en"])

    return {
        "category": meta["category"],
        "title": localized["title"],
        "language": lang_code,
        "steps": localized["steps"],
        "warnings": localized["warnings"],
        "source": f"validated_first_aid_kb@{CARD_VERSION}",
        "card_version": CARD_VERSION,
        "review_status": REVIEW_STATUS,
        "match_reason": meta["match_reason"],
        "suppressed_lower_priority": meta["suppressed_lower_priority"],
        "negations_detected": meta["negations_detected"],
    }


def export_offline_bundle() -> dict:
    """Export curated KB as a self-contained JSON bundle for Flutter offline cache."""
    return {
        "card_version": CARD_VERSION,
        "review_status": REVIEW_STATUS,
        "priority_order": list(PRIORITY_ORDER),
        "critical_red_flag_patterns": _CRITICAL_RED_FLAG_PATTERNS,
        "negation_patterns": _NEGATION_PATTERNS,
        "categories": FIRST_AID_KB,
    }
