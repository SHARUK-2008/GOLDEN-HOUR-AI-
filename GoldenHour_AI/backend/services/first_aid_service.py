"""Validated first-aid knowledge base and deterministic lookup service.

All instructions come strictly from this curated knowledge base so unsupported
medical instructions are never generated dynamically.
"""

from typing import Literal

SupportedLanguage = Literal["en", "ta", "te", "hi"]

FIRST_AID_KB: dict[str, dict] = {
    "bleeding": {
        "keywords": ["bleed", "blood", "laceration", "cut", "wound", "hemorrhage", "accident", "trauma"],
        "en": {
            "title": "Severe Bleeding & Trauma First Aid",
            "steps": [
                "Ensure the scene is safe before approaching the patient.",
                "Apply firm, direct pressure to the wound using a clean cloth or sterile bandage.",
                "Do not remove soaked cloths; add fresh layers on top and keep pressing.",
                "If a limb is injured and no fracture is suspected, elevate it slightly above heart level.",
                "Keep the patient lying down, calm, and warm until the ambulance arrives.",
            ],
            "warnings": [
                "Do not remove embedded objects from a deep wound.",
                "Do not apply a tourniquet unless trained and bleeding is life-threatening.",
            ],
        },
        "ta": {
            "title": "கடுமையான இரத்தப்போக்கு முதலுதவி",
            "steps": [
                "நோயாளியை அணுகுவதற்கு முன் சுற்றியுள்ள இடம் பாதுகாப்பாக உள்ளதா என்பதை உறுதிப்படுத்தவும்.",
                "சுத்தமான துணி அல்லது கட்டு கொண்டு காயத்தின் மீது நேரடியாக உறுதியான அழுத்தம் கொடுக்கவும்.",
                "இரத்தத்தில் நனைந்த துணியை அகற்றாமல், அதன் மேல் புதிய துணியை வைத்து அழுத்தவும்.",
                "எலும்பு முறிவு சந்தேகம் இல்லாவிட்டால் காயமடைந்த கையை அல்லது காலை இதய மட்டத்திற்கு சற்று மேலே உயர்த்தவும்.",
                "ஆம்புலன்ஸ் வரும் வரை நோயாளியை அமைதியாகப் படுக்க வைத்து சூடாக வைத்திருக்கவும்.",
            ],
            "warnings": [
                "ஆழமான காயத்தில் சிக்கிய பொருட்களை வெளியே எடுக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "తీవ్రమైన రక్తస్రావం ప్రథమ చికిత్స",
            "steps": [
                "రోగి వద్దకు వెళ్లే ముందు పరిసరాలు సురక్షితంగా ఉన్నాయని నిర్ధారించుకోండి.",
                "శుభ్రమైన గుడ్డ లేదా బ్యాండేజ్‌తో గాయంపై నేరుగా గట్టిగా నొక్కి పట్టుకోండి.",
                "రక్తంతో తడిసిన గుడ్డను తీయకుండా, దానిపై మరో శుభ్రమైన గుడ్డ వేసి నొక్కండి.",
                "ఎముక విరగలేదని నిర్ధారణ అయితే గాయపడిన అవయవాన్ని గుండె స్థాయికి కొంచెం పైకి ఎత్తండి.",
                "అంబులెన్స్ వచ్చే వరకు రోగిని ప్రశాంతంగా పడుకోబెట్టి వెచ్చగా ఉంచండి.",
            ],
            "warnings": [
                "గాయంలో గుచ్చుకున్న వస్తువులను బయటకు తీయవద్దు.",
            ],
        },
        "hi": {
            "title": "गंभीर रक्तस्राव प्राथमिक चिकित्सा",
            "steps": [
                "मरीज़ के पास जाने से पहले सुनिश्चित करें कि आसपास का स्थान सुरक्षित है।",
                "साफ़ कपड़े या पट्टी से घाव पर सीधा और मज़बूत दबाव डालें।",
                "खून से भीगे कपड़े को न हटाएँ; उसके ऊपर एक और साफ़ कपड़ा रखकर दबाएँ।",
                "यदि हड्डी टूटने का संदेह न हो, तो घायल अंग को हृदय के स्तर से थोड़ा ऊपर रखें।",
                "एम्बुलेंस आने तक मरीज़ को शांत लिटाए रखें और शरीर को गर्म रखें।",
            ],
            "warnings": [
                "गहरे घाव में फंसी किसी भी चीज़ को बाहर न निकालें।",
            ],
        },
    },
    "cardiac_arrest": {
        "keywords": ["cardiac", "heart", "chest pain", "unconscious", "not breathing", "pulse", "collapse"],
        "en": {
            "title": "Cardiac / Unresponsive Patient First Aid",
            "steps": [
                "Check responsiveness by tapping the shoulders and shouting loudly.",
                "Check for normal breathing for no more than 10 seconds.",
                "If unresponsive and not breathing normally, start chest compressions: push hard and fast in the center of the chest (100–120 per minute).",
                "Allow the chest to recoil fully between compressions.",
                "If an AED is available nearby, turn it on and follow its voice prompts.",
            ],
            "warnings": [
                "Do not give food or water to an unconscious or chest-pain patient.",
                "Do not leave the patient alone.",
            ],
        },
        "ta": {
            "title": "இதய நோய் / மயக்கம் முதலுதவி",
            "steps": [
                "தோள்களைத் தட்டி உரக்கக் கூப்பிட்டு நோயாளி உணர்வுடன் உள்ளாரா எனப் பார்க்கவும்.",
                "10 வினாடிகளுக்கு மிகாமல் சாதாரண சுவாசம் உள்ளதா எனச் சரிபார்க்கவும்.",
                "சுவாசம் இல்லாவிட்டால் மார்பின் நடுப்பகுதியில் வேகமாகவும் உறுதியாகவும் அழுத்தவும் (நிமிடத்திற்கு 100–120 முறை).",
                "ஒவ்வொரு அழுத்தத்திற்கும் இடையே மார்பு முழுமையாக மேலே எழ அனுமதிக்கவும்.",
                "அருகில் AED கருவி இருந்தால் அதை இயக்கி குரல் வழிகாட்டுதலைப் பின்பற்றவும்.",
            ],
            "warnings": [
                "மயக்கமடைந்த அல்லது நெஞ்சு வலி உள்ள நோயாளிக்கு உணவு அல்லது தண்ணீர் கொடுக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "గుండెపోటు / స్పృహ కోల్పోయిన ప్రథమ చికిత్స",
            "steps": [
                "భుజాలను తట్టి గట్టిగా పిలిచి రోగి స్పందిస్తున్నారో లేదో చూడండి.",
                "10 సెకన్లలోపు సాధారణ శ్వాస ఉందో లేదో పరిశీలించండి.",
                "స్పృహ లేకపోతే మరియు శ్వాస ఆడకపోతే ఛాతీ మధ్యభాగంలో వేగంగా గట్టిగా నొక్కండి (నిమిషానికి 100–120 సార్లు).",
                "ప్రతి నొక్కు తర్వాత ఛాతీ పూర్తిగా పైకి వచ్చేలా చూడండి.",
                "దగ్గరలో AED ఉంటే ఆన్ చేసి దాని సూచనలను పాటించండి.",
            ],
            "warnings": [
                "స్పృహ లేని లేదా ఛాతీ నొప్పి ఉన్న రోగికి ఆహారం లేదా నీరు ఇవ్వవద్దు.",
            ],
        },
        "hi": {
            "title": "हृदय गति रुकने / बेहोशी की प्राथमिक चिकित्सा",
            "steps": [
                "कंधों को थपथपाकर और ज़ोर से बोलकर मरीज़ की प्रतिक्रिया जाँचें।",
                "10 सेकंड से अधिक समय लिए बिना सामान्य साँस की जाँच करें।",
                "यदि कोई प्रतिक्रिया या सामान्य साँस नहीं है, तो छाती के बीच में तेज़ और मज़बूत दबाव (100–120 प्रति मिनट) देना शुरू करें।",
                "हर दबाव के बाद छाती को पूरी तरह ऊपर आने दें।",
                "यदि पास में AED उपलब्ध हो, तो उसे चालू करें और निर्देशों का पालन करें।",
            ],
            "warnings": [
                "बेहोश या सीने के दर्द वाले मरीज़ को खाने या पीने के लिए कुछ न दें।",
            ],
        },
    },
    "burns": {
        "keywords": ["burn", "fire", "scald", "steam", "electric shock", "chemical burn"],
        "en": {
            "title": "Burns First Aid",
            "steps": [
                "Move the person away from the heat source safely.",
                "Cool the burn under cool (not ice-cold) running water for 10 to 20 minutes.",
                "Gently remove rings, watches, or loose clothing near the burn unless stuck to the skin.",
                "Cover the burn loosely with a clean, non-fluffy cloth or sterile dressing.",
            ],
            "warnings": [
                "Do not apply ice, butter, toothpaste, oil, or ointments.",
                "Do not pop blisters or peel stuck clothing.",
            ],
        },
        "ta": {
            "title": "தீக்காயம் முதலுதவி",
            "steps": [
                "பாதிக்கப்பட்டவரை வெப்ப மூலத்திலிருந்து பாதுகாப்பாக அகற்றவும்.",
                "தீக்காயத்தை 10 முதல் 20 நிமிடங்கள் வரை குளிர்ந்த (ஐஸ் அல்லாத) ஓடும் நீரில் குளிரவைக்கவும்.",
                "தோலில் ஒட்டாத நகைகள் அல்லது தளர்வான ஆடைகளை மெதுவாக அகற்றவும்.",
                "சுத்தமான துணி அல்லது கட்டு கொண்டு காயத்தை தளர்வாக மூடவும்.",
            ],
            "warnings": [
                "ஐஸ், வெண்ணெய், பற்பசை அல்லது எண்ணெய் தடவ வேண்டாம்.",
                "கொப்புளங்களை உடைக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "కాలిన గాయాల ప్రథమ చికిత్స",
            "steps": [
                "బాధితుడిని వేడి మూలం నుండి సురక్షితంగా దూరంగా తీసుకెళ్లండి.",
                "కాలిన భాగాన్ని 10 నుండి 20 నిమిషాల పాటు చల్లటి (మంచు కాదు) ప్రవహించే నీటి కింద ఉంచండి.",
                "చర్మానికి అంటుకోకపోతే ఉంగరాలు, గడియారం లేదా వదులుగా ఉన్న బట్టలను మెల్లగా తీసివేయండి.",
                "శుభ్రమైన గుడ్డతో గాయాన్ని వదులుగా కప్పండి.",
            ],
            "warnings": [
                "మంచు, వెన్న, టూత్‌పేస్ట్ లేదా నూనె రాయవద్దు.",
                "బొబ్బలను చిదమవద్దు.",
            ],
        },
        "hi": {
            "title": "जलने की प्राथमिक चिकित्सा",
            "steps": [
                "व्यक्ति को सुरक्षित रूप से आग या गर्मी के स्रोत से दूर ले जाएँ।",
                "जले हुए हिस्से को 10 से 20 मिनट तक ठंडे (बर्फ़ीले नहीं) बहते पानी के नीचे रखें।",
                "यदि कपड़े या गहने त्वचा से चिपके न हों, तो उन्हें धीरे से हटा दें।",
                "साफ़, बिना रेशे वाले कपड़े से घाव को ढीला ढक दें।",
            ],
            "warnings": [
                "बर्फ़, मक्खन, टूथपेस्ट या तेल न लगाएँ।",
                "छालों को न फोड़ें।",
            ],
        },
    },
    "choking": {
        "keywords": ["choke", "choking", "airway", "breathing", "asthma", "suffocating", "respiratory"],
        "en": {
            "title": "Breathing Difficulty & Choking First Aid",
            "steps": [
                "Keep the patient upright in a comfortable position that eases breathing.",
                "Loosen tight clothing around the neck and chest.",
                "If the patient is choking and cannot cough or speak, give up to 5 firm back blows between the shoulder blades, followed by 5 abdominal thrusts if trained.",
                "If the patient becomes unresponsive, begin chest compressions and call for immediate help.",
            ],
            "warnings": [
                "Do not put your fingers blindly into the patient's mouth.",
                "Do not give liquids while the person is struggling to breathe.",
            ],
        },
        "ta": {
            "title": "மூச்சுத்திணறல் முதலுதவி",
            "steps": [
                "நோயாளியை சுவாசிக்க எளிதான நேர் நிலையில் அமர வைக்கவும்.",
                "கழுத்து மற்றும் மார்பைச் சுற்றியுள்ள இறுக்கமான ஆடைகளை தளர்த்தவும்.",
                "உணவு சிக்கி இருமவோ பேசவோ முடியாவிட்டால், தோள்பட்டைகளுக்கு இடையில் 5 முறை உறுதியாகத் தட்டவும்.",
                "மயக்கமடைந்தால் உடனடியாக மார்பு அழுத்தம் கொடுக்கத் தொடங்கவும்.",
            ],
            "warnings": [
                "வாய்க்குள் விரலை விட்டுப் பார்க்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "శ్వాస ఆడకపోవడం / గొంతులో ఇరుక్కోవడం ప్రథమ చికిత్స",
            "steps": [
                "రోగిని శ్వాస తీసుకోవడానికి సౌకర్యంగా నిటారుగా కూర్చోబెట్టండి.",
                "మెడ మరియు ఛాతీ చుట్టూ ఉన్న బిగుతు బట్టలను వదులు చేయండి.",
                "గొంతులో ఏదైనా ఇరుక్కుని దగ్గలేకపోతే, భుజాల మధ్య వీపుపై 5 సార్లు గట్టిగా తట్టండి.",
                "స్పృహ కోల్పోతే వెంటనే ఛాతీ నొక్కులు ప్రారంభించండి.",
            ],
            "warnings": [
                "నోటిలో వేళ్లు పెట్టి చూడవద్దు.",
            ],
        },
        "hi": {
            "title": "साँस लेने में कठिनाई / दम घुटने की प्राथमिक चिकित्सा",
            "steps": [
                "मरीज़ को आरामदायक सीधी स्थिति में बैठाएँ ताकि साँस लेने में आसानी हो।",
                "गले और छाती के आसपास के तंग कपड़ों को ढीला करें।",
                "यदि गले में कुछ फँसने से मरीज़ खांस या बोल नहीं पा रहा है, तो कंधों के बीच पीठ पर 5 मज़बूत थपकियाँ दें।",
                "यदि मरीज़ बेहोश हो जाए, तो तुरंत छाती दबाना शुरू करें।",
            ],
            "warnings": [
                "बिना देखे मुँह के अंदर उँगली न डालें।",
            ],
        },
    },
    "fracture": {
        "keywords": ["fracture", "broken bone", "sprain", "dislocation", "neck", "spine"],
        "en": {
            "title": "Suspected Fracture & Spine Injury First Aid",
            "steps": [
                "Keep the injured limb or body part completely still; support it in the position found.",
                "If trained, immobilize the joint above and below the injury using a padded splint.",
                "Apply a cold pack wrapped in cloth to reduce swelling.",
                "If head, neck, or back injury is suspected, do not move the patient unless in immediate danger.",
            ],
            "warnings": [
                "Do not try to straighten or push a broken bone back into place.",
            ],
        },
        "ta": {
            "title": "எலும்பு முறிவு முதலுதவி",
            "steps": [
                "காயமடைந்த பகுதியை அசைக்காமல் அதே நிலையில் ஆதரவாகப் பிடிக்கவும்.",
                "வீக்கத்தைக் குறைக்க துணியில் சுற்றிய குளிர் ஒத்தடம் கொடுக்கவும்.",
                "தலை, கழுத்து அல்லது முதுகு காயம் சந்தேகம் இருந்தால், உடனடி ஆபத்து இல்லாவிட்டால் நோயாளியை நகர்த்த வேண்டாம்.",
            ],
            "warnings": [
                "உடைந்த எலும்பை நேராக்க முயற்சிக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "ఎముక విరుగుడు ప్రథమ చికిత్స",
            "steps": [
                "గాయపడిన భాగాన్ని కదపకుండా ఉన్న స్థితిలోనే ఆసరాగా పట్టుకోండి.",
                "వాపు తగ్గడానికి గుడ్డలో చుట్టిన చల్లని ప్యాక్ ఉంచండి.",
                "తల, మెడ లేదా వెన్నెముకకు గాయమైనట్లు అనుమానం ఉంటే అత్యవసర ప్రమాదం తప్ప రోగిని కదపవద్దు.",
            ],
            "warnings": [
                "విరిగిన ఎముకను సరిచేయడానికి ప్రయత్నించవద్దు.",
            ],
        },
        "hi": {
            "title": "फ्रैक्चर (हड्डी टूटने) की प्राथमिक चिकित्सा",
            "steps": [
                "चोट वाले अंग को बिल्कुल न हिलाएँ; जिस स्थिति में है उसी में सहारा दें।",
                "सूजन कम करने के लिए कपड़े में लिपटा ठंडा पैक लगाएँ।",
                "यदि सिर, गर्दन या रीढ़ की चोट का संदेह हो, तो तत्काल ख़तरे के बिना मरीज़ को न हिलाएँ।",
            ],
            "warnings": [
                "टूटी हुई हड्डी को सीधा करने की कोशिश न करें।",
            ],
        },
    },
    "general_emergency": {
        "keywords": [],
        "en": {
            "title": "General Emergency First Aid",
            "steps": [
                "Ensure the area is safe for you and the patient.",
                "Keep the patient calm, still, and breathing comfortably.",
                "Loosen any tight clothing around the neck and waist.",
                "Monitor consciousness and breathing until paramedics arrive.",
            ],
            "warnings": [
                "Do not give food, water, or unprescribed medication.",
                "Do not move the patient unnecessarily if trauma is suspected.",
            ],
        },
        "ta": {
            "title": "பொது அவசர முதலுதவி",
            "steps": [
                "உங்களுக்கும் நோயாளிக்கும் சுற்றியுள்ள இடம் பாதுகாப்பாக உள்ளதா என்பதை உறுதிப்படுத்தவும்.",
                "நோயாளியை அமைதியாகவும் அசைவில்லாமலும் வைத்திருக்கவும்.",
                "கழுத்து மற்றும் இடுப்பைச் சுற்றியுள்ள இறுக்கமான ஆடைகளை தளர்த்தவும்.",
                "ஆம்புலன்ஸ் வரும் வரை நோயாளியின் உணர்வு மற்றும் சுவாசத்தைக் கண்காணிக்கவும்.",
            ],
            "warnings": [
                "உணவு, தண்ணீர் அல்லது பரிந்துரைக்கப்படாத மருந்துகளை கொடுக்க வேண்டாம்.",
            ],
        },
        "te": {
            "title": "సాధారణ అత్యవసర ప్రథమ చికిత్స",
            "steps": [
                "మీకు మరియు రోగికి పరిసరాలు సురక్షితంగా ఉన్నాయని నిర్ధారించుకోండి.",
                "రోగిని ప్రశాంతంగా, కదలకుండా ఉంచండి.",
                "మెడ మరియు నడుము చుట్టూ ఉన్న బిగుతు బట్టలను వదులు చేయండి.",
                "అంబులెన్స్ వచ్చే వరకు స్పృహ మరియు శ్వాసను గమనిస్తూ ఉండండి.",
            ],
            "warnings": [
                "ఆహారం, నీరు లేదా డాక్టర్ సూచించని మందులు ఇవ్వవద్దు.",
            ],
        },
        "hi": {
            "title": "सामान्य आपातकालीन प्राथमिक चिकित्सा",
            "steps": [
                "सुनिश्चित करें कि आसपास का क्षेत्र आपके और मरीज़ के लिए सुरक्षित है।",
                "मरीज़ को शांत और स्थिर रखें।",
                "गले और कमर के पास के तंग कपड़ों को ढीला करें।",
                "एम्बुलेंस आने तक मरीज़ की चेतना और साँस की निगरानी करें।",
            ],
            "warnings": [
                "खाना, पानी या बिना डॉक्टर की सलाह की कोई दवा न दें।",
            ],
        },
    },
}


def normalize_language(language: str | None) -> SupportedLanguage:
    """Map language codes/names to a supported regional language key."""
    if not language:
        return "en"
    lang = language.strip().lower()
    mapping: dict[str, SupportedLanguage] = {
        "en": "en",
        "english": "en",
        "ta": "ta",
        "tamil": "ta",
        "te": "te",
        "telugu": "te",
        "hi": "hi",
        "hindi": "hi",
    }
    return mapping.get(lang, "en")


def match_first_aid_category(
    emergency_type: str,
    patient_condition: str = "",
    injury_details: str | None = None,
) -> str:
    """Match emergency text deterministically to a validated KB category."""
    combined = " ".join(
        part for part in [emergency_type, patient_condition, injury_details or ""] if part
    ).lower()

    for category, entry in FIRST_AID_KB.items():
        if category == "general_emergency":
            continue
        if any(keyword in combined for keyword in entry["keywords"]):
            return category
    return "general_emergency"


def get_first_aid_guidance(
    emergency_type: str,
    patient_condition: str = "",
    injury_details: str | None = None,
    language: str | None = "en",
) -> dict:
    """Return validated first-aid steps and warnings in the requested language."""
    lang_code = normalize_language(language)
    category = match_first_aid_category(emergency_type, patient_condition, injury_details)
    entry = FIRST_AID_KB[category]
    localized = entry.get(lang_code, entry["en"])

    return {
        "category": category,
        "title": localized["title"],
        "language": lang_code,
        "steps": localized["steps"],
        "warnings": localized["warnings"],
        "source": "validated_first_aid_kb",
    }
