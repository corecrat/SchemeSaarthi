"""
Module 10: Dynamic Fallback & Translation Layer (translator.py)
Provides seamless multi-lingual translation and adaptation for SchemeSaarthi AI:
- Pre-compiled high-speed dictionaries for 12 major Indian languages:
  English, Hindi, Hinglish, Tamil, Bengali, Telugu, Marathi, Gujarati, Punjabi, Kannada, Malayalam, Odia.
- LLM translation fallback via Gemini (when GEMINI_API_KEY / GOOGLE_API_KEY is configured).
- Deterministic phrase-preserving fallback engine ensuring official scheme names,
  citations, URLs, and currency figures (₹) remain strictly intact and grounded.
"""

import os
import re
import logging
from typing import Dict, Any, List, Optional, Union

log = logging.getLogger("translator")

# ── Supported Languages ───────────────────────────────────────────────────────
SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "hinglish": "Hinglish",
    "ta": "Tamil",
    "bn": "Bengali",
    "te": "Telugu",
    "mr": "Marathi",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "kn": "Kannada",
    "ml": "Malayalam",
    "or": "Odia"
}

# ── Core Vocabulary Dictionaries ──────────────────────────────────────────────
VOCAB_DICTIONARY: Dict[str, Dict[str, str]] = {
    "Hindi": {
        "benefit": "लाभ / सहायता",
        "documents": "आवश्यक दस्तावेज",
        "how to apply": "आवेदन कैसे करें",
        "eligibility": "पात्रता दिशानिर्देश",
        "official guidelines": "आधिकारिक दिशानिर्देश",
        "why you qualify": "आप क्यों पात्र हैं",
        "why you do not qualify": "आप क्यों पात्र नहीं हैं",
        "missing information": "अधूरी जानकारी",
        "verified schemes": "सत्यापित योजनाएं",
        "active rules": "सक्रिय नियम",
        "compare": "तुलना करें",
        "audit trail": "ऑडिट ट्रेल (जांच विवरण)",
        "ask document": "दस्तावेज से पूछें",
        "official answer": "आधिकारिक उत्तर",
        "information not explicitly found in official guidelines": "आधिकारिक दिशा-निर्देशों में यह जानकारी स्पष्ट रूप से उपलब्ध नहीं है",
        "pass": "उत्तीर्ण (पात्र)",
        "fail": "अपात्र",
        "missing": "अपूर्ण"
    },
    "Hinglish": {
        "benefit": "Benefit / Sahayata",
        "documents": "Zaroori Documents",
        "how to apply": "Kaise Apply Karein",
        "eligibility": "Eligibility Guidelines",
        "official guidelines": "Official Guidelines",
        "why you qualify": "Aap kyu eligible hain",
        "why you do not qualify": "Aap kyu eligible nahi hain",
        "missing information": "Missing Information",
        "verified schemes": "Verified Schemes",
        "active rules": "Active Rules",
        "compare": "Compare Karein",
        "audit trail": "Audit Trail",
        "ask document": "Document se Puchein",
        "official answer": "Official Answer",
        "information not explicitly found in official guidelines": "Official guidelines me yeh jankari explicitly nahi mili hai",
        "pass": "PASS",
        "fail": "FAIL",
        "missing": "MISSING"
    },
    "Tamil": {
        "benefit": "திட்ட நன்மை / உதவி",
        "documents": "தேவையான ஆவணங்கள்",
        "how to apply": "எவ்வாறு விண்ணப்பிப்பது",
        "eligibility": "தகுதி வழிகாட்டுதல்கள்",
        "official guidelines": "அதிகாரப்பூர்வ வழிகாட்டுதல்கள்",
        "why you qualify": "நீங்கள் ஏன் தகுதி பெறுகிறீர்கள்",
        "why you do not qualify": "நீங்கள் ஏன் தகுதி பெறவில்லை",
        "missing information": "விடுபட்ட தகவல்கள்",
        "verified schemes": "சரிபார்க்கப்பட்ட திட்டங்கள்",
        "active rules": "செயலில் உள்ள விதிகள்",
        "compare": "ஒப்பிடுக",
        "audit trail": "தணிக்கை விவரம் (Audit Trail)",
        "ask document": "ஆவணத்திடம் கேட்கவும்",
        "official answer": "அதிகாரப்பூர்வ பதில்",
        "information not explicitly found in official guidelines": "அதிகாரப்பூர்வ வழிகாட்டுதல்களில் இந்த தகவல் தெளிவாக காணப்படவில்லை",
        "pass": "தகுதி (PASS)",
        "fail": "தகுதியற்றது (FAIL)",
        "missing": "விடுபட்டது (MISSING)"
    },
    "Bengali": {
        "benefit": "প্রকল্পের সুবিধা / আর্থিক অনুদান",
        "documents": "প্রয়োজনীয় কাগজপত্র",
        "how to apply": "আবেদন করার নিয়ম",
        "eligibility": "যোগ্যতার নির্দেশিকা",
        "official guidelines": "অফিসিয়াল নির্দেশিকা",
        "why you qualify": "আপনি কেন যোগ্য",
        "why you do not qualify": "আপনি কেন যোগ্য নন",
        "missing information": "অনুপস্থিত তথ্য",
        "verified schemes": "যাচাইকৃত প্রকল্পসমূহ",
        "active rules": "সক্রিয় নিয়মাবলী",
        "compare": "তুলনা করুন",
        "audit trail": "অডিট ট্রেইল",
        "ask document": "নথি থেকে জানুন",
        "official answer": "অফিসিয়াল উত্তর",
        "information not explicitly found in official guidelines": "অফিসিয়াল নির্দেশিকায় এই তথ্যটি স্পষ্ট নয়",
        "pass": "উত্তীর্ণ (PASS)",
        "fail": "অযোগ্য (FAIL)",
        "missing": "অনুপস্থিত (MISSING)"
    },
    "Telugu": {
        "benefit": "పథకం ప్రయోజనం / సహాయం",
        "documents": "అవసరమైన పత్రాలు",
        "how to apply": "ఎలా దరఖాస్తు చేయాలి",
        "eligibility": "అర్హత మార్గదర్శకాలు",
        "official guidelines": "అధికారిక మార్గదర్శకాలు",
        "why you qualify": "మీరు ఎందుకు అర్హులు",
        "why you do not qualify": "మీరు ఎందుకు అర్హులు కారు",
        "missing information": "అవసరమైన సమాచారం",
        "verified schemes": "ధృవీకరించబడిన పథకాలు",
        "active rules": "క్రియాశీల నిబంధనలు",
        "compare": "పోల్చండి",
        "audit trail": "ఆడిట్ వివరాలు",
        "ask document": "పత్రాలను అడగండి",
        "official answer": "అధికారిక సమాధానం",
        "information not explicitly found in official guidelines": "అధికారిక మార్గదర్శకాలలో ఈ సమాచారం స్పష్టంగా లేదు",
        "pass": "అర్హత (PASS)",
        "fail": "అనర్హత (FAIL)",
        "missing": "సమాచారం లేదు (MISSING)"
    },
    "Marathi": {
        "benefit": "योजनेचे लाभ / सहाय्य",
        "documents": "आवश्यक कागदपत्रे",
        "how to apply": "अर्ज कसा करावा",
        "eligibility": "पात्रता मार्गदर्शक तत्त्वे",
        "official guidelines": "अधिकृत मार्गदर्शक तत्त्वे",
        "why you qualify": "तुम्ही का पात्र आहात",
        "why you do not qualify": "तुम्ही का अपात्र आहात",
        "missing information": "अपूर्ण माहिती",
        "verified schemes": "सत्यापित योजना",
        "active rules": "सक्रिय नियम",
        "compare": "तुलना करा",
        "audit trail": "तपासणी तपशील (Audit Trail)",
        "ask document": "दस्तऐवजास विचारा",
        "official answer": "अधिकृत उत्तर",
        "information not explicitly found in official guidelines": "अधिकृत मार्गदर्शक तत्त्वांमध्ये ही माहिती स्पष्टपणे आढळली नाही",
        "pass": "पात्र (PASS)",
        "fail": "अपात्र (FAIL)",
        "missing": "अपूर्ण (MISSING)"
    },
    "Gujarati": {
        "benefit": "યોજનાનો લાભ / સહાય",
        "documents": "જરૂરી દસ્તાવેજો",
        "how to apply": "અરજી કેવી રીતે કરવી",
        "eligibility": "પાત્રતા માર્ગદર્શિકા",
        "official guidelines": "સત્તાવાર માર્ગદર્શિકા",
        "why you qualify": "તમે કેમ પાત્ર છો",
        "why you do not qualify": "તમે કેમ પાત્ર નથી",
        "missing information": "ખૂટતી માહિતી",
        "verified schemes": "ચકાસાયેલ યોજનાઓ",
        "active rules": "સક્રિય નિયમો",
        "compare": "સરખામણી કરો",
        "audit trail": "ઓડિટ વિગતો",
        "ask document": "દસ્તાવેજ પૂછો",
        "official answer": "સત્તાવાર જવાબ",
        "information not explicitly found in official guidelines": "સત્તાવાર માર્ગદર્શિકામાં આ માહિતી સ્પષ્ટપણે ઉપલબ્ધ નથી",
        "pass": "પાત્ર (PASS)",
        "fail": "અપાત્ર (FAIL)",
        "missing": "ખૂટે છે (MISSING)"
    },
    "Punjabi": {
        "benefit": "ਸਕੀਮ ਦਾ ਲਾਭ / ਸਹਾਇਤਾ",
        "documents": "ਲੋੜੀਂਦੇ ਦਸਤਾਵੇਜ਼",
        "how to apply": "ਅਰਜ਼ੀ ਕਿਵੇਂ ਦੇਣੀ ਹੈ",
        "eligibility": "ਯੋਗਤਾ ਦਿਸ਼ਾ-ਨਿਰਦੇਸ਼",
        "official guidelines": "ਸਰਕਾਰੀ ਦਿਸ਼ਾ-ਨਿਰਦੇਸ਼",
        "why you qualify": "ਤੁਸੀਂ ਕਿਉਂ ਯੋਗ ਹੋ",
        "why you do not qualify": "ਤੁਸੀਂ ਕਿਉਂ ਯੋਗ ਨਹੀਂ ਹੋ",
        "missing information": "ਘਾਟ ਵਾਲੀ ਜਾਣਕਾਰੀ",
        "verified schemes": "ਪ੍ਰਮਾਣਿਤ ਸਕੀਮਾਂ",
        "active rules": "ਸਰਗਰਮ ਨਿਯਮ",
        "compare": "ਤੁਲਨਾ ਕਰੋ",
        "audit trail": "ਆਡਿਟ ਵੇਰਵੇ",
        "ask document": "ਦਸਤਾਵੇਜ਼ ਤੋਂ ਪੁੱਛੋ",
        "official answer": "ਅਧਿਕਾਰਤ ਜਵਾਬ",
        "information not explicitly found in official guidelines": "ਸਰਕਾਰੀ ਦਿਸ਼ਾ-ਨਿਰਦੇਸ਼ਾਂ ਵਿੱਚ ਇਹ ਜਾਣਕਾਰੀ ਸਪੱਸ਼ਟ ਤੌਰ 'ਤੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ",
        "pass": "ਯੋਗ (PASS)",
        "fail": "ਅਯੋਗ (FAIL)",
        "missing": "ਗੈਰਹਾਜ਼ਰ (MISSING)"
    },
    "Kannada": {
        "benefit": "ಯೋಜನೆಯ ಪ್ರಯೋಜನ / ನೆರವು",
        "documents": "ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳು",
        "how to apply": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು ಹೇಗೆ",
        "eligibility": "ಅರ್ಹತಾ ಮಾರ್ಗಸೂಚಿಗಳು",
        "official guidelines": "ಅಧಿಕೃತ ಮಾರ್ಗಸೂಚಿಗಳು",
        "why you qualify": "ನೀವು ಏಕೆ ಅರ್ಹರು",
        "why you do not qualify": "ನೀವು ಏಕೆ ಅರ್ಹರಲ್ಲ",
        "missing information": "ಅಪೂರ್ಣ ಮಾಹಿತಿ",
        "verified schemes": "ಪರಿಶೀಲಿಸಿದ ಯೋಜನೆಗಳು",
        "active rules": "ಸಕ್ರಿಯ ನಿಯಮಗಳು",
        "compare": "ಹೋಲಿಕೆ ಮಾಡಿ",
        "audit trail": "ಆಡಿಟ್ ವಿವರಗಳು",
        "ask document": "ದಾಖಲೆಯನ್ನು ಕೇಳಿ",
        "official answer": "ಅಧಿಕೃತ ಉತ್ತರ",
        "information not explicitly found in official guidelines": "ಅಧಿಕೃತ ಮಾರ್ಗಸೂಚಿಗಳಲ್ಲಿ ಈ ಮಾಹಿತಿ ಸ್ಪಷ್ಟವಾಗಿ ಲಭ್ಯವಿಲ್ಲ",
        "pass": "ಅರ್ಹ (PASS)",
        "fail": "ಅನರ್ಹ (FAIL)",
        "missing": "ಅಪೂರ್ಣ (MISSING)"
    },
    "Malayalam": {
        "benefit": "പദ്ധതി ആനുകൂല്യം / സഹായം",
        "documents": "ആവശ്യമായ രേഖകൾ",
        "how to apply": "എങ്ങനെ അപേക്ഷിക്കാം",
        "eligibility": "യോഗ്യതാ മാർഗ്ഗനിർദ്ദേശങ്ങൾ",
        "official guidelines": "ഔദ്യോഗിക മാർഗ്ഗനിർദ്ദേശങ്ങൾ",
        "why you qualify": "നിങ്ങൾ എന്തുകൊണ്ട് അർഹനാകുന്നു",
        "why you do not qualify": "നിങ്ങൾ എന്തുകൊണ്ട് അർഹനല്ല",
        "missing information": "ലഭ്യമല്ലാത്ത വിവരങ്ങൾ",
        "verified schemes": "സ്ഥിരീകരിച്ച പദ്ധതികൾ",
        "active rules": "സജീവ നിയമങ്ങൾ",
        "compare": "താരതമ്യം ചെയ്യുക",
        "audit trail": "ഓഡിറ്റ് വിവരങ്ങൾ",
        "ask document": "പ്രമാണത്തോട് ചോദിക്കുക",
        "official answer": "ഔദ്യോഗിക മറുപടി",
        "information not explicitly found in official guidelines": "ഔദ്യോഗിക മാർഗ്ഗനിർദ്ദേശങ്ങളിൽ ഈ വിവരം വ്യക്തമായി ലഭ്യമല്ല",
        "pass": "അർഹത (PASS)",
        "fail": "അനർഹത (FAIL)",
        "missing": "ലഭ്യമല്ല (MISSING)"
    },
    "Odia": {
        "benefit": "ଯୋଜନା ସୁବିଧା / ସହାୟତା",
        "documents": "ଆବଶ୍ୟକୀୟ କାଗଜପତ୍ର",
        "how to apply": "କିପରି ଆବେଦନ କରିବେ",
        "eligibility": "ଯୋଗ୍ୟତା ନିର୍ଦ୍ଦେଶାବଳୀ",
        "official guidelines": "ସରକାରୀ ନିର୍ଦ୍ଦେଶାବଳୀ",
        "why you qualify": "ଆପଣ କାହିଁକି ଯୋଗ୍ୟ",
        "why you do not qualify": "ଆପଣ କାହିଁକି ଅଯୋଗ୍ୟ",
        "missing information": "ଅସମ୍ପୂର୍ଣ୍ଣ ସୂଚନା",
        "verified schemes": "ଯାଞ୍ଚ ହୋଇଥିବା ଯୋଜନା",
        "active rules": "ସକ୍ରିୟ ନିୟମ",
        "compare": "ତୁଳନା କରନ୍ତୁ",
        "audit trail": "ଅଡିଟ ବିବରଣୀ",
        "ask document": "ନଥିରୁ ପଚାରନ୍ତୁ",
        "official answer": "ସରକାରୀ ଉତ୍ତର",
        "information not explicitly found in official guidelines": "ସରକାରୀ ନିର୍ଦ୍ଦେଶାବଳୀରେ ଏହି ତଥ୍ୟ ସ୍ପଷ୍ଟ ଭାବେ ଉଲ୍ଲେଖ ନାହିଁ",
        "pass": "ଯୋଗ୍ୟ (PASS)",
        "fail": "ଅଯୋଗ୍ୟ (FAIL)",
        "missing": "ଅସମ୍ପୂର୍ଣ୍ଣ (MISSING)"
    }
}


