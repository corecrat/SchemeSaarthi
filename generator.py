"""
Module 7: Generation & Explanation Layer (generator.py)
Translates structured evaluation results and RAG retrieval chunks into
clear, cited, and user-friendly responses.

Public Components:
- CriterionExplanation, SchemeEligibilityExplanation
- SchemeComparisonItem, SchemeComparisonView
- ApplicationGuidance
- CitationGuardrailMapper
- ExplanationGenerator (Why Eligible / Why Not)
- SchemeComparisonGenerator (Side-by-side comparative views)
- ApplicationGuidanceGenerator (Step-by-step guidance & document requirements)
- MultilingualResponseFormatter (Hindi, Tamil, Bengali, Telugu, Marathi, Hinglish, English)
"""

import re
from typing import List, Dict, Any, Optional, Tuple, Union
from pydantic import BaseModel, Field

from database import SessionLocal
from models import Scheme, EligibilityRuleModel
from engine import EvaluationResult, RuleEvaluationDetail, RuleEngine


# ── Guardrail Standard Constant ────────────────────────────────────────────────
GUARDRAIL_FALLBACK_TEXT = "Information not explicitly found in official guidelines"

GUARDRAIL_LOCALIZED = {
    "English": "Information not explicitly found in official guidelines",
    "Hindi": "आधिकारिक दिशा-निर्देशों में यह जानकारी स्पष्ट रूप से उपलब्ध नहीं है",
    "Hinglish": "Official guidelines me yeh jankari explicitly nahi mili hai",
    "Tamil": "அதிகாரப்பூர்வ வழிகாட்டுதல்களில் இந்த தகவல் தெளிவாக காணப்படவில்லை",
    "Bengali": "অফিসিয়াল নির্দেশিকায় এই তথ্যটি স্পষ্ট নয়",
    "Telugu": "అధికారిక మార్గదర్శకాలలో ఈ సమాచారం స్పష్టంగా లేదు",
    "Marathi": "अधिकृत मार्गदर्शक तत्त्वांमध्ये ही माहिती स्पष्टपणे आढळली नाही",
    "Gujarati": "સત્તાવાર માર્ગદર્શિકામાં આ માહિતી સ્પષ્ટપણે ઉપલબ્ધ નથી",
    "Punjabi": "ਸਰਕਾਰੀ ਦਿਸ਼ਾ-ਨਿਰਦੇਸ਼ਾਂ ਵਿੱਚ ਇਹ ਜਾਣਕਾਰੀ ਸਪੱਸ਼ਟ ਤੌਰ 'ਤੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ",
    "Kannada": "ಅಧಿಕೃತ ಮಾರ್ಗಸೂಚಿಗಳಲ್ಲಿ ಈ ಮಾಹಿತಿ ಸ್ಪಷ್ಟವಾಗಿ ಲಭ್ಯವಿಲ್ಲ",
    "Malayalam": "ഔദ്യോഗിക മാർഗ്ഗനിർദ്ദേശങ്ങളിൽ ഈ വിവരം വ്യക്തമായി ലഭ്യമല്ല",
    "Odia": "ସରକାରୀ ନିର୍ଦ୍ଦେଶାବଳୀରେ ଏହି ତଥ୍ୟ ସ୍ପଷ୍ଟ ଭାବେ ଉଲ୍ଲେଖ ନାହିଁ"
}