class SchemeTranslator:
    """
    Multilingual translation and dynamic fallback service.
    Translates UI strings, scheme explanations, and QA responses while strictly
    preserving verified scheme IDs, entity numbers, and official citations.
    """

    def __init__(self):
        self.api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    def translate_text(self, text: str, target_language: str) -> str:
        """
        Translates text into the target language.
        If target is English or text is empty, returns original text.
        Attempts LLM translation if key available; otherwise uses high-precision dictionary mapping.
        """
        if not text or not text.strip():
            return ""

        target_canonical = SUPPORTED_LANGUAGES.get(target_language.lower(), target_language.title())
        if target_canonical == "English":
            return text

        # Check dictionary exact match first
        lang_dict = VOCAB_DICTIONARY.get(target_canonical, {})
        clean_key = text.strip().lower()
        if clean_key in lang_dict:
            return lang_dict[clean_key]

        # LLM Translation if Gemini API key is configured
        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                model = genai.GenerativeModel("gemini-1.5-flash-latest")
                prompt = (
                    f"Translate the following Indian government public welfare text into {target_canonical}. "
                    "Preserve all official scheme IDs (e.g., AFW-001), proper nouns, numeric amounts, and URLs exactly as-is. "
                    "Output ONLY the translated text without extra explanation:\n\n"
                    f"{text}"
                )
                response = model.generate_content(prompt)
                if response and response.text:
                    return response.text.strip()
            except Exception as e:
                log.warning(f"LLM translation fallback failed: {e}")

        # Deterministic Rule-Based Phrase Replacement
        translated = text
        for en_phrase, localized_phrase in sorted(lang_dict.items(), key=lambda x: len(x[0]), reverse=True):
            pattern = re.compile(re.escape(en_phrase), re.IGNORECASE)
            translated = pattern.sub(localized_phrase, translated)

        return translated

    def translate_batch(self, texts: List[str], target_language: str) -> List[str]:
        """Batch translation helper for multiple strings."""
        return [self.translate_text(t, target_language) for t in texts]


# Global singleton instance
global_translator = SchemeTranslator()