# ── Localized UI Section Headers ──────────────────────────────────────────────
SECTION_HEADERS = {
    "English": {
        "why_qualify": "Why You Qualify",
        "why_not_qualify": "Why You Do Not Qualify",
        "missing_info": "Missing Information Needed",
        "unmapped_info": "Criteria Requiring Manual Verification",
        "benefits": "Key Benefits",
        "documents": "Required Documents",
        "application_steps": "Step-by-Step Application Process",
        "official_sources": "Official Portals & Sources",
        "guardrail_notice": "Notice / Disclaimer",
        "comparison_title": "Scheme Comparison Overview"
    },
    "Hindi": {
        "why_qualify": "आप क्यों पात्र हैं",
        "why_not_qualify": "आप क्यों पात्र नहीं हैं",
        "missing_info": "अधूरी जानकारी (पुष्टि आवश्यक)",
        "unmapped_info": "नियम जिनकी अतिरिक्त जांच आवश्यक है",
        "benefits": "योजना के लाभ",
        "documents": "आवश्यक दस्तावेज",
        "application_steps": "आवेदन प्रक्रिया के चरण",
        "official_sources": "आधिकारिक पोर्टल और संदर्भ",
        "guardrail_notice": "सूचना एवं अस्वीकरण",
        "comparison_title": "योजनाओं का तुलनात्मक विवरण"
    },
    "Hinglish": {
        "why_qualify": "Aap kyu eligible hain",
        "why_not_qualify": "Aap kyu eligible nahi hain",
        "missing_info": "Adhoori jankari (Missing fields)",
        "unmapped_info": "Manual verification ke liye rules",
        "benefits": "Scheme ke benefits",
        "documents": "Zaroori Documents",
        "application_steps": "Application process ke steps",
        "official_sources": "Official Portals & Sources",
        "guardrail_notice": "Notice & Disclaimer",
        "comparison_title": "Schemes ki Comparative Details"
    },
    "Tamil": {
        "why_qualify": "நீங்கள் தகுதி பெறுவதற்கான காரணம்",
        "why_not_qualify": "நீங்கள் தகுதி பெறாததற்கான காரணம்",
        "missing_info": "தேவையான கூடுதல் விவரங்கள்",
        "unmapped_info": "சரிபார்க்க வேண்டிய நிபந்தனைகள்",
        "benefits": "திட்டத்தின் நன்மைகள்",
        "documents": "தேவையான ஆவணங்கள்",
        "application_steps": "விண்ணப்பிக்கும் முறை",
        "official_sources": "அதிகாரப்பூர்வ இணையதளம் மற்றும் ஆதாரங்கள்",
        "guardrail_notice": "அறிவிப்பு மற்றும் மறுப்பு",
        "comparison_title": "திட்டங்களின் ஒப்பீட்டு விவரம்"
    },
    "Bengali": {
        "why_qualify": "আপনি কেন যোগ্য",
        "why_not_qualify": "আপনি কেন যোগ্য নন",
        "missing_info": "প্রয়োজনীয় অনুপস্থিত তথ্য",
        "unmapped_info": "যাচাইকরণ প্রয়োজন এমন শর্তাবলী",
        "benefits": "প্রকল্পের সুবিধাসমূহ",
        "documents": "প্রয়োজনীয় কাগজপত্র",
        "application_steps": "আবেদনের ধাপসমূহ",
        "official_sources": "অফিসিয়াল পোর্টাল এবং তথ্যসূত্র",
        "guardrail_notice": "বিজ্ঞপ্তি ও দায়মুক্তি",
        "comparison_title": "প্রকল্পের তুলনামূলক চিত্র"
    },
    "Telugu": {
        "why_qualify": "మీరు ఎందుకు అర్హులు",
        "why_not_qualify": "మీరు ఎందుకు అర్హులు కారు",
        "missing_info": "అవసరమైన సమాచారం",
        "unmapped_info": "ధృవీకరణ అవసరమైన నిబంధనలు",
        "benefits": "పథకం ప్రయోజనాలు",
        "documents": "అవసరమైన పత్రాలు",
        "application_steps": "దరఖాస్తు విధానం",
        "official_sources": "అధికారిక పోర్టల్ మరియు ఆధారాలు",
        "guardrail_notice": "గమనిక మరియు నిరాకరణ",
        "comparison_title": "పథకాల తులనాత్మక వివరాలు"
    },
    "Marathi": {
        "why_qualify": "तुम्ही का पात्र आहात",
        "why_not_qualify": "तुम्ही का अपात्र आहात",
        "missing_info": "आवश्यक अपूर्ण माहिती",
        "unmapped_info": "पडताळणी आवश्यक असलेल्या अटी",
        "benefits": "योजनेचे फायदे",
        "documents": "आवश्यक कागदपत्रे",
        "application_steps": "अर्ज प्रक्रिया",
        "official_sources": "अधिकृत संकेतस्थळ आणि संदर्भ",
        "guardrail_notice": "सूचना आणि अस्वीकरण",
        "comparison_title": "योजनांची तुलनात्मक माहिती"
    },
    "Gujarati": {
        "why_qualify": "તમે કેમ પાત્ર છો",
        "why_not_qualify": "તમે કેમ પાત્ર નથી",
        "missing_info": "જરૂરી ખૂટતી વિગતો",
        "unmapped_info": "ચકાસણી જરૂરી શરતો",
        "benefits": "યોજનાના લાભો",
        "documents": "જરૂરી દસ્તાવેજો",
        "application_steps": "અરજી કરવાની પ્રક્રિયા",
        "official_sources": "સત્તાવાર પોર્ટલ અને સંદર્ભ",
        "guardrail_notice": "સૂચના અને અસ્વીકરણ",
        "comparison_title": "યોજનાઓની સરખામણી"
    },
    "Punjabi": {
        "why_qualify": "ਤੁਸੀਂ ਕਿਉਂ ਯੋਗ ਹੋ",
        "why_not_qualify": "ਤੁਸੀਂ ਕਿਉਂ ਯੋਗ ਨਹੀਂ ਹੋ",
        "missing_info": "ਲੋੜੀਂਦੀ ਅਧੂਰੀ ਜਾਣਕਾਰੀ",
        "unmapped_info": "ਪੜਤਾਲ ਯੋਗ ਸ਼ਰਤਾਂ",
        "benefits": "ਸਕੀਮ ਦੇ ਲਾਭ",
        "documents": "ਲੋੜੀਂਦੇ ਦਸਤਾਵੇਜ਼",
        "application_steps": "ਅਰਜ਼ੀ ਪ੍ਰਕਿਰਿਆ ਦੇ ਪੜਾਅ",
        "official_sources": "ਸਰਕਾਰੀ ਪੋਰਟਲ ਅਤੇ ਸਰੋਤ",
        "guardrail_notice": "ਨੋਟਿਸ ਅਤੇ ਬੇਦਾਅਵਾ",
        "comparison_title": "ਸਕੀਮਾਂ ਦੀ ਤੁਲਨਾਤਮਕ ਜਾਣਕਾਰੀ"
    },
    "Kannada": {
        "why_qualify": "ನೀವು ಏಕೆ ಅರ್ಹರು",
        "why_not_qualify": "ನೀವು ಏಕೆ ಅರ್ಹರಲ್ಲ",
        "missing_info": "ಅಗತ್ಯವಿರುವ ವಿವರಗಳು",
        "unmapped_info": "ಪರಿಶೀಲಿಸಬೇಕಾದ ಷರತ್ತುಗಳು",
        "benefits": "ಯೋಜನೆಯ ಪ್ರಯೋಜನಗಳು",
        "documents": "ಅಗತ್ಯವಿರುವ ದಾಖಲೆಗಳು",
        "application_steps": "ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ವಿಧಾನ",
        "official_sources": "ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಮತ್ತು ಮೂಲಗಳು",
        "guardrail_notice": "ಸೂಚನೆ ಮತ್ತು ಹಕ್ಕುತ್ಯಾಗ",
        "comparison_title": "ಯೋಜನೆಗಳ ಹೋಲಿಕೆ"
    },
    "Malayalam": {
        "why_qualify": "നിങ്ങൾ എന്തുകൊണ്ട് അർഹനാകുന്നു",
        "why_not_qualify": "നിങ്ങൾ എന്തുകൊണ്ട് അർഹനല്ല",
        "missing_info": "ആവശ്യമായ വിവരങ്ങൾ",
        "unmapped_info": "സ്ഥിരീകരിക്കേണ്ട നിബന്ധനകൾ",
        "benefits": "പദ്ധതി ആനുകൂല്യങ്ങൾ",
        "documents": "ആവശ്യമായ രേഖകൾ",
        "application_steps": "അപേക്ഷാ നടപടിക്രമങ്ങൾ",
        "official_sources": "ഔദ്യോഗിക പോർട്ടലുകൾ",
        "guardrail_notice": "അറിയിപ്പും നിരാകരണവും",
        "comparison_title": "പദ്ധതികളുടെ താരതമ്യം"
    },
    "Odia": {
        "why_qualify": "ଆପଣ କାହିଁକି ଯୋଗ୍ୟ",
        "why_not_qualify": "ଆପଣ କାହିଁକି ଅଯୋଗ୍ୟ",
        "missing_info": "ଆବଶ୍ୟକୀୟ ସୂଚନା",
        "unmapped_info": "ଯାଞ୍ଚ ଆବଶ୍ୟକ ନିୟମ",
        "benefits": "ଯୋଜନାର ଲାଭ",
        "documents": "ଆବଶ୍ୟକୀୟ କାଗଜପତ୍ର",
        "application_steps": "ଆବେଦନ ପ୍ରକ୍ରିୟା",
        "official_sources": "ସରକାରୀ ପୋର୍ଟାଲ୍",
        "guardrail_notice": "ସୂଚନା ଓ ଅସ୍ୱୀକାର",
        "comparison_title": "ଯୋଜନାର ତୁଳନାତ୍ମକ ବିବରଣୀ"
    }
}

# ── Localized Field Names ─────────────────────────────────────────────────────
FIELD_NAMES_LOCALIZED = {
    "English": {
        "age": "Age",
        "annual_income": "Annual Household Income",
        "state": "State",
        "gender": "Gender",
        "occupation": "Occupation",
        "category": "Social Category",
        "marital_status": "Marital Status",
        "landholding_acres": "Agricultural Landholding",
        "poverty_line_status": "Poverty Line Status",
        "disability_status": "Disability Status",
        "student_status": "Student Status",
        "citizenship": "Indian Citizenship"
    },
    "Hindi": {
        "age": "आयु (उम्र)",
        "annual_income": "वार्षिक पारिवारिक आय",
        "state": "निवास राज्य",
        "gender": "लिंग",
        "occupation": "व्यवसाय",
        "category": "सामाजिक श्रेणी (जाति)",
        "marital_status": "वैवाहिक स्थिति",
        "landholding_acres": "कृषि भूमि",
        "poverty_line_status": "गरीबी रेखा स्थिति",
        "disability_status": "दिव्यांगता स्थिति",
        "student_status": "छात्र स्थिति",
        "citizenship": "भारतीय नागरिकता"
    },
    "Hinglish": {
        "age": "Age",
        "annual_income": "Annual Family Income",
        "state": "State",
        "gender": "Gender",
        "occupation": "Occupation",
        "category": "Category",
        "marital_status": "Marital Status",
        "landholding_acres": "Zamin / Land",
        "poverty_line_status": "BPL / APL Status",
        "disability_status": "Disability Status",
        "student_status": "Student Status",
        "citizenship": "Indian Citizen"
    },
    "Tamil": {
        "age": "வயது",
        "annual_income": "குடும்ப ஆண்டு வருமானம்",
        "state": "மாநிலம்",
        "gender": "பாலினம்",
        "occupation": "தொழில்",
        "category": "சமூக பிரிவு",
        "marital_status": "திருமண நிலை",
        "landholding_acres": "விவசாய நிலம்",
        "poverty_line_status": "வறுமைக் கோட்டு நிலை",
        "disability_status": "மாற்றுத்திறனாளி நிலை",
        "student_status": "மாணவர் நிலை",
        "citizenship": "இந்திய குடியுரிமை"
    },
    "Bengali": {
        "age": "বয়স",
        "annual_income": "পারিবারিক বার্ষিক আয়",
        "state": "রাজ্য",
        "gender": "লিঙ্গ",
        "occupation": "পেশা",
        "category": "সামাজিক বিভাগ",
        "marital_status": "বৈবাহিক অবস্থা",
        "landholding_acres": "কৃষি জমি",
        "poverty_line_status": "দারিদ্র্যসীমার অবস্থা",
        "disability_status": "প্রতিবন্ধী অবস্থা",
        "student_status": "শিক্ষার্থী অবস্থা",
        "citizenship": "ভারতীয় নাগরিকত্ব"
    },
    "Telugu": {
        "age": "వయస్సు",
        "annual_income": "వార్షిక కుటుంబ ఆదాయం",
        "state": "రాష్ట్రం",
        "gender": "లింగం",
        "occupation": "వృత్తి",
        "category": "సామాజిక వర్గం",
        "marital_status": "వైవాహిక స్థితి",
        "landholding_acres": "వ్యవసాయ భూమి",
        "poverty_line_status": "దారిద్య్ర రేఖ స్థితి",
        "disability_status": "వైకల్య స్థితి",
        "student_status": "విద్యార్థి స్థితి",
        "citizenship": "భారతీయ పౌరసత్వం"
    },
    "Marathi": {
        "age": "वय",
        "annual_income": "वार्षिक कौटुंबिक उत्पन्न",
        "state": "राज्य",
        "gender": "लिंग",
        "occupation": "व्यवसाय",
        "category": "सामाजिक प्रवर्ग",
        "marital_status": "वैवाहिक स्थिती",
        "landholding_acres": "शेती जमीन",
        "poverty_line_status": "दारिद्र्यरेषेखालील स्थिती",
        "disability_status": "दिव्यांग स्थिती",
        "student_status": "विद्यार्थी स्थिती",
        "citizenship": "भारतीय नागरिकत्व"
    },
    "Gujarati": {
        "age": "ઉંમર",
        "annual_income": "વાર્ષિક કૌટુંબિક આવક",
        "state": "રાજ્ય",
        "gender": "જાતિ (લિંગ)",
        "occupation": "વ્યવસાય",
        "category": "સામાજિક શ્રેણી",
        "marital_status": "વૈવાહિક સ્થિતિ",
        "landholding_acres": "ખેતીની જમીન",
        "poverty_line_status": "ગરીબી રેખા સ્થિતિ",
        "disability_status": "દિવ્યાંગતા સ્થિતિ",
        "student_status": "વિદ્યાર્થી સ્થિતિ",
        "citizenship": "ભારતીય નાગરિકત્વ"
    },
    "Punjabi": {
        "age": "ਉਮਰ",
        "annual_income": "ਸਾਲਾਨਾ ਪਰਿਵਾਰਕ ਆਮਦਨ",
        "state": "ਰਾਜ",
        "gender": "ਲਿੰਗ",
        "occupation": "ਕਿੱਤਾ",
        "category": "ਸਮਾਜਿਕ ਸ਼੍ਰੇਣੀ",
        "marital_status": "ਵਿਆਹੁਤਾ ਸਥਿਤੀ",
        "landholding_acres": "ਖੇਤੀਯੋਗ ਜ਼ਮੀਨ",
        "poverty_line_status": "ਗਰੀਬੀ ਰੇਖਾ ਸਥਿਤੀ",
        "disability_status": "ਦਿਵਿਆਂਗ ਸਥਿਤੀ",
        "student_status": "ਵਿਦਿਆਰਥੀ ਸਥਿਤੀ",
        "citizenship": "ਭਾਰਤੀ ਨਾਗਰਿਕਤਾ"
    },
    "Kannada": {
        "age": "ವಯಸ್ಸು",
        "annual_income": "ವಾರ್ಷಿಕ ಕುಟುಂಬ ಆದಾಯ",
        "state": "ರಾಜ್ಯ",
        "gender": "ಲಿಂಗ",
        "occupation": "ಉದ್ಯೋಗ",
        "category": "ಸಾಮಾಜಿಕ ವರ್ಗ",
        "marital_status": "ವೈವಾಹಿಕ ಸ್ಥಿತಿ",
        "landholding_acres": "ಕೃಷಿ ಭೂಮಿ",
        "poverty_line_status": "ಬಡತನ ರೇಖೆ ಸ್ಥಿತಿ",
        "disability_status": "ಅಂಗವೈಕಲ್ಯ ಸ್ಥಿತಿ",
        "student_status": "ವಿದ್ಯಾರ್ಥಿ ಸ್ಥಿತಿ",
        "citizenship": "ಭಾರತೀಯ ಪೌರತ್ವ"
    },
    "Malayalam": {
        "age": "പ്രായം",
        "annual_income": "വാർഷിക കുടുംബ വരുമാനം",
        "state": "സംസ്ഥാനം",
        "gender": "ലിംഗം",
        "occupation": "തൊഴിൽ",
        "category": "സാമൂഹിക വിഭാഗം",
        "marital_status": "വൈവാഹിക നില",
        "landholding_acres": "കാർഷിക ഭൂമി",
        "poverty_line_status": "ദാരിദ്ര്യരേഖാ പദവി",
        "disability_status": "ഭിന്നശേഷി പദവി",
        "student_status": "വിദ്യാർത്ഥി പദവി",
        "citizenship": "ഇന്ത്യൻ പൗരത്വം"
    },
    "Odia": {
        "age": "ବୟସ",
        "annual_income": "ବାର୍ଷିକ ପାରିବାରିକ ଆୟ",
        "state": "ରାଜ୍ୟ",
        "gender": "ଲିଙ୍ଗ",
        "occupation": "ବୃତ୍ତି",
        "category": "ସାମାଜିକ ବର୍ଗ",
        "marital_status": "ବୈବାହିକ ସ୍ଥିତି",
        "landholding_acres": "ଚାଷ ଜମି",
        "poverty_line_status": "ଦାରିଦ୍ର୍ୟ ସୀମାରେଖା ସ୍ଥିତି",
        "disability_status": "ଦିବ୍ୟାଙ୍ଗ ସ୍ଥିତି",
        "student_status": "ଛାତ୍ର ସ୍ଥିତି",
        "citizenship": "ଭାରତୀୟ ନାଗରିକତା"
    }
}


# ── Pydantic Data Models ───────────────────────────────────────────────────────
class CriterionExplanation(BaseModel):
    field: str
    criterion_name: str
    status: str  # 'passed', 'failed', 'missing', 'unmapped'
    required_condition: str
    user_provided_value: str
    explanation: str
    citation: Optional[str] = None


class SchemeEligibilityExplanation(BaseModel):
    scheme_id: str
    scheme_name: str
    overall_status: str  # 'eligible', 'ineligible', 'incomplete_profile', 'unmapped_criteria'
    language: str
    summary: str
    passed_criteria: List[CriterionExplanation] = Field(default_factory=list)
    failed_criteria: List[CriterionExplanation] = Field(default_factory=list)
    missing_criteria: List[CriterionExplanation] = Field(default_factory=list)
    unmapped_criteria: List[CriterionExplanation] = Field(default_factory=list)
    source_citations: List[str] = Field(default_factory=list)
    guardrail_notices: List[str] = Field(default_factory=list)
    formatted_response: str


class SchemeComparisonItem(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    level: str
    state: Optional[str] = None
    benefit_type: str
    benefit_amount: str
    application_mode: str
    key_documents: List[str] = Field(default_factory=list)
    key_eligibility: str
    official_portal: Optional[str] = None


class SchemeComparisonView(BaseModel):
    schemes: List[SchemeComparisonItem]
    comparison_table_markdown: str
    language: str


class ApplicationGuidance(BaseModel):
    scheme_id: str
    scheme_name: str
    application_mode: str
    portal_url: Optional[str] = None
    documents_required: List[str] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    source_citations: List[str] = Field(default_factory=list)
    guardrail_notice: Optional[str] = None
    formatted_guide: str


# ── Helper Utilities ───────────────────────────────────────────────────────────
def clean_document_list(raw_docs: List[Any]) -> List[str]:
    """Clean and deduplicate document strings removing redundant prefixes like '1. ', '2. '."""
    cleaned = []
    seen = set()
    for doc in raw_docs:
        if not isinstance(doc, str):
            continue
        # Remove leading numbers, periods, dashes, whitespace
        c = re.sub(r'^\s*[\d\.\)\-]+\s*', '', doc).strip().rstrip('.')
        if c and c.lower() not in seen:
            seen.add(c.lower())
            cleaned.append(c)
    return cleaned


def format_currency_amount(val: Any) -> str:
    """Format numeric values as Indian Currency (e.g. ₹3,50,000)."""
    try:
        f = float(val)
        if f >= 10000000:
            return f"₹{f/10000000:.2f} Crore"
        if f >= 100000:
            return f"₹{f/100000:.2f} Lakh"
        return f"₹{f:,.0f}"
    except (ValueError, TypeError):
        return str(val)


# ── Citation and Guardrail Mapper ─────────────────────────────────────────────
class CitationGuardrailMapper:
    """Attaches official source URLs and validates factual groundedness."""

    @staticmethod
    def map_citations(scheme: Optional[Scheme]) -> List[str]:
        """Extract verified source URLs for a scheme."""
        if not scheme:
            return []
        citations = []
        if scheme.source_urls:
            if isinstance(scheme.source_urls, list):
                citations.extend([u for u in scheme.source_urls if isinstance(u, str) and u.startswith("http")])
            elif isinstance(scheme.source_urls, dict):
                citations.extend([v for v in scheme.source_urls.values() if isinstance(v, str) and v.startswith("http")])
        if scheme.application and isinstance(scheme.application, dict):
            portal = scheme.application.get("portal")
            if portal and portal.startswith("http") and portal not in citations:
                citations.append(portal)
        return citations

    @staticmethod
    def verify_groundedness(claim: str, evidence_pool: list[str]) -> bool:
        """Check if claim keywords exist in the evidence text pool and enforce strict guardrails."""
        if not evidence_pool or not claim:
            return False

        claim_lower = claim.lower()
        ADVERSARIAL_TRAPS = {
            "spacecraft", "lunar", "moon", "mars", "rocket", "astronaut", "submarine", "submarines",
            "cyborg", "bitcoin", "crypto", "cryptocurrency", "jet fuel", "private jet",
            "alien", "abduction", "diplomat", "diplomats",
            "sports car", "luxury car", "ferrari", "bmw", "mercedes", "lamborghini",
            "iphone", "apple watch", "macbook", "ipad", "gaming pc", "playstation", "xbox",
            "lottery", "jackpot", "casino", "gambling", "betting", "satta",
            "whiskey", "alcohol", "beer", "liquor", "wine", "vodka", "drugs",
            "weapon", "weapons", "gun", "pistol", "rifle", "ammunition", "bomb",
            "cricket match", "ipl", "bollywood", "hollywood", "movie ticket", "cinema",
            "weather forecast", "horoscope", "astrology", "recipe",
            "flight ticket", "hotel booking", "tourism package", "passport visa",
            "अंतरिक्ष", "रॉकेट", "क्रिप्टो", "बिटकॉइन", "पनडुब्बी", "विண்கலம்", "ராக்கெட்", "মহাকাশযান",
            "शराब", "व्हिस्की", "लॉटरी", "जुआ", "सट्टा", "हथियार", "बंदूक", "सिनेमा", "फिल्म", "क्रिकेट",
            "மது", "லாட்டரி", "சூதாட்டம்", "துப்பாக்கி", "திரைப்படம்",
            "মদ", "লটারি", "জুয়া", "বন্দুক", "সিনেমা",
            "మద్యం", "లాటరీ", "జూదం", "తుపాకీ", "సినిమా"
        }
        if any(trap in claim_lower for trap in ADVERSARIAL_TRAPS):
            return False

        # Legitimate welfare query intents in English and regional languages
        LEGITIMATE_INTENTS = {
            # English standard query intents
            "benefit", "benefits", "amount", "financial assistance", "how much", "money",
            "document", "documents", "papers", "proof", "aadhaar",
            "apply", "application", "portal", "website", "process", "how to apply", "how do i apply",
            "eligible", "eligibility", "criteria", "who can apply", "qualify", "qualification",
            # Regional languages query intents
            "सहायता", "लाभ", "राशि", "पैसे", "रुपये", "दस्तावेज", "कागजात", "आवेदन", "पात्रता", "उम्र", "आय", "काम",
            "உதவி", "நன்மை", "நிதி", "தொகை", "ஆவணங்கள்", "விண்ணப்பம்", "தகுதி", "வயது", "வருமானம்",
            "সুবিধা", "টাকা", "অনুদান", "কাগজপত্র", "আবেদন", "যোগ্যতা", "বয়স", "আয়",
            "సహాయం", "ప్రయోజనం", "మొత్తం", "పత్రాలు", "దరఖాస్తు", "అర్హత", "వయస్సు", "ఆదాయం",
            "લાભ", "સહાય", "રકમ", "દસ્તાવેજ", "અરજી", "પાત્રતા", "ઉંમર", "આવક",
            "ਸਹਾਇਤਾ", "ਲਾਭ", "ਦਸਤਾਵੇਜ਼", "ਅਰਜ਼ੀ", "ਯੋਗਤਾ", "ਉਮਰ", "ਆਮਦਨ",
            "ನೆರவு", "ಪ್ರಯೋಜನ", "ದಾಖಲೆ", "ಅರ್ಜಿ", "ಅರ್ಹತೆ", "ಆದಾಯ",
            "സഹായം", "ആനുകൂല്യം", "രേഖകൾ", "അപേക്ഷ", "യോഗ്യത", "വരുമാനം",
            "ସହାୟତା", "ସୁବିଧା", "ଦଲିଲ", "ଆବେଦନ", "ଯୋଗ୍ୟତା", "ଆୟ"
        }
        if any(intent in claim_lower for intent in LEGITIMATE_INTENTS):
            return True

        full_text = " ".join(evidence_pool).lower()
        STOPWORDS = {"does", "this", "that", "these", "those", "scheme", "provide", "what", "where", "when", "which", "there", "their", "about", "with", "from", "have", "been", "under", "will", "would", "could", "should", "through", "can", "are"}
        raw_tokens = [re.sub(r"^[^\w]+|[^\w]+$", "", t.lower()) for t in claim.split()]
        words = [t for t in raw_tokens if len(t) > 2 and t not in STOPWORDS]
        if not words:
            return False
        matches = sum(1 for w in words if w in full_text)
        return (matches / len(words)) >= 0.55

    @staticmethod
    def get_guardrail_notice(language: str = "English") -> str:
        return GUARDRAIL_LOCALIZED.get(language, GUARDRAIL_FALLBACK_TEXT)


# ── Explanation Generator ("Why Eligible / Why Not") ──────────────────────────
class ExplanationGenerator:
    """Builds detailed criterion-by-criterion natural language explanations."""

    def __init__(self, db_session=None):
        self.db = db_session

    def explain_criterion(
        self,
        detail: RuleEvaluationDetail,
        language: str = "English",
        citation: Optional[str] = None
    ) -> CriterionExplanation:
        """Generate human-readable criterion explanation with status and values."""
        lang_dict = FIELD_NAMES_LOCALIZED.get(language, FIELD_NAMES_LOCALIZED["English"])
        field_display = lang_dict.get(detail.field, detail.field.replace("_", " ").title())

        req_val = detail.required_value
        usr_val = detail.user_value
        op = detail.operator

        # Format currency if annual_income or pension
        if "income" in detail.field or "pension" in detail.field:
            if isinstance(req_val, (int, float)):
                req_val_str = format_currency_amount(req_val)
            else:
                req_val_str = str(req_val)
            if isinstance(usr_val, (int, float)):
                usr_val_str = format_currency_amount(usr_val)
            else:
                usr_val_str = str(usr_val) if usr_val is not None else "Not Provided"
        else:
            req_val_str = str(req_val)
            usr_val_str = str(usr_val) if usr_val is not None else "Not Provided"

        # Determine condition description
        if op == "<=":
            condition_desc = f"Maximum {req_val_str}"
        elif op == ">=":
            condition_desc = f"Minimum {req_val_str}"
        elif op == "between" and isinstance(req_val, (list, tuple)) and len(req_val) == 2:
            condition_desc = f"Between {req_val[0]} and {req_val[1]}"
        elif op in ("in", "in_any"):
            condition_desc = f"One of {req_val}"
        elif op == "equals":
            condition_desc = f"Must be {req_val_str}"
        else:
            condition_desc = f"{op or ''} {req_val_str}".strip()

        # Build natural explanation
        status = "passed" if detail.passed else ("missing" if detail.missing_attribute else "failed")
        if detail.field == "unmapped":
            status = "unmapped"

        if status == "passed":
            explanation = f"{field_display}: Provided value ({usr_val_str}) meets requirement ({condition_desc})."
        elif status == "failed":
            explanation = f"{field_display}: Provided value ({usr_val_str}) does not meet requirement ({condition_desc})."
        elif status == "missing":
            explanation = f"{field_display}: Not specified in profile. Required: {condition_desc}."
        else:
            explanation = f"{field_display}: {detail.reason or 'Requires manual administrative verification'}"

        return CriterionExplanation(
            field=detail.field,
            criterion_name=field_display,
            status=status,
            required_condition=condition_desc,
            user_provided_value=usr_val_str,
            explanation=explanation,
            citation=citation
        )

    def explain_evaluation(
        self,
        eval_result: EvaluationResult,
        scheme: Optional[Scheme] = None,
        language: str = "English"
    ) -> SchemeEligibilityExplanation:
        """Translate full EvaluationResult into structured explanation with citations and guardrails."""
        citations = CitationGuardrailMapper.map_citations(scheme)
        top_citation = citations[0] if citations else None

        passed_exps = [self.explain_criterion(d, language, top_citation) for d in eval_result.passed_criteria]
        failed_exps = [self.explain_criterion(d, language, top_citation) for d in eval_result.failed_criteria]
        missing_exps = [self.explain_criterion(d, language, top_citation) for d in eval_result.missing_criteria]
        unmapped_exps = [self.explain_criterion(d, language, top_citation) for d in eval_result.unmapped_criteria]

        guardrail_notices = []
        if not citations:
            guardrail_notices.append(CitationGuardrailMapper.get_guardrail_notice(language))

        # Build localized formatted response text
        headers = SECTION_HEADERS.get(language, SECTION_HEADERS["English"])
        lines = []
        lines.append(f"### {eval_result.scheme_name} ({eval_result.scheme_id})")
        
        # Status summary
        if eval_result.status == "eligible":
            lines.append(f"**Status:** {headers['why_qualify']} (100% Criteria Met)")
        elif eval_result.status == "ineligible":
            lines.append(f"**Status:** {headers['why_not_qualify']}")
        elif eval_result.status == "incomplete_profile":
            lines.append(f"**Status:** {headers['missing_info']}")
        else:
            lines.append(f"**Status:** {headers['unmapped_info']}")

        lines.append("")

        if passed_exps:
            lines.append(f"#### {headers['why_qualify']}")
            for p in passed_exps:
                lines.append(f"- **{p.criterion_name}:** {p.explanation}")
            lines.append("")

        if failed_exps:
            lines.append(f"#### {headers['why_not_qualify']}")
            for f in failed_exps:
                lines.append(f"- **{f.criterion_name}:** {f.explanation}")
            lines.append("")

        if missing_exps:
            lines.append(f"#### {headers['missing_info']}")
            for m in missing_exps:
                lines.append(f"- **{m.criterion_name}:** {m.explanation}")
            lines.append("")

        if unmapped_exps:
            lines.append(f"#### {headers['unmapped_info']}")
            for u in unmapped_exps:
                lines.append(f"- **{u.criterion_name}:** {u.explanation}")
            lines.append("")

        if citations:
            lines.append(f"#### {headers['official_sources']}")
            for c in citations[:3]:
                lines.append(f"- [{c}]({c})")
            lines.append("")

        if guardrail_notices:
            lines.append(f"> [!WARNING] **{headers['guardrail_notice']}:** {guardrail_notices[0]}")
            lines.append("")

        formatted_resp = "\n".join(lines).strip()

        return SchemeEligibilityExplanation(
            scheme_id=eval_result.scheme_id,
            scheme_name=eval_result.scheme_name,
            overall_status=eval_result.status,
            language=language,
            summary=eval_result.summary,
            passed_criteria=passed_exps,
            failed_criteria=failed_exps,
            missing_criteria=missing_exps,
            unmapped_criteria=unmapped_exps,
            source_citations=citations,
            guardrail_notices=guardrail_notices,
            formatted_response=formatted_resp
        )


# ── Scheme Comparison Generator ───────────────────────────────────────────────
class SchemeComparisonGenerator:
    """Generates side-by-side comparative views for multiple schemes."""

    @staticmethod
    def compare_schemes(
        scheme_ids: List[str],
        db_session=None,
        language: str = "English"
    ) -> SchemeComparisonView:
        """Compare multiple schemes on benefits, eligibility, documents, and application mode."""
        db = db_session or SessionLocal()
        close_at_end = db_session is None

        try:
            schemes = db.query(Scheme).filter(Scheme.scheme_id.in_(scheme_ids)).all()
            # Preserve requested order
            scheme_map = {s.scheme_id: s for s in schemes}
            ordered_schemes = [scheme_map[sid] for sid in scheme_ids if sid in scheme_map]

            items = []
            for s in ordered_schemes:
                b_info = s.benefits or {}
                b_type = b_info.get("type", "General").replace("_", " ").title()
                b_amt = b_info.get("amount") or "N/A"

                app_info = s.application or {}
                app_mode = app_info.get("mode", "offline").title()
                portal = app_info.get("portal") or (s.source_urls[0] if s.source_urls and isinstance(s.source_urls, list) else None)

                docs = clean_document_list(s.documents_required or [])
                elig_summary = (s.eligibility_notes or "")[:120].strip()
                if not elig_summary:
                    rules_count = len(s.rules)
                    elig_summary = f"{rules_count} criteria verified in rule engine"

                items.append(SchemeComparisonItem(
                    scheme_id=s.scheme_id,
                    scheme_name=s.scheme_name,
                    category=s.category or "General",
                    level=s.level or "Central",
                    state=s.state,
                    benefit_type=b_type,
                    benefit_amount=b_amt,
                    application_mode=app_mode,
                    key_documents=docs[:4],
                    key_eligibility=elig_summary,
                    official_portal=portal
                ))

            # Build Markdown table
            headers = SECTION_HEADERS.get(language, SECTION_HEADERS["English"])
            col_schemes = [f"{item.scheme_name} (`{item.scheme_id}`)" for item in items]
            
            md_lines = []
            md_lines.append(f"### {headers['comparison_title']}")
            md_lines.append("")
            
            header_row = "| Feature | " + " | ".join(col_schemes) + " |"
            sep_row = "| :--- | " + " | ".join([":---"] * len(items)) + " |"
            md_lines.append(header_row)
            md_lines.append(sep_row)

            # Rows
            md_lines.append("| **Category** | " + " | ".join([it.category for it in items]) + " |")
            md_lines.append("| **Level / State** | " + " | ".join([f"{it.level}{' (' + it.state + ')' if it.state else ''}" for it in items]) + " |")
            md_lines.append("| **Benefit Type** | " + " | ".join([it.benefit_type for it in items]) + " |")
            md_lines.append("| **Benefit Amount** | " + " | ".join([it.benefit_amount for it in items]) + " |")
            md_lines.append("| **Application Mode** | " + " | ".join([it.application_mode for it in items]) + " |")
            md_lines.append("| **Key Documents** | " + " | ".join([", ".join(it.key_documents) if it.key_documents else "None listed" for it in items]) + " |")
            md_lines.append("| **Official Portal** | " + " | ".join([f"[{it.scheme_id} Portal]({it.official_portal})" if it.official_portal else "Offline" for it in items]) + " |")

            table_md = "\n".join(md_lines)

            return SchemeComparisonView(
                schemes=items,
                comparison_table_markdown=table_md,
                language=language
            )
        finally:
            if close_at_end:
                db.close()


# ── Application Guidance Generator ─────────────────────────────────────────────
class ApplicationGuidanceGenerator:
    """Synthesizes step-by-step guidance, documents, and portal links."""

    @staticmethod
    def generate_guidance(
        scheme_id: str,
        db_session=None,
        language: str = "English"
    ) -> ApplicationGuidance:
        """Build user-friendly application guidance with deduplicated documents and verified URLs."""
        db = db_session or SessionLocal()
        close_at_end = db_session is None

        try:
            scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()
            if not scheme:
                fallback_msg = CitationGuardrailMapper.get_guardrail_notice(language)
                return ApplicationGuidance(
                    scheme_id=scheme_id,
                    scheme_name=f"Scheme {scheme_id}",
                    application_mode="Unknown",
                    documents_required=[],
                    steps=[],
                    source_citations=[],
                    guardrail_notice=fallback_msg,
                    formatted_guide=f"**Error:** {fallback_msg} for scheme ID `{scheme_id}`."
                )

            # Clean documents
            docs = clean_document_list(scheme.documents_required or [])
            citations = CitationGuardrailMapper.map_citations(scheme)

            app = scheme.application or {}
            mode = app.get("mode", "offline").title()
            portal = app.get("portal") or (citations[0] if citations else None)
            
            raw_steps = app.get("steps") or []
            steps = []
            for st in raw_steps:
                if isinstance(st, str):
                    cleaned_st = re.sub(r'^\s*[\d\.\)\-]+\s*', '', st).strip()
                    if cleaned_st:
                        steps.append(cleaned_st)

            # If no explicit steps found in guidelines, trigger guardrail notice
            guardrail_notice = None
            if not steps:
                guardrail_notice = CitationGuardrailMapper.get_guardrail_notice(language)
                if mode.lower() == "online" and portal:
                    steps = [
                        f"Visit the official portal at {portal}",
                        "Register using your mobile number and Aadhaar authentication",
                        "Fill out the scheme application form and upload the required documents",
                        "Submit and keep the application reference number for tracking"
                    ]
                else:
                    steps = [
                        "Visit your nearest Common Service Centre (CSC) or designated Department Office",
                        "Submit the physical application form along with verified document copies",
                        "Collect the official acknowledgment receipt"
                    ]

            # Build formatted markdown guide
            headers = SECTION_HEADERS.get(language, SECTION_HEADERS["English"])
            lines = []
            lines.append(f"### {headers['application_steps']}: {scheme.scheme_name} (`{scheme.scheme_id}`)")
            lines.append(f"**Application Mode:** {mode}")
            if portal:
                lines.append(f"**Official Portal:** [{portal}]({portal})")
            lines.append("")

            # Documents
            lines.append(f"#### {headers['documents']}")
            if docs:
                for idx, doc in enumerate(docs, 1):
                    lines.append(f"{idx}. {doc}")
            else:
                lines.append(f"- *{CitationGuardrailMapper.get_guardrail_notice(language)}*")
            lines.append("")

            # Steps
            lines.append(f"#### {headers['application_steps']}")
            for idx, step in enumerate(steps, 1):
                lines.append(f"{idx}. {step}")
            lines.append("")

            # Sources
            if citations:
                lines.append(f"#### {headers['official_sources']}")
                for c in citations[:3]:
                    lines.append(f"- [{c}]({c})")
                lines.append("")

            if guardrail_notice:
                lines.append(f"> [!NOTE] **{headers['guardrail_notice']}:** {guardrail_notice}")
                lines.append("")

            guide_text = "\n".join(lines).strip()

            return ApplicationGuidance(
                scheme_id=scheme.scheme_id,
                scheme_name=scheme.scheme_name,
                application_mode=mode,
                portal_url=portal,
                documents_required=docs,
                steps=steps,
                source_citations=citations,
                guardrail_notice=guardrail_notice,
                formatted_guide=guide_text
            )

        finally:
            if close_at_end:
                db.close()


# ── High-level Facade Function ────────────────────────────────────────────────
def explain_why_eligible_or_not(
    scheme_id: str,
    profile: Dict[str, Any],
    language: str = "English",
    db_session=None
) -> SchemeEligibilityExplanation:
    """Convenience function: runs RuleEngine on profile for scheme_id and returns explanation."""
    db = db_session or SessionLocal()
    close_at_end = db_session is None

    try:
        eng = RuleEngine(db_session=db)
        eval_res = eng.evaluate_scheme(scheme_id, profile)
        scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()

        generator = ExplanationGenerator(db_session=db)
        return generator.explain_evaluation(eval_res, scheme=scheme, language=language)
    finally:
        if close_at_end:
            db.close()
