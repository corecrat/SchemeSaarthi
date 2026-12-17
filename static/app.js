/**
 * SchemeSaarthi AI — Client-Side Application Logic (app.js)
 * Features:
 * - 1. Browser Language Auto-Detection (navigator.language -> 12 Indian regional languages)
 * - 2. Conversational Language Mirroring (Profile Extractor & Document Q&A auto-adapts UI & outputs)
 * - 3. Dynamic Fallback & Translation Layer (/translate endpoint integration)
 * - Interacts with FastAPI backend endpoints:
 *   - GET /health
 *   - GET /schemes
 *   - POST /profile/extract
 *   - POST /recommend
 *   - POST /eligibility/check
 *   - POST /compare
 *   - POST /scheme/{id}/qa
 *   - POST /translate
 */

// ── Application State ─────────────────────────────────────────────────────────
const state = {
  currentLanguage: 'English',
  languageCode: 'en',
  schemesCatalog: [],
  extractedProfile: null,
  rawProfileExtraction: null,
  recommendations: [],
  selectedCategory: 'all',
  sortOrder: 'score-desc',
  selectedForCompare: new Set(),
  comparisonData: null,
  recognition: null,
  isRecording: false
};

const LANG_MAP = {
  en: 'English',
  hi: 'Hindi',
  hinglish: 'Hinglish',
  ta: 'Tamil',
  bn: 'Bengali',
  te: 'Telugu',
  mr: 'Marathi',
  gu: 'Gujarati',
  pa: 'Punjabi',
  kn: 'Kannada',
  ml: 'Malayalam',
  or: 'Odia'
};

const LANG_CODE_REVERSE = {
  'english': 'en',
  'hindi': 'hi',
  'hinglish': 'hinglish',
  'tamil': 'ta',
  'bengali': 'bn',
  'telugu': 'te',
  'marathi': 'mr',
  'gujarati': 'gu',
  'punjabi': 'pa',
  'kannada': 'kn',
  'malayalam': 'ml',
  'odia': 'or'
};

const SPEECH_LOCALE_MAP = {
  en: 'en-IN',
  hi: 'hi-IN',
  hinglish: 'en-IN',
  ta: 'ta-IN',
  bn: 'bn-IN',
  te: 'te-IN',
  mr: 'mr-IN',
  gu: 'gu-IN',
  pa: 'pa-IN',
  kn: 'kn-IN',
  ml: 'ml-IN',
  or: 'or-IN'
};

// ── Persona Stories Localized ────────────────────────────────────────────────
const PERSONA_STORIES = {
  en: {
    farmer: 'I am a 35-year-old farmer from Uttar Pradesh with 2 acres of cultivable land and an annual income of 90,000 rupees.',
    student: 'I am a 20-year-old female college student from Tamil Nadu pursuing higher education with an annual household income of 80,000 rupees.',
    artisan: 'I am a 42-year-old handicraft artisan from West Bengal earning 60,000 rupees annually.',
    rural_woman: 'I am a 28-year-old rural woman from Maharashtra with a family annual income of 45,000 rupees seeking self-help livelihood schemes.'
  },
  hi: {
    farmer: 'मैं उत्तर प्रदेश का 35 वर्षीय किसान हूँ, मेरे पास 2 एकड़ कृषि भूमि है और वार्षिक आय 90000 रुपये है।',
    student: 'मैं तमिलनाडु की 20 वर्षीय कॉलेज छात्रा हूँ, उच्च शिक्षा के लिए छात्रवृत्ति ढूंढ रही हूँ। पारिवारिक वार्षिक आय 80000 रुपये है।',
    artisan: 'मैं पश्चिम बंगाल की 42 वर्षीय हस्तशिल्प कारीगर हूँ, वार्षिक आय 60000 रुपये है।',
    rural_woman: 'मैं महाराष्ट्र के ग्रामीण क्षेत्र की 28 वर्षीय महिला हूँ, परिवार की वार्षिक आय 45000 रुपये है और आजीविका योजना की तलाश है।'
  },
  hinglish: {
    farmer: 'Main UP ka 35 saal ka farmer hu, mere paas 2 acre cultivable zamin hai aur saalana kamai 90,000 rupaye hai.',
    student: 'Main Tamil Nadu se 20 saal ki female college student hu aur higher education ke liye scholarship dhoondh rahi hu. Annual income 80,000 hai.',
    artisan: 'Main West Bengal ki 42 saal ki handicraft artisan hu, annual income 60,000 rupaye hai.',
    rural_woman: 'Main Maharashtra ke gaon ki 28 saal ki mahila hu, family annual income 45,000 rupaye hai aur livelihood scheme chahiye.'
  },
  ta: {
    farmer: 'நான் உத்தரபிரதேசத்தைச் சேர்ந்த 35 வயது விவசாயி, 2 ஏக்கர் சாகுபடி நிலம் மற்றும் ஆண்டு வருமானம் 90,000 ரூபாய்.',
    student: 'நான் தமிழ்நாட்டைச் சேர்ந்த 20 வயது கல்லூரி மாணவி, உயர் கல்விக்கான உதவித்தொகை தேடுகிறேன். குடும்ப ஆண்டு வருமானம் 80,000 ரூபாய்.',
    artisan: 'நான் மேற்கு வங்காளத்தைச் சேர்ந்த 42 வயது கைவினை கலைஞர், ஆண்டு வருமானம் 60,000 ரூபாய்.',
    rural_woman: 'நான் மகாராஷ்டிராவின் கிராமப்புறத்தைச் சேர்ந்த 28 வயது பெண், குடும்ப ஆண்டு வருமானம் 45,000 ரூபாய், வாழ்வாதார திட்டம் தேவை.'
  },
  bn: {
    farmer: 'আমি উত্তর প্রদেশের একজন ৩৫ বছর বয়সী কৃষক, আমার ২ একর চাষযোগ্য জমি এবং বার্ষিক আয় ৯০,০০০ টাকা।',
    student: 'আমি তামিলনাড়ুর ২০ বছর বয়সী কলেজ ছাত্রী, উচ্চশিক্ষার জন্য স্কলারশিপ খুঁজছি। বার্ষিক পারিবারিক আয় ৮০,০০০ টাকা।',
    artisan: 'আমি পশ্চিমবঙ্গ থেকে ৪২ বছর বয়সী হস্তশিল্প কারিগর, বার্ষিক আয় ৬০,০০০ টাকা।',
    rural_woman: 'আমি মহারাষ্ট্রের গ্রামীণ অঞ্চলের ২৮ বছর বয়সী মহিলা, পারিবারিক বার্ষিক আয় ৪৫,০০০ টাকা, জীবিকা প্রকল্প চাই।'
  },
  te: {
    farmer: 'నేను ఉత్తర ప్రదేశ్‌కు చెందిన 35 ఏళ్ల రైతును, నాకు 2 ఎకరాల సాగు భూమి మరియు వార్షిక ఆదాయం రూ. 90,000 ఉంది.',
    student: 'నేను తమిళనాడుకు చెందిన 20 ఏళ్ల కళాశాల విద్యార్థిని, ఉన్నత చదువుల కోసం స్కాలర్‌షిప్ వెతుకుతున్నాను. వార్షిక ఆదాయం రూ. 80,000.',
    artisan: 'నేను పశ్చిమ బెంగాల్‌కు చెందిన 42 ఏళ్ల చేతివృత్తుల కళాకారుడిని, వార్షిక ఆదాయం రూ. 60,000.',
    rural_woman: 'నేను మహారాష్ట్ర గ్రామీణ ప్రాంతానికి చెందిన 28 ఏళ్ల మహిళను, కుటుంబ వార్షిక ఆదాయం రూ. 45,000, జీవనోపాధి పథకం కావాలి.'
  },
  mr: {
    farmer: 'मी उत्तर प्रदेशमधील ३५ वर्षांचा शेतकरी आहे, २ एकर शेती जमीन आणि वार्षिक उत्पन्न ९०,००० रुपये आहे.',
    student: 'मी तामिळनाडूतील २० वर्षांची विद्यार्थिनी आहे, उच्च शिक्षणासाठी शिष्यवृत्ती शोधत आहे. कौटुंबिक उत्पन्न ८०,००० रुपये आहे.',
    artisan: 'मी पश्चिम बंगालमधील ४२ वर्षांची हस्तकला कारागीर आहे, वार्षिक उत्पन्न ६०,००० रुपये आहे.',
    rural_woman: 'मी महाराष्ट्रातील ग्रामीण भागातील २८ वर्षांची महिला आहे, कुटुंबाचे वार्षिक उत्पन्न ४५,००० रुपये असून उपजीविका योजनेची गरज आहे.'
  },
  gu: {
    farmer: 'હું ઉત્તર પ્રદેશનો 35 વર્ષીય ખેડૂત છું, મારી પાસે 2 એકર ખેતીની જમીન અને વાર્ષિક આવક 90000 રૂપિયા છે.',
    student: 'હું તમિલનાડુની 20 વર્ષીય કોલેજ વિદ્યાર્થિની છું, ઉચ્ચ શિક્ષણ માટે સ્કોલરશિપ શોધી રહી છું. વાર્ષિક આવક 80,000 રૂપિયા છે.',
    artisan: 'હું પશ્ચિમ બંગાળનો 42 વર્ષીય હસ્તકલા કારીગર છું, વાર્ષિક આવક 60,000 રૂપિયા છે.',
    rural_woman: 'હું મહારાષ્ટ્રના ગ્રામીણ વિસ્તારની 28 વર્ષીય મહિલા છું, કૌટુંબિક આવક 45,000 રૂપિયા છે.'
  },
  pa: {
    farmer: 'ਮੈਂ ਉੱਤਰ ਪ੍ਰਦੇਸ਼ ਦਾ 35 ਸਾਲਾ ਕਿਸਾਨ ਹਾਂ, ਮੇਰੇ ਕੋਲ 2 ਏਕੜ ਜ਼ਮੀਨ ਅਤੇ ਸਾਲਾਨਾ ਆਮਦਨ 90,000 ਰੁਪਏ ਹੈ।',
    student: 'ਮੈਂ ਤਾਮਿਲਨਾਡੂ ਦੀ 20 ਸਾਲਾ ਕਾਲਜ ਵਿਦਿਆਰਥਣ ਹਾਂ, ਉੱਚ ਸਿੱਖਿਆ ਲਈ ਸਕਾਲਰਸ਼ਿਪ ਲੱਭ ਰਹੀ ਹਾਂ। ਸਾਲਾਨਾ ਆਮਦਨ 80,000 ਰੁਪਏ ਹੈ।',
    artisan: 'ਮੈਂ ਪੱਛਮੀ ਬੰਗਾਲ ਦਾ 42 ਸਾਲਾ ਦਸਤਕਾਰ ਹਾਂ, ਸਾਲਾਨਾ ਆਮਦਨ 60,000 ਰੁਪਏ ਹੈ।',
    rural_woman: 'ਮੈਂ ਮਹਾਰਾਸ਼ਟਰ ਦੇ ਪੇਂਡੂ ਖੇਤਰ ਦੀ 28 ਸਾਲਾ ਔਰਤ ਹਾਂ, ਪਰਿਵਾਰਕ ਸਾਲਾਨਾ ਆਮਦਨ 45,000 ਰੁਪਏ ਹੈ।'
  },
  kn: {
    farmer: 'ನಾನು ಉತ್ತರ ಪ್ರದೇಶದ 35 ವರ್ಷದ ರೈತ, 2 ಎಕರೆ ಕೃಷಿ ಭೂಮಿ ಮತ್ತು ವಾರ್ಷಿಕ ಆದಾಯ 90,000 ರೂಪಾಯಿ.',
    student: 'ನಾನು ತಮಿಳುನಾಡಿನ 20 ವರ್ಷದ ಕಾಲೇಜು ವಿದ್ಯಾರ್ಥಿನಿ, ಉನ್ನತ ಶಿಕ್ಷಣಕ್ಕಾಗಿ ವಿದ್ಯಾರ್ಥಿವೇತನ ಹುಡುಕುತ್ತಿದ್ದೇನೆ. ವಾರ್ಷಿಕ ಆದಾಯ 80,000 ರೂ.',
    artisan: 'ನಾನು ಪಶ್ಚಿಮ ಬಂಗಾಳದ 42 ವರ್ಷದ ಕರಕುಶಲ ಕಲಾವಿದೆ, ವಾರ್ಷಿಕ ಆದಾಯ 60,000 ರೂ.',
    rural_woman: 'ನಾನು ಮಹಾರಾಷ್ಟ್ರದ ಗ್ರಾಮೀಣ ಭಾಗದ 28 ವರ್ಷದ ಮಹಿಳೆ, ಕುಟುಂಬದ ವಾರ್ಷಿಕ ಆದಾಯ 45,000 ರೂ.'
  },
  ml: {
    farmer: 'ഞാൻ ഉത്തർപ്രദേശിൽ നിന്നുള്ള 35 വയസ്സുള്ള കർഷകനാണ്, 2 ഏക്കർ കൃഷിഭൂമിയും വാർഷിക വരുമാനം 90,000 രൂപയുമാണ്.',
    student: 'ഞാൻ തമിഴ്നാട്ടിൽ നിന്നുള്ള 20 വയസ്സുള്ള കോളേജ് വിദ്യാർത്ഥിനിയാണ്, ഉന്നത വിദ്യാഭ്യാസ സ്കോളർഷിപ്പ് അന്വേഷിക്കുന്നു. വരുമാനം 80,000 രൂപ.',
    artisan: 'ഞാൻ പശ്ചിമ ബംഗാളിൽ നിന്നുള്ള 42 വയസ്സുള്ള കരകൗശല വിദഗ്ദ്ധനാണ്, വാർഷിക വരുമാനം 60,000 രൂപ.',
    rural_woman: 'ഞാൻ മഹാരാഷ്ട്രയിലെ ഗ്രാമപ്രദേശത്ത് നിന്നുള്ള 28 വയസ്സുള്ള സ്ത്രീയാണ്, വാർഷിക വരുമാനം 45,000 രൂപ.'
  },
  or: {
    farmer: 'ମୁଁ ଉତ୍ତର ପ୍ରଦେଶର ଜଣେ ୩୫ ବର୍ଷୀୟ ଚାଷୀ, ୨ ଏକର ଚାଷ ଜମି ଏବଂ ବାର୍ଷିକ ଆୟ ୯୦,୦୦୦ ଟଙ୍କା।',
    student: 'ମୁଁ ତାମିଲନାଡୁର ଜଣେ ୨୦ ବର୍ଷୀୟ ଛାତ୍ରୀ, ଉଚ୍ଚଶିକ୍ଷା ପାଇଁ ସ୍କଲାରସିପ୍ ଖୋଜୁଛି। ବାର୍ଷିକ ଆୟ ୮୦,୦୦୦ ଟଙ୍କା।',
    artisan: 'ମୁଁ ପଶ୍ଚିମବଙ୍ଗର ଜଣେ ୪୨ ବର୍ଷୀୟ ହସ୍ତଶିଳ୍ପୀ, ବାର୍ଷିକ ଆୟ ୬୦,୦୦୦ ଟଙ୍କା।',
    rural_woman: 'ମୁଁ ମହାରାଷ୍ଟ୍ରର ଗ୍ରାମୀଣ ଅଞ୍ଚଳର ଜଣେ ୨୮ ବର୍ଷୀୟା ମହିଳା, ପାରିବାରିକ ବାର୍ଷିକ ଆୟ ୪୫,୦୦୦ ଟଙ୍କା।'
  }
};

// ── UI Translations Dictionary ───────────────────────────────────────────────
const UI_TRANSLATIONS = {
  en: {
    brand_sub: 'Government Scheme Discovery & Rule Engine',
    hero_tagline: '🤝 Independent Public Welfare Project',
    hero_heading: "Find the support you're entitled to.",
    hero_subheadline: 'First-ever AI-native system to address all Indian government schemes baseline for your real life.',
    verified_schemes: 'Verified Schemes',
    active_rules: 'Active Rules',
    vector_chunks: 'Vector Chunks',
    step1_title: 'Your story, in your words.',
    step1_desc: 'Speak or type in any Indian language. The engine extracts your age, state, income, land, and occupation instantly.',
    try_samples: 'Try sample citizens:',
    bot_greeting_title: 'Namaste, I can help you find the right schemes.',
    bot_greeting_sub: 'Tell me a little about yourself: your age, the state you live in, your household income, and what you do for work.',
    input_placeholder: 'Type or click the microphone to describe yourself in English, Hindi, Hinglish, Tamil, etc...',
    mic_label: 'Voice',
    btn_extract: 'Extract Profile',
    btn_run_rules: 'Run 381 Eligibility Rules Now',
    clarification_title: '💡 Complete your profile for 100% rule accuracy:',
    step2_title: 'Built around your life.',
    step2_desc: 'Hybrid deterministic rule engine + semantic ranking surfaces the exact schemes you qualify for with granular explainability.',
    cat_all: 'All Schemes',
    cat_agri: 'Agriculture & Rural',
    cat_edu: 'Education & Learning',
    cat_sec: 'Social Security & Pension',
    cat_fin: 'Financial & Insurance',
    cat_health: 'Health & Wellness',
    cat_women: 'Women & Child',
    cat_emp: 'Employment & Skills',
    sort_label: 'Sort by:',
    sort_score: 'Highest Match %',
    sort_rules: 'Most Passed Rules',
    sort_name: 'Scheme Name (A–Z)',
    recs_empty_title: 'No recommendations yet',
    recs_empty_desc: 'Type a short description or pick a persona to see live results evaluated against 381 active rules.',
    recs_empty_btn: 'Go to Step 1 & Pick a Persona',
    step3_title: 'Scheme Comparison Matrix',
    step3_desc: 'Compare up to 5 schemes side-by-side on eligibility rules, benefits, documentation, and application process.',
    compare_btn: 'Compare Now',
    export_csv: 'Export CSV',
    print: 'Print',
    step4_title: 'Ask the scheme documents.',
    step4_desc: 'Ask plain text questions regarding scheme details. Grounded strictly in official gazette notifications with hallucination guardrails.',
    target_doc_label: 'Target Scheme Document:',
    resp_lang_label: 'Response Language:',
    quick_questions_label: 'Quick Questions:',
    qq_benefit: 'What is the benefit amount?',
    qq_docs: 'What documents are required?',
    qq_apply: 'How to apply?',
    qq_spacecraft: '🛡️ Spacecraft License (Test Anti-Hallucination)',
    qa_placeholder: "Type any specific question about this scheme's eligibility, funds, or process...",
    qa_btn: 'Ask Document',
    qa_btn_searching: 'Searching Docs...',
    qa_official_answer: 'Official Answer:',
    citations_header: 'Official Gazette Excerpts & Citations',
    raw_json_header: 'Terminal View (Raw JSON)'
  },
  hi: {
    brand_sub: 'सरकारी योजना खोज एवं नियम इंजन',
    hero_tagline: '🤝 स्वतंत्र जन कल्याण परियोजना',
    hero_heading: 'वह सरकारी सहायता खोजें जिसके आप हकदार हैं।',
    hero_subheadline: 'भारतीय सरकारी योजनाओं के आधार पर आपके वास्तविक जीवन के लिए निर्मित प्रथम एआई-संचालित प्रणाली।',
    verified_schemes: 'सत्यापित योजनाएं',
    active_rules: 'सक्रिय नियम',
    vector_chunks: 'वेक्टर चंक्स',
    step1_title: 'आपकी कहानी, आपके अपने शब्दों में।',
    step1_desc: 'अपनी किसी भी भाषा में बोलें या लिखें। इंजन तुरंत आपकी उम्र, राज्य, आय, जमीन और व्यवसाय की पहचान करता है।',
    try_samples: 'नमूना नागरिक चुनें:',
    bot_greeting_title: 'नमस्ते, मैं सही सरकारी योजनाएं खोजने में आपकी मदद कर सकता हूँ।',
    bot_greeting_sub: 'अपने बारे में थोड़ा बताएं: आपकी उम्र, निवास राज्य, वार्षिक आय और आपका काम या व्यवसाय।',
    input_placeholder: 'हिंदी, अंग्रेजी, तमिल आदि में अपने बारे में लिखें या माइक दबाकर बोलें...',
    mic_label: 'बोलें',
    btn_extract: 'प्रोफ़ाइल निकालें',
    btn_run_rules: '381 पात्रता नियम अभी चलाएं',
    clarification_title: '💡 100% सही पात्रता जांच के लिए अपनी प्रोफ़ाइल पूरी करें:',
    step2_title: 'आपके जीवन के अनुसार निर्मित।',
    step2_desc: 'हाइब्रिड नियम इंजन + सिमेंटिक रैंकिंग उन योजनाओं को सामने लाती है जिनके आप वास्तव में पात्र हैं।',
    cat_all: 'सभी योजनाएं',
    cat_agri: 'कृषि एवं ग्रामीण',
    cat_edu: 'शिक्षा एवं अध्ययन',
    cat_sec: 'सामाजिक सुरक्षा व पेंशन',
    cat_fin: 'वित्तीय एवं बीमा',
    cat_health: 'स्वास्थ्य एवं कल्याण',
    cat_women: 'महिला एवं बाल विकास',
    cat_emp: 'रोजगार एवं कौशल',
    sort_label: 'क्रमबद्ध करें:',
    sort_score: 'उच्चतम मिलान %',
    sort_rules: 'अधिकतम पारित नियम',
    sort_name: 'योजना नाम (A–Z)',
    recs_empty_title: 'अभी कोई सिफारिश नहीं है',
    recs_empty_desc: '381 सक्रिय नियमों के विरुद्ध परिणाम देखने के लिए अपना विवरण लिखें या एक नागरिक चुनें।',
    recs_empty_btn: 'चरण 1 पर जाएं और नागरिक चुनें',
    step3_title: 'योजना तुलनात्मक विवरण',
    step3_desc: 'पात्रता, लाभ, दस्तावेज और आवेदन प्रक्रिया पर एक साथ 5 योजनाओं की तुलना करें।',
    compare_btn: 'तुलना करें',
    export_csv: 'सीएसवी निर्यात',
    print: 'प्रिंट करें',
    step4_title: 'योजना दस्तावेजों से सीधे पूछें।',
    step4_desc: 'योजना के बारे में कोई भी प्रश्न पूछें। आधिकारिक राजपत्र पर आधारित सटीक एवं सुरक्षित उत्तर।',
    target_doc_label: 'लक्षित योजना दस्तावेज:',
    resp_lang_label: 'उत्तर भाषा:',
    quick_questions_label: 'त्वरित प्रश्न:',
    qq_benefit: 'योजना का लाभ और राशि क्या है?',
    qq_docs: 'कौन-से दस्तावेज आवश्यक हैं?',
    qq_apply: 'आवेदन कैसे करें?',
    qq_spacecraft: '🛡️ अंतरिक्ष यान लाइसेंस (गार्डरेल जांच)',
    qa_placeholder: 'इस योजना की पात्रता, राशि या प्रक्रिया के बारे में कोई भी प्रश्न पूछें...',
    qa_btn: 'दस्तावेज से पूछें',
    qa_btn_searching: 'खोज जारी है...',
    qa_official_answer: 'आधिकारिक उत्तर:',
    citations_header: 'आधिकारिक राजपत्र उद्धरण एवं संदर्भ',
    raw_json_header: 'टर्मिनल दृश्य (कच्चा JSON)'
  },
  hinglish: {
    brand_sub: 'Government Scheme Discovery & Rule Engine',
    hero_tagline: '🤝 Independent Public Welfare Project',
    hero_heading: "Woh support paayein jiske aap haqdaar hain.",
    hero_subheadline: "Real life ke hisaab se Indian government schemes ko baseline karne wala AI-native system.",
    verified_schemes: 'Verified Schemes',
    active_rules: 'Active Rules',
    vector_chunks: 'Vector Chunks',
    step1_title: 'Aapki kahani, aapke shabdon me.',
    step1_desc: 'Apni language me bolein ya likhein. Engine aapki age, state, income aur occupation turant extract karega.',
    try_samples: 'Sample citizens try karein:',
    bot_greeting_title: 'Namaste, main aapke liye sahi schemes dhoondhne me help karunga.',
    bot_greeting_sub: 'Apne baare me batayein: aapki age, state, annual income aur aap kya kaam karte hain.',
    input_placeholder: 'Type karein ya mic click karke bolna shuru karein...',
    mic_label: 'Bolein',
    btn_extract: 'Extract Profile',
    btn_run_rules: 'Run 381 Rules Now',
    clarification_title: '💡 100% rule accuracy ke liye profile complete karein:',
    step2_title: 'Aapki life ke around built.',
    step2_desc: 'Hybrid rule engine + semantic ranking wahi schemes dikhata hai jiske aap eligible hain.',
    cat_all: 'All Schemes',
    cat_agri: 'Agriculture & Rural',
    cat_edu: 'Education & Learning',
    cat_sec: 'Social Security & Pension',
    cat_fin: 'Financial & Insurance',
    cat_health: 'Health & Wellness',
    cat_women: 'Women & Child',
    cat_emp: 'Employment & Skills',
    sort_label: 'Sort by:',
    sort_score: 'Highest Match %',
    sort_rules: 'Most Passed Rules',
    sort_name: 'Scheme Name (A–Z)',
    recs_empty_title: 'Abhi koi recommendations nahi hain',
    recs_empty_desc: 'Live results dekhne ke liye details type karein ya persona select karein.',
    recs_empty_btn: 'Step 1 par jayein aur Persona chunein',
    step3_title: 'Scheme Comparison Matrix',
    step3_desc: 'Up to 5 schemes ko side-by-side compare karein rules, benefits aur application process par.',
    compare_btn: 'Compare Now',
    export_csv: 'Export CSV',
    print: 'Print',
    step4_title: 'Ask the scheme documents.',
    step4_desc: 'Scheme details ke baare me seedhe question puchein with official grounding.',
    target_doc_label: 'Target Scheme Document:',
    resp_lang_label: 'Response Language:',
    quick_questions_label: 'Quick Questions:',
    qq_benefit: 'Benefit amount kitna milta hai?',
    qq_docs: 'Kaun se documents chahiye?',
    qq_apply: 'Kaise apply karein?',
    qq_spacecraft: '🛡️ Spacecraft License (Test Guardrail)',
    qa_placeholder: 'Scheme ke baare me koi bhi question puchein...',
    qa_btn: 'Ask Document',
    qa_btn_searching: 'Searching Docs...',
    qa_official_answer: 'Official Answer:',
    citations_header: 'Official Gazette Excerpts & Citations',
    raw_json_header: 'Terminal View (Raw JSON)'
  },
  ta: {
    brand_sub: 'அரசு நலத்திட்ட கண்டறிதல் மற்றும் விதி இயந்திரம்',
    hero_tagline: '🤝 தன்னாட்சி மக்கள் நலத் திட்டம்',
    hero_heading: 'நீங்கள் பெற வேண்டிய அரசு உதவிகளை கண்டறியுங்கள்.',
    hero_subheadline: 'இந்திய அரசு திட்டங்களை உங்கள் வாழ்க்கைக்கு ஏற்ப கண்டறியும் முதல் AI தளம்.',
    verified_schemes: 'சரிபார்க்கப்பட்ட திட்டங்கள்',
    active_rules: 'செயலில் உள்ள விதிகள்',
    vector_chunks: 'வெக்டர் தொகுதிகள்',
    step1_title: 'உங்கள் கதை, உங்கள் வார்த்தைகளில்.',
    step1_desc: 'எந்த மொழியிலும் பேசவும் அல்லது தட்டச்சு செய்யவும். உங்கள் வயது, மாநிலம், வருமானம் உடனடியாக கண்டறியப்படும்.',
    try_samples: 'மாதிரி குடிமக்கள்:',
    bot_greeting_title: 'வணக்கம், சரியான திட்டங்களை கண்டறிய நான் உதவுகிறேன்.',
    bot_greeting_sub: 'உங்களைப் பற்றி கூறுங்கள்: உங்கள் வயது, வசிக்கும் மாநிலம், குடும்ப வருமானம் மற்றும் தொழில்.',
    input_placeholder: 'தமிழிலோ அல்லது ஆங்கிலத்திலோ பேசவும் அல்லது தட்டச்சு செய்யவும்...',
    mic_label: 'பேசுங்கள்',
    btn_extract: 'விவரங்களை எடுக்க',
    btn_run_rules: '381 தகுதி விதிகளை இயக்கு',
    clarification_title: '💡 100% துல்லியமான தகுதிக்கு விவரங்களை பூர்த்தி செய்யவும்:',
    step2_title: 'உங்கள் வாழ்க்கைக்கேற்ற திட்டங்கள்.',
    step2_desc: 'விதி இயந்திரம் மற்றும் சொல் பொருள் தேடல் மூலம் நீங்கள் தகுதி பெறும் திட்டங்கள் பட்டியலிடப்படுகின்றன.',
    cat_all: 'அனைத்து திட்டங்கள்',
    cat_agri: 'விவசாயம் & கிராமப்புறம்',
    cat_edu: 'கல்வி & கற்றல்',
    cat_sec: 'சமூக பாதுகாப்பு & ஓய்வூதியம்',
    cat_fin: 'நிதி & காப்பீடு',
    cat_health: 'சுகாதாரம் & நல்வாழ்வு',
    cat_women: 'பெண்கள் & குழந்தைகள்',
    cat_emp: 'வேலைவாய்ப்பு & திறன்கள்',
    sort_label: 'வரிசைப்படுத்து:',
    sort_score: 'அதிகபட்ச பொருத்தம் %',
    sort_rules: 'அதிக விதிகள் தேர்ச்சி',
    sort_name: 'திட்டத்தின் பெயர் (A–Z)',
    recs_empty_title: 'பரிந்துரைகள் எதுவும் இல்லை',
    recs_empty_desc: 'முடிவுகளைப் பார்க்க உங்கள் விவரங்களைத் தட்டச்சு செய்யவும் அல்லது மாதிரியைத் தேர்ந்தெடுக்கவும்.',
    recs_empty_btn: 'படி 1-க்கு சென்று மாதிரியை தேர்வு செய்க',
    step3_title: 'திட்ட ஒப்பீட்டு அட்டவணை',
    step3_desc: '5 திட்டங்கள் வரை தகுதி, நன்மைகள் மற்றும் விண்ணப்பிக்கும் முறையை ஒப்பிடுக.',
    compare_btn: 'ஒப்பிடுக',
    export_csv: 'CSV ஏற்றுமதி',
    print: 'அச்சிடுக',
    step4_title: 'திட்ட ஆவணங்களிடம் கேளுங்கள்.',
    step4_desc: 'அரசிதழ் வழிகாட்டுதல்களின் அடிப்படையில் திட்ட விவரங்களை நேரடியாகக் கேட்கவும்.',
    target_doc_label: 'இலக்கு திட்ட ஆவணம்:',
    resp_lang_label: 'பதில் மொழி:',
    quick_questions_label: 'விரைவு வினாக்கள்:',
    qq_benefit: 'திட்டத்தின் உதவித்தொகை எவ்வளவு?',
    qq_docs: 'தேவையான ஆவணங்கள் எவை?',
    qq_apply: 'விண்ணப்பிப்பது எப்படி?',
    qq_spacecraft: '🛡️ விண்கல உரிமம் (தடுப்பு சோதனை)',
    qa_placeholder: 'திட்டத்தின் தகுதி அல்லது செயல்முறை பற்றி கேட்கவும்...',
    qa_btn: 'ஆவணத்திடம் கேட்கவும்',
    qa_btn_searching: 'தேடுகிறது...',
    qa_official_answer: 'அதிகாரப்பூர்வ பதில்:',
    citations_header: 'அதிகாரப்பூர்வ அரசிதழ் குறிப்புகள்',
    raw_json_header: 'முனைய காட்சி (Raw JSON)'
  },
  bn: {
    brand_sub: 'সরকারি প্রকল্প অনুসন্ধান ও নিয়ম ইঞ্জিন',
    hero_tagline: '🤝 স্বতন্ত্র জনকল্যাণমূলক উদ্যোগ',
    hero_heading: 'আপনার প্রাপ্য সরকারি সহায়তা খুঁজে নিন।',
    hero_subheadline: 'ভারতীয় সরকারি প্রকল্পগুলির উপর ভিত্তি করে আপনার জীবনের জন্য নির্মিত প্রথম AI ব্যবস্থা।',
    verified_schemes: 'যাচাইকৃত প্রকল্পসমূহ',
    active_rules: 'সক্রিয় নিয়মাবলী',
    vector_chunks: 'ভেক্টর চাঙ্কস',
    step1_title: 'আপনার কথা, আপনার ভাষায়।',
    step1_desc: 'যেকোনো ভাষায় কথা বলুন বা টাইপ করুন। ইঞ্জিন আপনার বয়স, রাজ্য, আয় এবং পেশা শনাক্ত করবে।',
    try_samples: 'নমুনা নাগরিক বেছে নিন:',
    bot_greeting_title: 'নমস্কার, আমি আপনাকে সঠিক সরকারি প্রকল্প খুঁজতে সাহায্য করব।',
    bot_greeting_sub: 'আপনার বয়স, রাজ্য, পারিবারিক আয় এবং পেশা সম্পর্কে কিছু বলুন।',
    input_placeholder: 'বাংলা বা অন্য ভাষায় নিজের সম্পর্কে লিখুন বা মাইকে ক্লিক করুন...',
    mic_label: 'বলুন',
    btn_extract: 'প্রোফাইল তৈরি করুন',
    btn_run_rules: '৩৮১টি নিয়ম প্রয়োগ করুন',
    clarification_title: '💡 ১০০% নির্ভুলতার জন্য তথ্য সম্পূর্ণ করুন:',
    step2_title: 'আপনার প্রয়োজন অনুযায়ী তৈরি।',
    step2_desc: 'নিয়ম ইঞ্জিন এবং সিম্যান্টিক অনুসন্ধানের মাধ্যমে উপযুক্ত প্রকল্পগুলি তুলে ধরা হয়।',
    cat_all: 'সমস্ত প্রকল্প',
    cat_agri: 'কৃষি ও গ্রামীণ',
    cat_edu: 'শিক্ষা ও শিখন',
    cat_sec: 'সামাজিক সুরক্ষা ও পেনশন',
    cat_fin: 'আর্থিক ও বীমা',
    cat_health: 'স্বাস্থ্য ও কল্যাণ',
    cat_women: 'নারী ও শিশু',
    cat_emp: 'কর্মসংস্থান ও দক্ষতা',
    sort_label: 'সাজান:',
    sort_score: 'সর্বোচ্চ মিল %',
    sort_rules: 'সর্বাধিক উত্তীর্ণ নিয়ম',
    sort_name: 'প্রকল্পের নাম (A–Z)',
    recs_empty_title: 'এখনও কোনো সুপারিশ নেই',
    recs_empty_desc: 'ফলাফল দেখতে আপনার বিবরণ লিখুন বা একটি প্রোফাইল নির্বাচন করুন।',
    recs_empty_btn: 'ধাপ ১-এ যান ও নমুনা বেছে নিন',
    step3_title: 'প্রকল্প তুলনামূলক ম্যাট্রিক্স',
    step3_desc: 'যোগ্যতা, সুবিধা এবং আবেদন প্রক্রিয়ার ভিত্তিতে ৫টি প্রকল্প পাশাপাশি তুলনা করুন।',
    compare_btn: 'তুলনা করুন',
    export_csv: 'CSV ডাউনলোড',
    print: 'প্রিন্ট করুন',
    step4_title: 'সরকারি নথি থেকে জানুন।',
    step4_desc: 'অফিসিয়াল গেজেট বিজ্ঞপ্তির ভিত্তিতে যেকোনো প্রশ্ন জিজ্ঞাসা করুন।',
    target_doc_label: 'উদ্দিষ্ট প্রকল্প নথি:',
    resp_lang_label: 'উত্তরের ভাষা:',
    quick_questions_label: 'দ্রুত প্রশ্ন:',
    qq_benefit: 'সুবিধার পরিমাণ কত টাকা?',
    qq_docs: 'কি কি কাগজপত্র প্রয়োজন?',
    qq_apply: 'কিভাবে আবেদন করতে হবে?',
    qq_spacecraft: '🛡️ মহাকাশযান লাইসেন্স (গার্ডরেল পরীক্ষা)',
    qa_placeholder: 'এই প্রকল্পের বিষয়ে যেকোনো প্রশ্ন লিখুন...',
    qa_btn: 'নথি থেকে জানুন',
    qa_btn_searching: 'অনুসন্ধান চলছে...',
    qa_official_answer: 'অফিসিয়াল উত্তর:',
    citations_header: 'অফিসিয়াল তথ্যসূত্র ও উদ্ধৃতি',
    raw_json_header: 'র ফরম্যাট (Raw JSON)'
  },
  te: {
    brand_sub: 'ప్రభుత్వ పథకాల గుర్తింపు మరియు రూల్ ఇంజిన్',
    hero_tagline: '🤝 స్వతంత్ర ప్రజా సంక్షేమ ప్రాజెక్ట్',
    hero_heading: 'మీకు అర్హత ఉన్న ప్రభుత్వ సహాయాన్ని కనుగొనండి.',
    hero_subheadline: 'భారతీయ ప్రభుత్వ పథకాల ఆధారంగా మీ నిజ జీవితానికి తోడ్పడే మొదటి AI వ్యవస్థ.',
    verified_schemes: 'ధృవీకరించిన పథకాలు',
    active_rules: 'క్రియాశీల నిబంధనలు',
    vector_chunks: 'వెక్టార్ భాగాలు',
    step1_title: 'మీ కథ, మీ మాటల్లో.',
    step1_desc: 'మీకు నచ్చిన భాషలో మాట్లాడండి లేదా టైప్ చేయండి. మీ వయస్సు, రాష్ట్రం, ఆదాయం వెంటనే గుర్తించబడతాయి.',
    try_samples: 'నమూనా పౌరులను ఎంచుకోండి:',
    bot_greeting_title: 'నమస్కారం, సరైన పథకాలను కనుగొనడంలో నేను మీకు సహాయం చేస్తాను.',
    bot_greeting_sub: 'మీ గురించి చెప్పండి: మీ వయస్సు, రాష్ట్రం, వార్షిక ఆదాయం మరియు మీ పని.',
    input_placeholder: 'తెలుగులో లేదా ఇంగ్లీషులో టైప్ చేయండి లేదా మాట్లాడండి...',
    mic_label: 'మాట్లాడండి',
    btn_extract: 'ప్రొఫైల్ సేకరించు',
    btn_run_rules: '381 నిబంధనలను తనిఖీ చేయండి',
    clarification_title: '💡 100% ఖచ్చితత్వం కోసం మీ వివరాలను పూర్తి చేయండి:',
    step2_title: 'మీ జీవితానికి తగిన పథకాలు.',
    step2_desc: 'రూల్ ఇంజిన్ మరియు సెమాంటిక్ ర్యాంకింగ్ ద్వారా మీరు అర్హులైన పథకాలను స్పష్టంగా తెలుసుకోండి.',
    cat_all: 'అన్ని పథకాలు',
    cat_agri: 'వ్యవసాయం & గ్రామీణ',
    cat_edu: 'విద్య & అభ్యాసం',
    cat_sec: 'సామాజిక భద్రత & పింఛను',
    cat_fin: 'ఆర్థిక & భీమా',
    cat_health: 'ఆరోగ్యం & సంక్షేమం',
    cat_women: 'మహిళా & శిశు సంక్షేమం',
    cat_emp: 'ఉపాధి & నైపుణ్యాలు',
    sort_label: 'క్రమబద్ధీకరించు:',
    sort_score: 'అత్యధిక సరిపోలిక %',
    sort_rules: 'ఎక్కువ నిబంధనలు అర్హత',
    sort_name: 'పథకం పేరు (A–Z)',
    recs_empty_title: 'ఇంకా సిఫార్సులు లేవు',
    recs_empty_desc: 'ఫలితాలను చూడటానికి మీ వివరాలను నమోదు చేయండి.',
    recs_empty_btn: 'దశ 1 కి వెళ్లి ఎంచుకోండి',
    step3_title: 'పథకాల తులనాత్మక వివరాలు',
    step3_desc: 'అర్హతలు, ప్రయోజనాలు మరియు దరఖాస్తు విధానం ఆధారంగా 5 పథకాలను పోల్చండి.',
    compare_btn: 'పోల్చండి',
    export_csv: 'CSV ఎగుమతి',
    print: 'ప్రింట్',
    step4_title: 'పథకం పత్రాలను నేరుగా అడగండి.',
    step4_desc: 'అధికారిక గెజిట్ మార్గదర్శకాల ఆధారంగా పథకం గురించి ప్రశ్నలు అడగండి.',
    target_doc_label: 'లక్ష్య పథకం పత్రం:',
    resp_lang_label: 'సమాధాన భాష:',
    quick_questions_label: 'త్వరిత ప్రశ్నలు:',
    qq_benefit: 'పథకం ప్రయోజనం మరియు మొత్తం ఎంత?',
    qq_docs: 'ఏ పత్రాలు అవసరం?',
    qq_apply: 'ఎలా దరఖాస్తు చేయాలి?',
    qq_spacecraft: '🛡️ అంతరిక్ష వాహక లైసెన్స్ (రక్షణ పరీక్ష)',
    qa_placeholder: 'పథకం అర్హత లేదా ప్రక్రియ గురించి అడగండి...',
    qa_btn: 'పత్రాన్ని అడగండి',
    qa_btn_searching: 'వెతుకుతోంది...',
    qa_official_answer: 'అధికారిక సమాధానం:',
    citations_header: 'అధికారిక గెజిట్ ఆధారాలు',
    raw_json_header: 'రా JSON వీక్షణ'
  },
  mr: {
    brand_sub: 'शासकीय योजना शोध आणि नियम इंजिन',
    hero_tagline: '🤝 स्वतंत्र लोककल्याण प्रकल्प',
    hero_heading: 'तुम्हाला मिळणारे शासकीय सहाय्य शोधा.',
    hero_subheadline: 'भारतीय सरकारी योजनांच्या आधारे तुमच्या जीवनासाठी तयार केलेली पहिली AI प्रणाली.',
    verified_schemes: 'सत्यापित योजना',
    active_rules: 'सक्रिय नियम',
    vector_chunks: 'वेक्टर चंक्स',
    step1_title: 'तुमची गोष्ट, तुमच्या स्वतःच्या शब्दांत.',
    step1_desc: 'मराठीत बोला किंवा टाइप करा. वय, राज्य, उत्पन्न आणि व्यवसाय त्वरित ओळखले जातात.',
    try_samples: 'नमुना नागरिक निवडा:',
    bot_greeting_title: 'नमस्ते, मी तुम्हाला योग्य शासकीय योजना शोधण्यात मदत करू शकतो.',
    bot_greeting_sub: 'आपल्याबद्दल सांगा: आपले वय, राहणारे राज्य, वार्षिक उत्पन्न आणि व्यवसाय.',
    input_placeholder: 'मराठीत किंवा इंग्रजीत माहिती लिहा किंवा माइकवर क्लिक करा...',
    mic_label: 'बोला',
    btn_extract: 'माहिती काढा',
    btn_run_rules: '३८१ नियम आता तपासा',
    clarification_title: '💡 अचूक तपासणीसाठी माहिती पूर्ण करा:',
    step2_title: 'तुमच्या गरजेनुसार तयार.',
    step2_desc: 'नियम इंजिन आणि सिमेंटिक शोध याद्वारे पात्र योजनांची यादी मिळते.',
    cat_all: 'सर्व योजना',
    cat_agri: 'कृषी व ग्रामीण',
    cat_edu: 'शिक्षण व अभ्यास',
    cat_sec: 'सामाजिक सुरक्षा व पेन्शन',
    cat_fin: 'आर्थिक व विमा',
    cat_health: 'आरोग्य व कल्याण',
    cat_women: 'महिला व बालविकास',
    cat_emp: 'रोजगार व कौशल्ये',
    sort_label: 'क्रमवारी लावा:',
    sort_score: 'सर्वाधिक जुळणारे %',
    sort_rules: 'जास्तीत जास्त उत्तीर्ण नियम',
    sort_name: 'योजनेचे नाव (A–Z)',
    recs_empty_title: 'अद्याप शिफारसी नाहीत',
    recs_empty_desc: 'परिणाम पाहण्यासाठी तुमची माहिती टाइप करा किंवा नमुना निवडा.',
    recs_empty_btn: 'पायरी १ वर जा',
    step3_title: 'योजना तुलनात्मक तक्ता',
    step3_desc: 'पात्रता, लाभ आणि अर्ज प्रक्रियेवर ५ योजनांची तुलना करा.',
    compare_btn: 'तुलना करा',
    export_csv: 'CSV डाउनलोड',
    print: 'प्रिंट',
    step4_title: 'योजनेच्या कागदपत्रांना विचारा.',
    step4_desc: 'अधिकृत राजपत्रावर आधारित कोणतीही माहिती थेट विचारा.',
    target_doc_label: 'योजना दस्तऐवज:',
    resp_lang_label: 'उत्तराची भाषा:',
    quick_questions_label: 'जलद प्रश्न:',
    qq_benefit: 'योजनेचा लाभ आणि रक्कम किती आहे?',
    qq_docs: 'कोणती कागदपत्रे लागतील?',
    qq_apply: 'अर्ज कसा करावा?',
    qq_spacecraft: '🛡️ अंतराळयान परवाना (चाचणी)',
    qa_placeholder: 'योजनेबद्दल कोणताही प्रश्न विचारा...',
    qa_btn: 'दस्तऐवजास विचारा',
    qa_btn_searching: 'शोधत आहे...',
    qa_official_answer: 'अधिकृत उत्तर:',
    citations_header: 'अधिकृत राजपत्र संदर्भ',
    raw_json_header: 'कच्चा डेटा (Raw JSON)'
  },
  gu: {
    brand_sub: 'સરકારી યોજના શોધ અને નિયમ એન્જિન',
    hero_tagline: '🤝 સ્વતંત્ર લોકકલ્યાણ પ્રોજેક્ટ',
    hero_heading: 'તમને મળવાપાત્ર સરકારી સહાય મેળવો.',
    hero_subheadline: 'ભારતીય સરકારી યોજનાઓ માટે બનાવેલ પ્રથમ AI-આધારિત સિસ્ટમ.',
    verified_schemes: 'ચકાસાયેલ યોજનાઓ',
    active_rules: 'સક્રિય નિયમો',
    vector_chunks: 'વેક્ટર ચંક્સ',
    step1_title: 'તમારી વાત, તમારા શબ્દોમાં.',
    step1_desc: 'ગુજરાતીમાં બોલો અથવા લખો. તમારી ઉંમર, રાજ્ય, આવક અને વ્યવસાય તરત જ શોધાશે.',
    try_samples: 'નમૂના નાગરિકો:',
    bot_greeting_title: 'નમસ્તે, હું તમને યોગ્ય યોજનાઓ શોધવામાં મદદ કરી શકું છું.',
    bot_greeting_sub: 'તમારી ઉંમર, રાજ્ય, વાર્ષિક આવક અને વ્યવસાય વિશે જણાવો.',
    input_placeholder: 'ગુજરાતીમાં અથવા અંગ્રેજીમાં લખો અથવા માઇક પર ક્લિક કરો...',
    mic_label: 'બોલો',
    btn_extract: 'પ્રોફાઇલ બનાવો',
    btn_run_rules: '381 નિયમો ચલાવો',
    clarification_title: '💡 ચોક્કસ પરિણામ માટે વિગતો પૂર્ણ કરો:',
    step2_title: 'તમારી જરૂરિયાત અનુસાર.',
    step2_desc: 'તમે જે યોજનાઓ માટે ખરેખર પાત્ર છો તેની યાદી.',
    cat_all: 'બધી યોજનાઓ',
    cat_agri: 'ખેતી અને ગ્રામીણ',
    cat_edu: 'શિક્ષણ',
    cat_sec: 'સામાજિક સુરક્ષા અને પેન્શન',
    cat_fin: 'નાણાકીય અને વીમો',
    cat_health: 'આરોગ્ય',
    cat_women: 'મહિલા અને બાળ',
    cat_emp: 'રોજગાર અને કૌશલ્ય',
    sort_label: 'ક્રમબદ્ધ કરો:',
    sort_score: 'સૌથી વધુ મેળ %',
    sort_rules: 'સૌથી વધુ નિયમો પાસ',
    sort_name: 'યોજના નામ (A–Z)',
    recs_empty_title: 'કોઈ ભલામણ નથી',
    recs_empty_desc: 'પરિણામ જોવા વિગતો લખો અથવા પ્રોફાઇલ પસંદ કરો.',
    recs_empty_btn: 'પગલું 1 પર જાઓ',
    step3_title: 'યોજના સરખામણી કોષ્ટક',
    step3_desc: '૫ યોજનાઓની સાથે સરખામણી કરો.',
    compare_btn: 'સરખામણી કરો',
    export_csv: 'CSV નિકાસ',
    print: 'પ્રિન્ટ',
    step4_title: 'દસ્તાવેજમાંથી પૂછો.',
    step4_desc: 'યોજના વિશે કોઈપણ પ્રશ્ન પૂછો.',
    target_doc_label: 'યોજના દસ્તાવેજ:',
    resp_lang_label: 'જવાબની ભાષા:',
    quick_questions_label: 'ઝડપી પ્રશ્નો:',
    qq_benefit: 'સહાયની રકમ કેટલી છે?',
    qq_docs: 'કયા દસ્તાવેજો જરૂરી છે?',
    qq_apply: 'અરજી કેવી રીતે કરવી?',
    qq_spacecraft: '🛡️ સ્પેસક્રાફ્ટ લાયસન્સ (ટેસ્ટ)',
    qa_placeholder: 'યોજના વિશે પ્રશ્ન પૂછો...',
    qa_btn: 'પૂછો',
    qa_btn_searching: 'શોધાઈ રહ્યું છે...',
    qa_official_answer: 'સત્તાવાર જવાબ:',
    citations_header: 'સત્તાવાર સંદર્ભો',
    raw_json_header: 'ટર્મિનલ વ્યૂ'
  },
  pa: {
    brand_sub: 'ਸਰਕਾਰੀ ਸਕੀਮ ਖੋਜ ਅਤੇ ਨਿਯਮ ਇੰਜਣ',
    hero_tagline: '🤝 ਸੁਤੰਤਰ ਲੋਕ ਭਲਾਈ ਪ੍ਰੋਜੈਕਟ',
    hero_heading: 'ਉਹ ਸਰਕਾਰੀ ਸਹਾਇਤਾ ਪ੍ਰਾਪਤ ਕਰੋ ਜਿਸਦੇ ਤੁਸੀਂ ਹੱਕਦਾਰ ਹੋ।',
    hero_subheadline: 'ਭਾਰਤੀ ਸਰਕਾਰੀ ਸਕੀਮਾਂ ਲਈ ਬਣਾਈ ਗਈ ਪਹਿਲੀ AI-ਅਧਾਰਿਤ ਪ੍ਰਣਾਲੀ।',
    verified_schemes: 'ਪ੍ਰਮਾਣਿਤ ਸਕੀਮਾਂ',
    active_rules: 'ਸਰਗਰਮ ਨਿਯਮ',
    vector_chunks: 'ਵੈਕਟਰ ਚੰਕਸ',
    step1_title: 'ਤੁਹਾਡੀ ਕਹਾਣੀ, ਤੁਹਾਡੇ ਸ਼ਬਦਾਂ ਵਿੱਚ।',
    step1_desc: 'ਪੰਜਾਬੀ ਵਿੱਚ ਬੋਲੋ ਜਾਂ ਲਿਖੋ। ਤੁਹਾਡੀ ਉਮਰ, ਰਾਜ, ਆਮਦਨ ਅਤੇ ਕਿੱਤਾ ਤੁਰੰਤ ਪਛਾਣਿਆ ਜਾਵੇਗਾ।',
    try_samples: 'ਨਮੂਨਾ ਨਾਗਰਿਕ ਚੁਣੋ:',
    bot_greeting_title: 'ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ ਸਹੀ ਸਕੀਮਾਂ ਲੱਭਣ ਵਿੱਚ ਮਦਦ ਕਰ ਸਕਦਾ ਹਾਂ।',
    bot_greeting_sub: 'ਆਪਣੀ ਉਮਰ, ਰਹਿਣ ਵਾਲਾ ਰਾਜ, ਆਮਦਨ ਅਤੇ ਕੰਮ ਬਾਰੇ ਦੱਸੋ।',
    input_placeholder: 'ਪੰਜਾਬੀ ਜਾਂ ਅੰਗਰੇਜ਼ੀ ਵਿੱਚ ਲਿਖੋ ਜਾਂ ਮਾਈਕ ਵਰਤੋ...',
    mic_label: 'ਬੋਲੋ',
    btn_extract: 'ਵੇਰਵੇ ਕੱਢੋ',
    btn_run_rules: '381 ਨਿਯਮ ਲਾਗੂ ਕਰੋ',
    clarification_title: '💡 ਸਹੀ ਜਾਣਕਾਰੀ ਲਈ ਵੇਰਵੇ ਪੂਰੇ ਕਰੋ:',
    step2_title: 'ਤੁਹਾਡੀ ਜ਼ਿੰਦਗੀ ਦੇ ਮੁਤਾਬਕ।',
    step2_desc: 'ਜਿਨ੍ਹਾਂ ਸਕੀਮਾਂ ਲਈ ਤੁਸੀਂ ਯੋਗ ਹੋ, ਉਹਨਾਂ ਦੀ ਸੂਚੀ ਵੇਖੋ।',
    cat_all: 'ਸਾਰੀਆਂ ਸਕੀਮਾਂ',
    cat_agri: 'ਖੇਤੀਬਾੜੀ ਅਤੇ ਪੇਂਡੂ',
    cat_edu: 'ਸਿੱਖਿਆ',
    cat_sec: 'ਸਮਾਜਿਕ ਸੁਰੱਖਿਆ ਅਤੇ ਪੈਨਸ਼ਨ',
    cat_fin: 'ਵਿੱਤੀ ਅਤੇ ਬੀਮਾ',
    cat_health: 'ਸਿਹਤ',
    cat_women: 'ਮਹਿਲਾ ਅਤੇ ਬਾਲ',
    cat_emp: 'ਰੁਜ਼ਗਾਰ ਅਤੇ ਹੁਨਰ',
    sort_label: 'ਤਰਤੀਬ ਦਿਓ:',
    sort_score: 'ਵੱਧ ਮੇਲ %',
    sort_rules: 'ਵੱਧ ਨਿਯਮ ਪਾਸ',
    sort_name: 'ਸਕੀਮ ਨਾਮ (A–Z)',
    recs_empty_title: 'ਕੋਈ ਸਿਫਾਰਸ਼ ਨਹੀਂ',
    recs_empty_desc: 'ਨਤੀਜੇ ਦੇਖਣ ਲਈ ਵੇਰਵੇ ਲਿਖੋ।',
    recs_empty_btn: 'ਕਦਮ 1 ਤੇ ਜਾਓ',
    step3_title: 'ਸਕੀਮਾਂ ਦੀ ਤੁਲਨਾ',
    step3_desc: '5 ਸਕੀਮਾਂ ਦੀ ਆਪਸ ਵਿੱਚ ਤੁਲਨਾ ਕਰੋ।',
    compare_btn: 'ਤੁਲਨਾ ਕਰੋ',
    export_csv: 'CSV ਡਾਊਨਲੋਡ',
    print: 'ਪ੍ਰਿੰਟ',
    step4_title: 'ਸਰਕਾਰੀ ਦਸਤਾਵੇਜ਼ਾਂ ਤੋਂ ਪੁੱਛੋ।',
    step4_desc: 'ਸਕੀਮ ਸੰਬੰਧੀ ਕੋਈ ਵੀ ਸਵਾਲ ਪੁੱਛੋ।',
    target_doc_label: 'ਸਕੀਮ ਦਸਤਾਵੇਜ਼:',
    resp_lang_label: 'ਜਵਾਬ ਦੀ ਭਾਸ਼ਾ:',
    quick_questions_label: 'ਤੁਰੰਤ ਸਵਾਲ:',
    qq_benefit: 'ਲਾਭ ਅਤੇ ਰਕਮ ਕਿੰਨੀ ਹੈ?',
    qq_docs: 'ਕਿਹੜੇ ਦਸਤਾਵੇਜ਼ ਚਾਹੀਦੇ ਹਨ?',
    qq_apply: 'ਅਰਜ਼ੀ ਕਿਵੇਂ ਦੇਣੀ ਹੈ?',
    qq_spacecraft: '🛡️ ਪੁਲਾੜ ਵਾਹਨ ਲਾਇਸੈਂਸ (ਜਾਂਚ)',
    qa_placeholder: 'ਸਕੀਮ ਬਾਰੇ ਕੋਈ ਵੀ ਸਵਾਲ ਲਿਖੋ...',
    qa_btn: 'ਪੁੱਛੋ',
    qa_btn_searching: 'ਖੋਜ ਜਾਰੀ ਹੈ...',
    qa_official_answer: 'ਸਰਕਾਰੀ ਜਵਾਬ:',
    citations_header: 'ਸਰਕਾਰੀ ਸਰੋਤ',
    raw_json_header: 'JSON ਦ੍ਰਿਸ਼'
  },
  kn: {
    brand_sub: 'ಸರ್ಕಾರಿ ಯೋಜನೆ ಶೋಧ ಮತ್ತು ನಿಯಮ ಇಂಜಿನ್',
    hero_tagline: '🤝 ಸ್ವತಂತ್ರ ಜನಕಲ್ಯಾಣ ಯೋಜನೆ',
    hero_heading: 'ನೀವು ಅರ್ಹತೆ ಹೊಂದಿರುವ ಸರ್ಕಾರಿ ಸಹಾಯವನ್ನು ಕಂಡುಕೊಳ್ಳಿ.',
    hero_subheadline: 'ಭಾರತೀಯ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳ ಆಧಾರದ ಮೇಲೆ ನಿಮ್ಮ ಜೀವನಕ್ಕಾಗಿ ನಿರ್ಮಿಸಲಾದ ಮೊದಲ AI ವ್ಯವಸ್ಥೆ.',
    verified_schemes: 'ಪರಿಶೀಲಿಸಿದ ಯೋಜನೆಗಳು',
    active_rules: 'ಸಕ್ರಿಯ ನಿಯಮಗಳು',
    vector_chunks: 'ವೆಕ್ಟರ್ ತುಣುಕುಗಳು',
    step1_title: 'ನಿಮ್ಮ ಕಥೆ, ನಿಮ್ಮದೇ ಮಾತುಗಳಲ್ಲಿ.',
    step1_desc: 'ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡಿ ಅಥವಾ ಬರೆಯಿರಿ. ವಯಸ್ಸು, ರಾಜ್ಯ, ಆದಾಯ ಮತ್ತು ಉದ್ಯೋಗವನ್ನು ತಕ್ಷಣ ಗುರುತಿಸಲಾಗುತ್ತದೆ.',
    try_samples: 'ಮಾದರಿ ನಾಗರಿಕರನ್ನು ಆಯ್ಕೆಮಾಡಿ:',
    bot_greeting_title: 'ನಮಸ್ಕಾರ, ಸೂಕ್ತ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲು ನಾನು ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.',
    bot_greeting_sub: 'ನಿಮ್ಮ ವಯಸ್ಸು, ರಾಜ್ಯ, ಕುಟುಂಬದ ವಾರ್ಷಿಕ ಆದಾಯ ಮತ್ತು ಉದ್ಯೋಗದ ಬಗ್ಗೆ ತಿಳಿಸಿ.',
    input_placeholder: 'ಕನ್ನಡದಲ್ಲಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಬರೆಯಿರಿ ಅಥವಾ ಮೈಕ್ ಬಳಸಿ...',
    mic_label: 'ಮಾತನಾಡಿ',
    btn_extract: 'ಪ್ರೊಫೈಲ್ ಪಡೆಯಿರಿ',
    btn_run_rules: '381 ನಿಯಮಗಳನ್ನು ಪರೀಕ್ಷಿಸಿ',
    clarification_title: '💡 ಸಂಪೂರ್ಣ ನಿಖರತೆಗಾಗಿ ವಿವರಗಳನ್ನು ಪೂರ್ಣಗೊಳಿಸಿ:',
    step2_title: 'ನಿಮ್ಮ ಅಗತ್ಯಕ್ಕೆ ತಕ್ಕಂತೆ.',
    step2_desc: 'ನೀವು ಅರ್ಹರಾಗಿರುವ ಯೋಜನೆಗಳ ಪಟ್ಟಿ.',
    cat_all: 'ಎಲ್ಲಾ ಯೋಜನೆಗಳು',
    cat_agri: 'ಕೃಷಿ ಮತ್ತು ಗ್ರಾಮೀಣ',
    cat_edu: 'ಶಿಕ್ಷಣ',
    cat_sec: 'ಸಾಮಾಜಿಕ ಭದ್ರತೆ ಮತ್ತು ಪಿಂಚಣಿ',
    cat_fin: 'ಹಣಕಾಸು ಮತ್ತು ವಿಮೆ',
    cat_health: 'ಆರೋಗ್ಯ',
    cat_women: 'ಮಹಿಳಾ ಮತ್ತು ಮಕ್ಕಳ',
    cat_emp: 'ಉದ್ಯೋಗ ಮತ್ತು ಕೌಶಲ್ಯ',
    sort_label: 'ವಿಂಗಡಿಸಿ:',
    sort_score: 'ಹೆಚ್ಚಿನ ಹೊಂದಾಣಿಕೆ %',
    sort_rules: 'ಹೆಚ್ಚು ನಿಯಮಗಳು ಪಾಸಾದವು',
    sort_name: 'ಯೋಜನೆಯ ಹೆಸರು (A–Z)',
    recs_empty_title: 'ಯಾವುದೇ ಶಿಫಾರಸುಗಳಿಲ್ಲ',
    recs_empty_desc: 'ಫಲಿತಾಂಶಗಳನ್ನು ನೋಡಲು ವಿವರಗಳನ್ನು ಬರೆಯಿರಿ.',
    recs_empty_btn: 'ಹಂತ 1ಕ್ಕೆ ಹೋಗಿ',
    step3_title: 'ಯೋಜನೆಗಳ ಹೋಲಿಕೆ ಕೋಷ್ಟಕ',
    step3_desc: '5 ಯೋಜನೆಗಳನ್ನು ಪರಸ್ಪರ ಹೋಲಿಕೆ ಮಾಡಿ.',
    compare_btn: 'ಹೋಲಿಕೆ ಮಾಡಿ',
    export_csv: 'CSV ರಫ್ತು',
    print: 'ಮುದ್ರಿಸಿ',
    step4_title: 'ಯೋಜನೆಯ ದಾಖಲೆಗಳನ್ನು ಕೇಳಿ.',
    step4_desc: 'ಯೋಜನೆಯ ಬಗ್ಗೆ ಯಾವುದೇ ಪ್ರಶ್ನೆಗಳನ್ನು ಕೇಳಿ.',
    target_doc_label: 'ಯೋಜನೆಯ ದಾಖಲೆ:',
    resp_lang_label: 'ಉತ್ತರದ ಭಾಷೆ:',
    quick_questions_label: 'ತ್ವರಿತ ಪ್ರಶ್ನೆಗಳು:',
    qq_benefit: 'ಯೋಜನೆಯ ಪ್ರಯೋಜನ ಮೊತ್ತ ಎಷ್ಟು?',
    qq_docs: 'ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?',
    qq_apply: 'ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು ಹೇಗೆ?',
    qq_spacecraft: '🛡️ ಬಾಹ್ಯಾಕಾಶ ಪರವಾನಗಿ (ಪರೀಕ್ಷೆ)',
    qa_placeholder: 'ಯೋಜನೆಯ ಬಗ್ಗೆ ಪ್ರಶ್ನೆ ಕೇಳಿ...',
    qa_btn: 'ಕೇಳಿ',
    qa_btn_searching: 'ಹುಡುಕಲಾಗುತ್ತಿದೆ...',
    qa_official_answer: 'ಅಧಿಕೃತ ಉತ್ತರ:',
    citations_header: 'ಅಧಿಕೃತ ಉಲ್ಲೇಖಗಳು',
    raw_json_header: 'JSON ವೀಕ್ಷಣೆ'
  },
  ml: {
    brand_sub: 'സർക്കാർ പദ്ധതി കണ്ടെത്തൽ & റൂൾ എഞ്ചിൻ',
    hero_tagline: '🤝 സ്വതന്ത്ര ജനക്ഷേമ പദ്ധതി',
    hero_heading: 'നിങ്ങൾക്ക് അർഹമായ സർക്കാർ ആനുകൂല്യങ്ങൾ കണ്ടെത്തുക.',
    hero_subheadline: 'ഇന്ത്യൻ സർക്കാർ പദ്ധതികളെ അടിസ്ഥാനമാക്കി തയ്യാറാക്കിയ പ്രഥമ AI സിസ്റ്റം.',
    verified_schemes: 'സ്ഥിരീകരിച്ച പദ്ധതികൾ',
    active_rules: 'സജീവ നിയമങ്ങൾ',
    vector_chunks: 'വെക്റ്റർ ഭാഗങ്ങൾ',
    step1_title: 'നിങ്ങളുടെ വിവരങ്ങൾ, നിങ്ങളുടെ ഭാഷയിൽ.',
    step1_desc: 'മലയാളത്തിലോ മറ്റ് ഭാഷകളിലോ സംസാരിക്കുക അല്ലെങ്കിൽ ടൈപ്പ് ചെയ്യുക.',
    try_samples: 'മാതൃകാ വ്യക്തികൾ:',
    bot_greeting_title: 'നമസ്കാരം, അനുയോജ്യമായ പദ്ധതികൾ കണ്ടെത്താൻ ഞാൻ സഹായിക്കാം.',
    bot_greeting_sub: 'നിങ്ങളുടെ പ്രായം, സംസ്ഥാനം, വാർഷിക വരുമാനം, ജോലി എന്നിവ വ്യക്തമാക്കുക.',
    input_placeholder: 'മലയാളത്തിലോ ഇംഗ്ലീഷിലോ എഴുതുക അല്ലെങ്കിൽ സംസാരിക്കുക...',
    mic_label: 'സംസാരിക്കൂ',
    btn_extract: 'വിവരങ്ങൾ എടുക്കുക',
    btn_run_rules: '381 നിയമങ്ങൾ പരിശോധിക്കുക',
    clarification_title: '💡 കൃത്യതയ്ക്കായി വിവരങ്ങൾ പൂർത്തിയാക്കുക:',
    step2_title: 'നിങ്ങളുടെ ജീവിതത്തിനനുയോജ്യമായവ.',
    step2_desc: 'നിങ്ങൾക്ക് അർഹതയുള്ള പദ്ധതികളുടെ കൃത്യമായ വിവരങ്ങൾ.',
    cat_all: 'എല്ലാ പദ്ധതികളും',
    cat_agri: 'കൃഷിയും ഗ്രാമീണവും',
    cat_edu: 'വിദ്യാഭ്യാസം',
    cat_sec: 'സാമൂഹിക സുരക്ഷ & പെൻഷൻ',
    cat_fin: 'സാമ്പത്തിക & ഇൻഷുറൻസ്',
    cat_health: 'ആരോഗ്യം',
    cat_women: 'വനിത & ശിശുക്ഷേമം',
    cat_emp: 'തൊഴിൽ & നൈപുണ്യം',
    sort_label: 'ക്രമീകരിക്കുക:',
    sort_score: 'ഏറ്റവും കൂടുതൽ പൊരുത്തം %',
    sort_rules: 'കൂടുതൽ നിയമങ്ങൾ പാസായത്',
    sort_name: 'പദ്ധതിയുടെ പേര് (A–Z)',
    recs_empty_title: 'ശുപാർശകൾ ലഭ്യമല്ല',
    recs_empty_desc: 'ഫലങ്ങൾ കാണാൻ വിവരങ്ങൾ നൽകുക.',
    recs_empty_btn: 'ഘട്ടം 1 ലേക്ക് പോകുക',
    step3_title: 'പദ്ധതി താരതമ്യ പട്ടിക',
    step3_desc: '5 പദ്ധതികൾ വരെ ഒരുമിച്ച് താരതമ്യം ചെയ്യുക.',
    compare_btn: 'താരതമ്യം ചെയ്യുക',
    export_csv: 'CSV ഡൗൺലോഡ്',
    print: 'പ്രിന്റ്',
    step4_title: 'പദ്ധതി രേഖകളോട് ചോദിക്കുക.',
    step4_desc: 'ഔദ്യോഗിക ഉത്തരങ്ങൾക്കായി ചോദ്യങ്ങൾ ചോദിക്കുക.',
    target_doc_label: 'പദ്ധതി രേഖ:',
    resp_lang_label: 'മറുപടി ഭാഷ:',
    quick_questions_label: 'വേഗത്തിലുള്ള ചോദ്യങ്ങൾ:',
    qq_benefit: 'ആനുകൂല്യ തുക എത്രയാണ്?',
    qq_docs: 'ആവശ്യമായ രേഖകൾ ഏതെല്ലാം?',
    qq_apply: 'എങ്ങനെ അപേക്ഷിക്കാം?',
    qq_spacecraft: '🛡️ ബഹിരാകാശ ലൈസൻസ് (ടെസ്റ്റ്)',
    qa_placeholder: 'പദ്ധതിയെക്കുറിച്ച് ചോദ്യം ചോദിക്കുക...',
    qa_btn: 'ചോദിക്കുക',
    qa_btn_searching: 'തിരയുന്നു...',
    qa_official_answer: 'ഔദ്യോഗിക മറുപടി:',
    citations_header: 'ഔദ്യോഗിക അവലംബങ്ങൾ',
    raw_json_header: 'JSON വ്യൂ'
  },
  or: {
    brand_sub: 'ସରକାରୀ ଯୋଜନା ଅନୁସନ୍ଧାନ ଓ ନିୟମ ଇଞ୍ଜିନ୍',
    hero_tagline: '🤝 ସ୍ୱତନ୍ତ୍ର ଜନକଲ୍ୟାଣ ପ୍ରକଳ୍ପ',
    hero_heading: 'ଆପଣଙ୍କ ପ୍ରାପ୍ୟ ସରକାରୀ ସହାୟତା ଖୋଜନ୍ତୁ।',
    hero_subheadline: 'ଭାରତୀୟ ସରକାରୀ ଯୋଜନା ଉପରେ ଆଧାରିତ ପ୍ରଥମ AI ପ୍ରଣାଳୀ।',
    verified_schemes: 'ଯାଞ୍ଚ ହୋଇଥିବା ଯୋଜନା',
    active_rules: 'ସକ୍ରିୟ ନିୟମ',
    vector_chunks: 'ଭେକ୍ଟର ଅଂଶ',
    step1_title: 'ଆପଣଙ୍କ କଥା, ଆପଣଙ୍କ ଭାଷାରେ।',
    step1_desc: 'ଓଡ଼ିଆରେ କୁହନ୍ତୁ ବା ଲେଖନ୍ତୁ। ଆପଣଙ୍କ ବୟସ, ରାଜ୍ୟ, ଆୟ ତୁରନ୍ତ ଚିହ୍ନଟ ହେବ।',
    try_samples: 'ନମୁନା ନାଗରିକ ବାଛନ୍ତୁ:',
    bot_greeting_title: 'ନମସ୍କାର, ଉପଯୁକ୍ତ ଯୋଜନା ଖୋଜିବାରେ ମୁଁ ସାହାଯ୍ୟ କରିବି।',
    bot_greeting_sub: 'ଆପଣଙ୍କ ବୟସ, ରାଜ୍ୟ, ବାର୍ଷିକ ଆୟ ଏବଂ ବୃତ୍ତି ବିଷୟରେ ଜଣାନ୍ତୁ।',
    input_placeholder: 'ଓଡ଼ିଆରେ ବା ଇଂରାଜୀରେ ଲେଖନ୍ତୁ କିମ୍ବା ମାଇକ୍ ବ୍ୟବହାର କରନ୍ତୁ...',
    mic_label: 'କୁହନ୍ତୁ',
    btn_extract: 'ବିବରଣୀ ବାହାର କରନ୍ତୁ',
    btn_run_rules: '୩୮୧ଟି ନିୟମ ଯାଞ୍ଚ କରନ୍ତୁ',
    clarification_title: '💡 ସଠିକ୍ ଯାଞ୍ଚ ପାଇଁ ବିବରଣୀ ପୂରଣ କରନ୍ତୁ:',
    step2_title: 'ଆପଣଙ୍କ ଜୀବନ ଅନୁସାରେ ପ୍ରସ୍ତୁତ।',
    step2_desc: 'ଆପଣ ଯୋଗ୍ୟ ଥିବା ଯୋଜନାଗୁଡ଼ିକର ତାଲିକା।',
    cat_all: 'ସମସ୍ତ ଯୋଜନା',
    cat_agri: 'କୃଷି ଓ ଗ୍ରାମୀଣ',
    cat_edu: 'ଶିକ୍ଷା',
    cat_sec: 'ସାମାଜିକ ସୁରକ୍ଷା ଓ ପେନସନ',
    cat_fin: 'ଆର୍ଥିକ ଓ ବୀମା',
    cat_health: 'ସ୍ୱାସ୍ଥ୍ୟ',
    cat_women: 'ମହିଳା ଓ ଶିଶୁ',
    cat_emp: 'ନିଯୁକ୍ତି ଓ ଦକ୍ଷତା',
    sort_label: 'କ୍ରମାନ୍ୱୟ:',
    sort_score: 'ସର୍ବାଧିକ ମେଳ %',
    sort_rules: 'ଅଧିକ ନିୟମ ପାସ୍',
    sort_name: 'ଯୋଜନା ନାମ (A–Z)',
    recs_empty_title: 'କୌଣସି ସୁପାରିଶ ନାହିଁ',
    recs_empty_desc: 'ଫଳାଫଳ ଦେଖିବାକୁ ବିବରଣୀ ଲେଖନ୍ତୁ।',
    recs_empty_btn: 'ପଦକ୍ଷେପ ୧ କୁ ଯାଆନ୍ତୁ',
    step3_title: 'ଯୋଜନା ତୁଳନାତ୍ମକ ତାଲିକା',
    step3_desc: '୫ଟି ଯୋଜନାର ପାରସ୍ପରିକ ତୁଳନା କରନ୍ତୁ।',
    compare_btn: 'ତୁଳନା କରନ୍ତୁ',
    export_csv: 'CSV ଡାଉନଲୋଡ୍',
    print: 'ପ୍ରିଣ୍ଟ୍',
    step4_title: 'ସରକାରୀ ଦସ୍ତାବିଜରୁ ପଚାରନ୍ତୁ।',
    step4_desc: 'ଯୋଜନା ସମ୍ପର୍କରେ କୌଣସି ପ୍ରଶ୍ନ ପଚାରନ୍ତୁ।',
    target_doc_label: 'ଯୋଜନା ଦଲିଲ:',
    resp_lang_label: 'ଉତ୍ତରର ଭାଷା:',
    quick_questions_label: 'ତୁରନ୍ତ ପ୍ରଶ୍ନ:',
    qq_benefit: 'ସହାୟତା ରାଶି କେତେ?',
    qq_docs: 'କେଉଁ କାଗଜପତ୍ର ଦରକାର?',
    qq_apply: 'କିପରି ଆବେଦନ କରିବେ?',
    qq_spacecraft: '🛡️ ମହାକାଶଯାନ ଲାଇସେନ୍ସ (ପରୀକ୍ଷା)',
    qa_placeholder: 'ଯୋଜନା ବିଷୟରେ ପ୍ରଶ୍ନ ପଚାରନ୍ତୁ...',
    qa_btn: 'ପଚାରନ୍ତୁ',
    qa_btn_searching: 'ସନ୍ଧାନ ଚାଲିଛି...',
    qa_official_answer: 'ସରକାରୀ ଉତ୍ତର:',
    citations_header: 'ସରକାରୀ ତଥ୍ୟସୂତ୍ର',
    raw_json_header: 'JSON ଦୃଶ୍ୟ'
  }
};

// ── 1. Browser Language Auto-Detection ─────────────────────────────────────────
function detectBrowserLanguage() {
  try {
    const raw = (navigator.languages && navigator.languages.length)
      ? navigator.languages[0]
      : (navigator.language || 'en');
    
    const prefix = raw.toLowerCase().split('-')[0];
    const mapping = {
      hi: 'hi',
      bn: 'bn',
      ta: 'ta',
      te: 'te',
      mr: 'mr',
      gu: 'gu',
      pa: 'pa',
      kn: 'kn',
      ml: 'ml',
      or: 'or',
      ur: 'hi',
      en: 'en'
    };
    return mapping[prefix] || 'en';
  } catch (err) {
    return 'en';
  }
}

// ── Strict Single-Language Dictionary for Jan Seva UI ────────────────────────
const JAN_SEVA_LABELS = {
  en: {
    mode_badge: '🙏 Citizen Simple Mode',
    step_1: 'Step 1',
    step_2: 'Step 2',
    step_3: 'Step 3',
    sahayak_1: 'Tell us about yourself',
    sahayak_2: 'See schemes you qualify for',
    sahayak_3: 'Apply on the official portal',
    personas: {
      farmer: { title: 'UP Small Farmer', meta: '(35y, ₹90k, 2 acres)' },
      student: { title: 'TN Student', meta: '(20y, ₹80k, female college student)' },
      artisan: { title: 'Bengal Artisan', meta: '(42y, ₹60k)' },
      rural_woman: { title: 'Maharashtra Rural Woman', meta: '(28y, ₹45k)' }
    },
    understood_title: '✔️ What we understood:',
    voice_listening_status: 'Listening... Speak naturally in your language. Click mic again when finished.',
    know_schemes: 'Know Your Schemes',
    understanding_progress: 'Understanding your details...',
    searching_progress: 'Finding schemes for you...',
    know_more: 'Know More',
    compare: 'Compare',
    compare_selected_btn: 'Compare Selected Schemes',
    selected_word: 'selected',
    clear_btn: 'Clear',
    select_min_2: 'Select at least 2 schemes',
    preparing_compare: 'Preparing comparison...',
    elig_tags: {
      eligible: '✅ Eligible',
      likely: '✅ Likely Eligible',
      incomplete: '📝 More Details Needed',
      ineligible: '❌ Not Eligible'
    },
    per_year: '/ year',
    per_month: '/ month',
    one_time: 'one-time',
    yrs_unit: 'yrs',
    owns_land: 'Owns land',
    no_land: 'No land',
    household_unit: 'household',
    modal_benefits: '💰 Benefits',
    modal_elig: '✅ Eligibility Check',
    modal_docs: '📄 Documents Required',
    modal_how: '📝 How to Apply',
    modal_qa: '💬 Ask about this scheme',
    modal_sources: 'Official sources',
    guardrail_heading: 'Not found in official documents',
    apply_now: 'Apply Now',
    apply_disclaimer: 'This will redirect you to the official government portal',
    no_portal_disclaimer: 'No online application link available — please visit your nearest CSC or department office.',
    central_govt: '🏛️ Central Government',
    state_govt: '🏛️ State Government',
    online_mode: '🌐 Online application',
    offline_mode: '🏢 Offline / at office',
    crit_met: '✅ Met',
    crit_not_met: '❌ Not met',
    crit_missing: '❓ Not provided',
    crit_verify: '🔎 Verify at office',
    th_status: 'Status',
    th_criterion: 'Criterion',
    th_required: 'Required',
    th_value: 'Your value',
    hide_ineligible: 'Hide schemes you may not qualify for',
    show_ineligible_prefix: 'Show other schemes you may not qualify for',
    footer_disclaimer: 'Disclaimer: This is an open-source citizen assistance tool and not an official government portal. Please cross-verify details with official ministry websites.'
  },
  hi: {
    mode_badge: '🙏 जन सेवा मोड',
    step_1: 'चरण 1',
    step_2: 'चरण 2',
    step_3: 'चरण 3',
    sahayak_1: 'अपने बारे में बताइए',
    sahayak_2: 'पात्र योजनाएं देखिए',
    sahayak_3: 'आधिकारिक पोर्टल पर आवेदन करें',
    personas: {
      farmer: { title: 'उ.प्र. छोटा किसान', meta: '(35 वर्ष, ₹90 हज़ार, 2 एकड़)' },
      student: { title: 'तमिलनाडु छात्रा', meta: '(20 वर्ष, ₹80 हज़ार, कॉलेज छात्रा)' },
      artisan: { title: 'बंगाल कारीगर', meta: '(42 वर्ष, ₹60 हज़ार)' },
      rural_woman: { title: 'महाराष्ट्र ग्रामीण महिला', meta: '(28 वर्ष, ₹45 हज़ार)' }
    },
    understood_title: '✔️ हमने समझा:',
    voice_listening_status: 'सुन रहे हैं... अपनी भाषा में स्वाभाविक रूप से बोलें। समाप्त होने पर माइक फिर दबाएं।',
    know_schemes: 'जानें अपनी योजनाएं',
    understanding_progress: 'आपकी जानकारी समझ रहे हैं...',
    searching_progress: 'आपके लिए योजनाएं खोज रहे हैं...',
    know_more: 'विस्तार से जानें',
    compare: 'तुलना करें',
    compare_selected_btn: 'चयनित योजनाओं की तुलना करें',
    selected_word: 'चुनी गईं',
    clear_btn: 'हटाएं',
    select_min_2: 'कम से कम 2 योजनाएं चुनें',
    preparing_compare: 'तुलना तैयार हो रही है...',
    elig_tags: {
      eligible: '✅ आप पात्र हैं',
      likely: '✅ संभवतः पात्र',
      incomplete: '📝 और जानकारी चाहिए',
      ineligible: '❌ पात्र नहीं'
    },
    per_year: '/ वर्ष',
    per_month: '/ माह',
    one_time: 'एकमुश्त',
    yrs_unit: 'वर्ष',
    owns_land: 'ज़मीन है',
    no_land: 'ज़मीन नहीं',
    household_unit: 'परिवार',
    modal_benefits: '💰 लाभ',
    modal_elig: '✅ पात्रता जांच',
    modal_docs: '📄 ज़रूरी दस्तावेज़',
    modal_how: '📝 आवेदन कैसे करें',
    modal_qa: '💬 इस योजना के बारे में पूछें',
    modal_sources: 'आधिकारिक स्रोत',
    guardrail_heading: 'जानकारी आधिकारिक दस्तावेज़ों में नहीं मिली',
    apply_now: 'अब आवेदन करें',
    apply_disclaimer: 'यह आपको आधिकारिक सरकारी पोर्टल पर रीडायरेक्ट करेगा',
    no_portal_disclaimer: 'ऑनलाइन आवेदन लिंक उपलब्ध नहीं है। कृपया नज़दीकी CSC केंद्र या विभाग कार्यालय जाएं।',
    central_govt: '🏛️ भारत सरकार',
    state_govt: '🏛️ राज्य सरकार',
    online_mode: '🌐 ऑनलाइन आवेदन',
    offline_mode: '🏢 ऑफ़लाइन / कार्यालय में आवेदन',
    crit_met: '✅ पूरा',
    crit_not_met: '❌ पूरा नहीं',
    crit_missing: '❓ जानकारी नहीं दी',
    crit_verify: '🔎 कार्यालय में जांचें',
    th_status: 'स्थिति',
    th_criterion: 'शर्त',
    th_required: 'ज़रूरी',
    th_value: 'आपकी जानकारी',
    hide_ineligible: 'अपात्र योजनाएं छिपाएं',
    show_ineligible_prefix: 'अन्य योजनाएं देखें जिनके लिए आप पात्र नहीं हो सकते',
    footer_disclaimer: 'अस्वीकरण: यह एक स्वतंत्र नागरिक सहायता उपकरण है, आधिकारिक सरकारी पोर्टल नहीं। कृपया मंत्रालय की वेबसाइट से विवरण सत्यापित करें।'
  },
  hinglish: {
    mode_badge: '🙏 Jan Seva Mode',
    step_1: 'Step 1',
    step_2: 'Step 2',
    step_3: 'Step 3',
    sahayak_1: 'Apne baare me batayein',
    sahayak_2: 'Eligible schemes dekhein',
    sahayak_3: 'Official portal par apply karein',
    personas: {
      farmer: { title: 'UP Small Farmer', meta: '(35 saal, ₹90k, 2 acre)' },
      student: { title: 'TN Student', meta: '(20 saal, ₹80k, college student)' },
      artisan: { title: 'Bengal Artisan', meta: '(42 saal, ₹60k)' },
      rural_woman: { title: 'Maharashtra Rural Woman', meta: '(28 saal, ₹45k)' }
    },
    understood_title: '✔️ Humne samjha:',
    voice_listening_status: 'Sun rahe hain... Apni language me bolein. Khatam hone par mic phir click karein.',
    know_schemes: 'Jaanein Apni Yojanayein',
    understanding_progress: 'Aapki details samajh rahe hain...',
    searching_progress: 'Aapke liye schemes dhoondh rahe hain...',
    know_more: 'Vistaar Se Jaanein',
    compare: 'Compare Karein',
    compare_selected_btn: 'Selected Schemes Compare Karein',
    selected_word: 'selected',
    clear_btn: 'Clear',
    select_min_2: 'Kam se kam 2 schemes chunein',
    preparing_compare: 'Comparison taiyaar ho raha hai...',
    elig_tags: {
      eligible: '✅ Aap Eligible Hain',
      likely: '✅ Shayad Eligible',
      incomplete: '📝 Aur Details Chahiye',
      ineligible: '❌ Eligible Nahi'
    },
    per_year: '/ saal',
    per_month: '/ mahina',
    one_time: 'ek baar',
    yrs_unit: 'saal',
    owns_land: 'Zamin hai',
    no_land: 'Zamin nahi',
    household_unit: 'family',
    modal_benefits: '💰 Benefits',
    modal_elig: '✅ Eligibility Check',
    modal_docs: '📄 Zaroori Documents',
    modal_how: '📝 Kaise Apply Karein',
    modal_qa: '💬 Is scheme ke baare me puchein',
    modal_sources: 'Official sources',
    guardrail_heading: 'Official documents me jankari nahi mili',
    apply_now: 'Abhi Apply Karein',
    apply_disclaimer: 'Yeh aapko official government portal par redirect karega',
    no_portal_disclaimer: 'Online link uplabdh nahi hai — kripya nazdeeki CSC center jayein.',
    central_govt: '🏛️ Central Government',
    state_govt: '🏛️ State Government',
    online_mode: '🌐 Online Application',
    offline_mode: '🏢 Offline / Office Application',
    crit_met: '✅ Poora',
    crit_not_met: '❌ Poora Nahi',
    crit_missing: '❓ Details Nahi Di',
    crit_verify: '🔎 Office Me Check Karein',
    th_status: 'Status',
    th_criterion: 'Rule',
    th_required: 'Zaroori',
    th_value: 'Aapki Value',
    hide_ineligible: 'Ineligible schemes chhupayein',
    show_ineligible_prefix: 'Baaki schemes dekhein',
    footer_disclaimer: 'Disclaimer: Yeh ek open-source citizen helper tool hai, official government portal nahi.'
  },
  ta: {
    mode_badge: '🙏 மக்கள் சேவை முறை',
    step_1: 'படி 1',
    step_2: 'படி 2',
    step_3: 'படி 3',
    sahayak_1: 'உங்களைப் பற்றி கூறுங்கள்',
    sahayak_2: 'தகுதியான திட்டங்களைப் பாருங்கள்',
    sahayak_3: 'அதிகாரப்பூர்வ தளத்தில் விண்ணப்பிக்கவும்',
    personas: {
      farmer: { title: 'உ.பி. சிறு விவசாயி', meta: '(35 வயது, ₹90k, 2 ஏக்கர்)' },
      student: { title: 'தமிழ்நாடு மாணவி', meta: '(20 வயது, ₹80k, கல்லூரி மாணவி)' },
      artisan: { title: 'வங்காள கைவினைஞர்', meta: '(42 வயது, ₹60k)' },
      rural_woman: { title: 'மகாராஷ்டிரா கிராமப்புற महिला', meta: '(28 வயது, ₹45k)' }
    },
    understood_title: '✔️ நாங்கள் புரிந்துகொண்டது:',
    voice_listening_status: 'கேட்கிறது... உங்கள் மொழியில் இயல்பாகப் பேசுங்கள்.',
    know_schemes: 'உங்கள் திட்டங்களை அறிக',
    understanding_progress: 'உங்கள் விவரங்களை ஆய்வு செய்கிறது...',
    searching_progress: 'உங்களுக்கான திட்டங்களைத் தேடுகிறது...',
    know_more: 'மேலும் அறிக',
    compare: 'ஒப்பிடுக',
    compare_selected_btn: 'தேர்ந்தெடுத்த திட்டங்களை ஒப்பிடுக',
    selected_word: 'தேர்ந்தெடுக்கப்பட்டது',
    clear_btn: 'அழி',
    select_min_2: 'குறைந்தது 2 திட்டங்களைத் தேர்ந்தெடுக்கவும்',
    preparing_compare: 'ஒப்பீடு தயாராகிறது...',
    elig_tags: {
      eligible: '✅ தகுதியுடையவர்',
      likely: '✅ தகுதி இருக்கலாம்',
      incomplete: '📝 கூடுதல் தகவல் தேவை',
      ineligible: '❌ தகுதியில்லை'
    },
    per_year: '/ ஆண்டு',
    per_month: '/ மாதம்',
    one_time: 'ஒருமுறை',
    yrs_unit: 'வயது',
    owns_land: 'நிலம் உள்ளது',
    no_land: 'நிலம் இல்லை',
    household_unit: 'குடும்பம்',
    modal_benefits: '💰 நன்மைகள்',
    modal_elig: '✅ தகுதி சரிபார்ப்பு',
    modal_docs: '📄 தேவையான ஆவணங்கள்',
    modal_how: '📝 விண்ணப்பிப்பது எப்படி',
    modal_qa: '💬 இந்தத் திட்டம் பற்றி கேளுங்கள்',
    modal_sources: 'அதிகாரப்பூர்வ ஆதாரங்கள்',
    guardrail_heading: 'அதிகாரப்பூர்வ ஆவணங்களில் தகவல் இல்லை',
    apply_now: 'இப்போதே விண்ணப்பிக்கவும்',
    apply_disclaimer: 'இது உங்களை அதிகாரப்பூர்வ அரசு இணையதளத்திற்கு அழைத்துச் செல்லும்',
    no_portal_disclaimer: 'ஆன்லைன் இணைப்பு இல்லை — அருகிலுள்ள இ-சேவை மையத்தை அணுகவும்.',
    central_govt: '🏛️ மத்திய அரசு',
    state_govt: '🏛️ மாநில அரசு',
    online_mode: '🌐 ஆன்லைன் விண்ணப்பம்',
    offline_mode: '🏢 நேரில் விண்ணப்பம்',
    crit_met: '✅ பூர்த்தி',
    crit_not_met: '❌ பூர்த்தி இல்லை',
    crit_missing: '❓ தகவல் இல்லை',
    crit_verify: '🔎 அலுவலகத்தில் சரிபார்க்கவும்',
    th_status: 'நிலை',
    th_criterion: 'விதி',
    th_required: 'தேவை',
    th_value: 'உங்கள் விவரம்',
    hide_ineligible: 'தகுதியற்ற திட்டங்களை மறை',
    show_ineligible_prefix: 'மற்ற திட்டங்களைக் காண்க',
    footer_disclaimer: 'பொறுப்புத்துறப்பு: இது குடிமக்கள் உதவிக்கான தளம், அதிகாரப்பூர்வ அரசு தளம் அல்ல.'
  },
  bn: {
    mode_badge: '🙏 জনসেবা মোড',
    step_1: 'ধাপ ১',
    step_2: 'ধাপ ২',
    step_3: 'ধাপ ৩',
    sahayak_1: 'নিজের সম্পর্কে বলুন',
    sahayak_2: 'যোগ্য প্রকল্পগুলি দেখুন',
    sahayak_3: 'সরকারি পোর্টালে আবেদন করুন',
    personas: {
      farmer: { title: 'উত্তরপ্রদেশের ক্ষুদ্র কৃষক', meta: '(৩৫ বছর, ₹৯০ হাজার, ২ একর)' },
      student: { title: 'তামিলনাড়ু ছাত্রী', meta: '(২০ বছর, ₹৮০ হাজার, কলেজ ছাত্রী)' },
      artisan: { title: 'বাংলার কারিগর', meta: '(৪২ বছর, ₹৬০ হাজার)' },
      rural_woman: { title: 'মহারাষ্ট্র গ্রামীণ মহিলা', meta: '(২৮ বছর, ₹৪৫ হাজার)' }
    },
    understood_title: '✔️ আমরা যা বুঝেছি:',
    voice_listening_status: 'শোনা হচ্ছে... আপনার ভাষায় বলুন।',
    know_schemes: 'আপনার প্রকল্পগুলি জানুন',
    understanding_progress: 'আপনার তথ্য বিশ্লেষণ করা হচ্ছে...',
    searching_progress: 'আপনার জন্য প্রকল্প খোঁজা হচ্ছে...',
    know_more: 'বিস্তারিত জানুন',
    compare: 'তুলনা করুন',
    compare_selected_btn: 'নির্বাচিত প্রকল্পের তুলনা করুন',
    selected_word: 'নির্বাচিত',
    clear_btn: 'মুছুন',
    select_min_2: 'কমপক্ষে ২টি প্রকল্প বেছে নিন',
    preparing_compare: 'তুলনা তৈরি হচ্ছে...',
    elig_tags: {
      eligible: '✅ আপনি যোগ্য',
      likely: '✅ সম্ভবত যোগ্য',
      incomplete: '📝 আরও তথ্য প্রয়োজন',
      ineligible: '❌ যোগ্য নন'
    },
    per_year: '/ বছর',
    per_month: '/ মাস',
    one_time: 'এককালীন',
    yrs_unit: 'বছর',
    owns_land: 'জমি আছে',
    no_land: 'জমি নেই',
    household_unit: 'পরিবার',
    modal_benefits: '💰 সুবিধা',
    modal_elig: '✅ যোগ্যতা যাচাই',
    modal_docs: '📄 প্রয়োজনীয় নথি',
    modal_how: '📝 কীভাবে আবেদন করবেন',
    modal_qa: '💬 এই প্রকল্প সম্পর্কে জিজ্ঞাসা করুন',
    modal_sources: 'সরকারি সূত্র',
    guardrail_heading: 'সরকারি নথিতে তথ্য পাওয়া যায়নি',
    apply_now: 'এখনই আবেদন করুন',
    apply_disclaimer: 'এটি আপনাকে সরকারি পোর্টালে নিয়ে যাবে',
    no_portal_disclaimer: 'অনলাইন লিঙ্ক নেই — নিকটস্থ CSC কেন্দ্রে যোগাযোগ করুন।',
    central_govt: '🏛️ কেন্দ্রীয় সরকার',
    state_govt: '🏛️ রাজ্য সরকার',
    online_mode: '🌐 অনলাইন আবেদন',
    offline_mode: '🏢 অফলাইন আবেদন',
    crit_met: '✅ পূরণ হয়েছে',
    crit_not_met: '❌ পূরণ হয়নি',
    crit_missing: '❓ তথ্য দেওয়া হয়নি',
    crit_verify: '🔎 অফিসে যাচাই করুন',
    th_status: 'অবস্থা',
    th_criterion: 'শর্ত',
    th_required: 'প্রয়োজন',
    th_value: 'আপনার তথ্য',
    hide_ineligible: 'অযোগ্য প্রকল্প লুকান',
    show_ineligible_prefix: 'অন্যান্য প্রকল্প দেখুন',
    footer_disclaimer: 'দাবিত্যাগ: এটি একটি নাগরিক সহায়তা টুল, কোনো সরকারি পোর্টাল নয়।'
  },
  te: {
    mode_badge: '🙏 जन సేవా మోడ్',
    step_1: 'దశ 1',
    step_2: 'దశ 2',
    step_3: 'దశ 3',
    sahayak_1: 'మీ గురించి చెప్పండి',
    sahayak_2: 'అర్హత గల పథకాలను చూడండి',
    sahayak_3: 'అధికారిక పోర్టల్‌లో దరఖాస్తు చేయండి',
    personas: {
      farmer: { title: 'యూపీ చిన్న రైతు', meta: '(35 ఏళ్లు, ₹90k, 2 ఎకరాలు)' },
      student: { title: 'తమిళనాడు విద్యార్థిని', meta: '(20 ఏళ్లు, ₹80k, కళాశాల విద్యార్థిని)' },
      artisan: { title: 'బెంగాల్ కళాకారుడు', meta: '(42 ఏళ్లు, ₹60k)' },
      rural_woman: { title: 'మహారాష్ట్ర గ్రామీణ మహిళ', meta: '(28 ఏళ్లు, ₹45k)' }
    },
    understood_title: '✔️ మేము అర్థం చేసుకున్నది:',
    voice_listening_status: 'వింటున్నాము... మీ భాషలో సహజంగా మాట్లాడండి.',
    know_schemes: 'మీ పథకాలను తెలుసుకోండి',
    understanding_progress: 'మీ వివరాలను పరిశీలిస్తున్నాము...',
    searching_progress: 'మీ కోసం పథకాలను వెతుకుతున్నాము...',
    know_more: 'వివరంగా తెలుసుకోండి',
    compare: 'పోల్చండి',
    compare_selected_btn: 'ఎంచుకున్న పథకాలను పోల్చండి',
    selected_word: 'ఎంచుకోబడ్డాయి',
    clear_btn: 'తొలగించు',
    select_min_2: 'కనీసం 2 పథకాలను ఎంచుకోండి',
    preparing_compare: 'పోలిక సిద్ధమవుతోంది...',
    elig_tags: {
      eligible: '✅ మీరు అర్హులు',
      likely: '✅ బహుశా అర్హులు',
      incomplete: '📝 మరిన్ని వివరాలు కావాలి',
      ineligible: '❌ అర్హులు కాదు'
    },
    per_year: '/ సంవత్సరం',
    per_month: '/ నెల',
    one_time: 'ఒకసారి',
    yrs_unit: 'ఏళ్లు',
    owns_land: 'భూమి ఉంది',
    no_land: 'భూమి లేదు',
    household_unit: 'కుటుంబం',
    modal_benefits: '💰 ప్రయోజనాలు',
    modal_elig: '✅ అర్హత తనిఖీ',
    modal_docs: '📄 అవసరమైన పత్రాలు',
    modal_how: '📝 ఎలా దరఖాస్తు చేయాలి',
    modal_qa: '💬 ఈ పథకం గురించి అడగండి',
    modal_sources: 'అధికారిక వనరులు',
    guardrail_heading: 'అధికారిక పత్రాలలో సమాచారం లేదు',
    apply_now: 'ఇప్పుడే దరఖాస్తు చేయండి',
    apply_disclaimer: 'ఇది మిమ్మల్ని అధికారిక ప్రభుత్వ పోర్టల్‌కు తీసుకెళ్తుంది',
    no_portal_disclaimer: 'ఆన్‌లైన్ లింక్ అందుబాటులో లేదు — సమీప సేవా కేంద్రాన్ని సంప్రదించండి.',
    central_govt: '🏛️ కేంద్ర ప్రభుత్వం',
    state_govt: '🏛️ రాష్ట్ర ప్రభుత్వం',
    online_mode: '🌐 ఆన్‌లైన్ దరఖాస్తు',
    offline_mode: '🏢 ఆఫ్‌లైన్ దరఖాస్తు',
    crit_met: '✅ పూర్తయింది',
    crit_not_met: '❌ పూర్తి కాలేదు',
    crit_missing: '❓ వివరాలు లేవు',
    crit_verify: '🔎 కార్యాలయంలో తనిఖీ చేయండి',
    th_status: 'స్థితి',
    th_criterion: 'నిబంధన',
    th_required: 'అవసరం',
    th_value: 'మీ వివరాలు',
    hide_ineligible: 'అర్హత లేని పథకాలను దాచండి',
    show_ineligible_prefix: 'ఇతర పథకాలను చూడండి',
    footer_disclaimer: 'గమనిక: ఇది పౌర సహాయక సాధనం మాత్రమే, అధికారిక ప్రభుత్వ పోర్టల్ కాదు.'
  },
  mr: {
    mode_badge: '🙏 जनसेवा मोड',
    step_1: 'पायरी १',
    step_2: 'पायरी २',
    step_3: 'पायरी ३',
    sahayak_1: 'तुमच्याबद्दल सांगा',
    sahayak_2: 'पात्र योजना पहा',
    sahayak_3: 'अधिकृत पोर्टलवर अर्ज करा',
    personas: {
      farmer: { title: 'उ.प्र. अल्पभूधारक शेतकरी', meta: '(३५ वर्षे, ₹९० हजार, २ एकर)' },
      student: { title: 'तामिळनाडू विद्यार्थिनी', meta: '(२० वर्षे, ₹८० हजार, महाविद्यालयीन)' },
      artisan: { title: 'बंगाल कारागीर', meta: '(४२ वर्षे, ₹६० हजार)' },
      rural_woman: { title: 'महाराष्ट्र ग्रामीण महिला', meta: '(२८ वर्षे, ₹४५ हजार)' }
    },
    understood_title: '✔️ आम्हाला समजलेली माहिती:',
    voice_listening_status: 'ऐकत आहोत... तुमच्या भाषेत बोला.',
    know_schemes: 'आपल्या योजना जाणून घ्या',
    understanding_progress: 'तुमची माहिती समजून घेत आहोत...',
    searching_progress: 'तुमच्यासाठी योजना शोधत आहोत...',
    know_more: 'सविस्तर जाणून घ्या',
    compare: 'तुलना करा',
    compare_selected_btn: 'निवडलेल्या योजनांची तुलना करा',
    selected_word: 'निवडल्या',
    clear_btn: 'काढा',
    select_min_2: 'किमान २ योजना निवडा',
    preparing_compare: 'तुलना तयार होत आहे...',
    elig_tags: {
      eligible: '✅ आपण पात्र आहात',
      likely: '✅ बहुधा पात्र',
      incomplete: '📝 अधिक माहिती हवी',
      ineligible: '❌ पात्र नाही'
    },
    per_year: '/ वर्ष',
    per_month: '/ महिना',
    one_time: 'एकदाच',
    yrs_unit: 'वर्षे',
    owns_land: 'जमीन आहे',
    no_land: 'जमीन नाही',
    household_unit: 'कुटुंब',
    modal_benefits: '💰 लाभ',
    modal_elig: '✅ पात्रता तपासणी',
    modal_docs: '📄 आवश्यक कागदपत्रे',
    modal_how: '📝 अर्ज कसा करावा',
    modal_qa: '💬 या योजनेबद्दल विचारा',
    modal_sources: 'अधिकृत स्रोत',
    guardrail_heading: 'अधिकृत कागदपत्रांमध्ये माहिती आढळली नाही',
    apply_now: 'आता अर्ज करा',
    apply_disclaimer: 'हे तुम्हाला अधिकृत सरकारी पोर्टलवर घेऊन जाईल',
    no_portal_disclaimer: 'ऑनलाईन लिंक उपलब्ध नाही — जवळच्या CSC केंद्राला भेट द्या.',
    central_govt: '🏛️ केंद्र सरकार',
    state_govt: '🏛️ राज्य सरकार',
    online_mode: '🌐 ऑनलाईन अर्ज',
    offline_mode: '🏢 ऑफलाईन अर्ज',
    crit_met: '✅ पूर्ण',
    crit_not_met: '❌ अपूर्ण',
    crit_missing: '❓ माहिती दिली नाही',
    crit_verify: '🔎 कार्यालयात तपासा',
    th_status: 'स्थिती',
    th_criterion: 'अट',
    th_required: 'आवश्यक',
    th_value: 'तुमची माहिती',
    hide_ineligible: 'अपात्र योजना लपवा',
    show_ineligible_prefix: 'इतर योजना पहा',
    footer_disclaimer: 'अस्वीकरण: हे नागरिक मदतीसाठीचे साधन आहे, अधिकृत सरकारी पोर्टल नाही.'
  },
  gu: {
    mode_badge: '🙏 જન સેવા મોડ',
    step_1: 'પગલું ૧',
    step_2: 'પગલું ૨',
    step_3: 'પગલું ૩',
    sahayak_1: 'તમારા વિશે જણાવો',
    sahayak_2: 'પાત્ર યોજનાઓ જુઓ',
    sahayak_3: 'સત્તાવાર પોર્ટલ પર અરજી કરો',
    personas: {
      farmer: { title: 'યુપી નાના ખેડૂત', meta: '(૩૫ વર્ષ, ₹૯૦k, ૨ એકર)' },
      student: { title: 'તમિલનાડુ વિદ્યાર્થિની', meta: '(૨૦ વર્ષ, ₹૮૦k, કોલેજ વિદ્યાર્થિની)' },
      artisan: { title: 'બંગાળ કારીગર', meta: '(૪૨ વર્ષ, ₹૬૦k)' },
      rural_woman: { title: 'મહારાષ્ટ્ર ગ્રામીણ મહિલા', meta: '(૨૮ વર્ષ, ₹૪૫k)' }
    },
    understood_title: '✔️ અમે સમજ્યા:',
    voice_listening_status: 'સાંભળી રહ્યા છીએ... તમારી ભાષામાં બોલો.',
    know_schemes: 'તમારી યોજનાઓ જાણો',
    understanding_progress: 'તમારી વિગતો સમજી રહ્યા છીએ...',
    searching_progress: 'તમારા માટે યોજનાઓ શોધી રહ્યા છીએ...',
    know_more: 'વિગતવાર જાણો',
    compare: 'સરખામણી કરો',
    compare_selected_btn: 'પસંદ કરેલી યોજનાઓની સરખામણી કરો',
    selected_word: 'પસંદ કરેલ',
    clear_btn: 'દૂર કરો',
    select_min_2: 'ઓછામાં ઓછી ૨ યોજના પસંદ કરો',
    preparing_compare: 'સરખામણી તૈયાર થઈ રહી છે...',
    elig_tags: {
      eligible: '✅ તમે પાત્ર છો',
      likely: '✅ સંભવતઃ પાત્ર',
      incomplete: '📝 વધુ માહિતી જરૂરી',
      ineligible: '❌ પાત્ર નથી'
    },
    per_year: '/ વર્ષ',
    per_month: '/ મહિનો',
    one_time: 'એક વખત',
    yrs_unit: 'વર્ષ',
    owns_land: 'જમીન છે',
    no_land: 'જમીન નથી',
    household_unit: 'કુટુંબ',
    modal_benefits: '💰 લાભો',
    modal_elig: '✅ પાત્રતા ચકાસણી',
    modal_docs: '📄 જરૂરી દસ્તાવેજો',
    modal_how: '📝 અરજી કેવી રીતે કરવી',
    modal_qa: '💬 આ યોજના વિશે પૂછો',
    modal_sources: 'સત્તાવાર સ્ત્રોતો',
    guardrail_heading: 'સત્તાવાર દસ્તાવેજોમાં માહિતી મળી નથી',
    apply_now: 'હમણાં અરજી કરો',
    apply_disclaimer: 'આ તમને સત્તાવાર સરકારી પોર્ટલ પર લઈ જશે',
    no_portal_disclaimer: 'ઓનલાઈન લિંક ઉપલબ્ધ નથી — નજીકના CSC કેન્દ્રની મુલાકાત લો.',
    central_govt: '🏛️ કેન્દ્ર સરકાર',
    state_govt: '🏛️ રાજ્ય સરકાર',
    online_mode: '🌐 ઓનલાઈન અરજી',
    offline_mode: '🏢 ઓફલાઈન અરજી',
    crit_met: '✅ પૂર્ણ',
    crit_not_met: '❌ અપૂર્ણ',
    crit_missing: '❓ માહિતી આપી નથી',
    crit_verify: '🔎 કચેરીમાં ચકાસો',
    th_status: 'સ્થિતિ',
    th_criterion: 'શરત',
    th_required: 'જરૂરી',
    th_value: 'તમારી વિગત',
    hide_ineligible: 'અપાત્ર યોજનાઓ છુપાવો',
    show_ineligible_prefix: 'અન્ય યોજનાઓ જુઓ',
    footer_disclaimer: 'અસ્વીકરણ: આ નાગરિક સહાયતા સાધન છે, સત્તાવાર સરકારી પોર્ટલ નથી.'
  },
  pa: {
    mode_badge: '🙏 ਜਨ ਸੇਵਾ ਮੋਡ',
    step_1: 'ਕਦਮ 1',
    step_2: 'ਕਦਮ 2',
    step_3: 'ਕਦਮ 3',
    sahayak_1: 'ਆਪਣੇ ਬਾਰੇ ਦੱਸੋ',
    sahayak_2: 'ਯੋਗ ਯੋਜਨਾਵਾਂ ਦੇਖੋ',
    sahayak_3: 'ਅਧਿਕਾਰਤ ਪੋਰਟਲ ’ਤੇ ਅਰਜ਼ੀ ਦਿਓ',
    personas: {
      farmer: { title: 'ਯੂ.ਪੀ. ਛੋਟਾ ਕਿਸਾਨ', meta: '(35 ਸਾਲ, ₹90k, 2 ਏਕੜ)' },
      student: { title: 'ਤਾਮਿਲਨਾਡੂ ਵਿਦਿਆਰਥਣ', meta: '(20 ਸਾਲ, ₹80k, ਕਾਲਜ ਵਿਦਿਆਰਥਣ)' },
      artisan: { title: 'ਬੰਗਾਲ ਕਾਰੀਗਰ', meta: '(42 ਸਾਲ, ₹60k)' },
      rural_woman: { title: 'ਮਹਾਰਾਸ਼ਟਰ ਪੇਂਡੂ ਔਰਤ', meta: '(28 ਸਾਲ, ₹45k)' }
    },
    understood_title: '✔️ ਅਸੀਂ ਸਮਝਿਆ:',
    voice_listening_status: 'ਸੁਣ ਰਹੇ ਹਾਂ... ਆਪਣੀ ਭਾਸ਼ਾ ਵਿੱਚ ਬੋਲੋ।',
    know_schemes: 'ਆਪਣੀਆਂ ਯੋਜਨਾਵਾਂ ਜਾਣੋ',
    understanding_progress: 'ਤੁਹਾਡੀ ਜਾਣਕਾਰੀ ਸਮਝ ਰਹੇ ਹਾਂ...',
    searching_progress: 'ਤੁਹਾਡੇ ਲਈ ਯੋਜਨਾਵਾਂ ਲੱਭ ਰਹੇ ਹਾਂ...',
    know_more: 'ਵਿਸਤਾਰ ਨਾਲ ਜਾਣੋ',
    compare: 'ਤੁਲਨਾ ਕਰੋ',
    compare_selected_btn: 'ਚੁਣੀਆਂ ਯੋਜਨਾਵਾਂ ਦੀ ਤੁਲਨਾ ਕਰੋ',
    selected_word: 'ਚੁਣੀਆਂ',
    clear_btn: 'ਹਟਾਓ',
    select_min_2: 'ਘੱਟੋ-ਘੱਟ 2 ਯੋਜਨਾਵਾਂ ਚੁਣੋ',
    preparing_compare: 'ਤੁਲਨਾ ਤਿਆਰ ਹੋ ਰਹੀ ਹੈ...',
    elig_tags: {
      eligible: '✅ ਤੁਸੀਂ ਯੋਗ ਹੋ',
      likely: '✅ ਸੰਭਾਵਿਤ ਯੋਗ',
      incomplete: '📝 ਹੋਰ ਜਾਣਕਾਰੀ ਚਾਹੀਦੀ ਹੈ',
      ineligible: '❌ ਯੋਗ ਨਹੀਂ'
    },
    per_year: '/ ਸਾਲ',
    per_month: '/ ਮਹੀਨਾ',
    one_time: 'ਇੱਕ ਵਾਰ',
    yrs_unit: 'ਸਾਲ',
    owns_land: 'ਜ਼ਮੀਨ ਹੈ',
    no_land: 'ਜ਼ਮੀਨ ਨਹੀਂ',
    household_unit: 'ਪਰਿਵਾਰ',
    modal_benefits: '💰 ਲਾਭ',
    modal_elig: '✅ ਯੋਗਤਾ ਜਾਂਚ',
    modal_docs: '📄 ਲੋੜੀਂਦੇ ਦਸਤਾਵੇਜ਼',
    modal_how: '📝 ਅਰਜ਼ੀ ਕਿਵੇਂ ਦੇਣੀ ਹੈ',
    modal_qa: '💬 ਇਸ ਯੋਜਨਾ ਬਾਰੇ ਪੁੱਛੋ',
    modal_sources: 'ਅਧਿਕਾਰਤ ਸਰੋਤ',
    guardrail_heading: 'ਅਧਿਕਾਰਤ ਦਸਤਾਵੇਜ਼ਾਂ ਵਿੱਚ ਜਾਣਕਾਰੀ ਨਹੀਂ ਮਿਲੀ',
    apply_now: 'ਹੁਣੇ ਅਰਜ਼ੀ ਦਿਓ',
    apply_disclaimer: 'ਇਹ ਤੁਹਾਨੂੰ ਅਧਿਕਾਰਤ ਸਰਕਾਰੀ ਪੋਰਟਲ ’ਤੇ ਲੈ ਜਾਵੇਗਾ',
    no_portal_disclaimer: 'ਆਨਲਾਈਨ ਲਿੰਕ ਉਪਲਬਧ ਨਹੀਂ — ਨੇੜਲੇ CSC ਕੇਂਦਰ ਜਾਓ।',
    central_govt: '🏛️ ਕੇਂਦਰ ਸਰਕਾਰ',
    state_govt: '🏛️ ਰਾਜ ਸਰਕਾਰ',
    online_mode: '🌐 ਆਨਲਾਈਨ ਅਰਜ਼ੀ',
    offline_mode: '🏢 ਆਫਲਾਈਨ ਅਰਜ਼ੀ',
    crit_met: '✅ ਪੂਰਾ',
    crit_not_met: '❌ ਪੂਰਾ ਨਹੀਂ',
    crit_missing: '❓ ਜਾਣਕਾਰੀ ਨਹੀਂ ਦਿੱਤੀ',
    crit_verify: '🔎 ਦਫ਼ਤਰ ਵਿੱਚ ਜਾਂਚੋ',
    th_status: 'ਸਥਿਤੀ',
    th_criterion: 'ਸ਼ਰਤ',
    th_required: 'ਲੋੜੀਂਦਾ',
    th_value: 'ਤੁਹਾਡੀ ਜਾਣਕਾਰੀ',
    hide_ineligible: 'ਅਯੋਗ ਯੋਜਨਾਵਾਂ ਲੁਕਾਓ',
    show_ineligible_prefix: 'ਹੋਰ ਯੋਜਨਾਵਾਂ ਦੇਖੋ',
    footer_disclaimer: 'ਬੇਦਾਅਵਾ: ਇਹ ਨਾਗਰਿਕ ਸਹਾਇਤਾ ਸਾਧਨ ਹੈ, ਅਧਿਕਾਰਤ ਸਰਕਾਰੀ ਪੋਰਟਲ ਨਹੀਂ।'
  },
  kn: {
    mode_badge: '🙏 ಜನ ಸೇವಾ ಮೋಡ್',
    step_1: 'ಹಂತ 1',
    step_2: 'ಹಂತ 2',
    step_3: 'ಹಂತ 3',
    sahayak_1: 'ನಿಮ್ಮ ಬಗ್ಗೆ ತಿಳಿಸಿ',
    sahayak_2: 'ಅರ್ಹ ಯೋಜನೆಗಳನ್ನು ನೋಡಿ',
    sahayak_3: 'ಅಧಿಕೃತ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ',
    personas: {
      farmer: { title: 'ಯು.ಪಿ. ಸಣ್ಣ ರೈತ', meta: '(35 ವರ್ಷ, ₹90k, 2 ಎಕರೆ)' },
      student: { title: 'ತಮಿಳುನಾಡು ವಿದ್ಯಾರ್ಥಿನಿ', meta: '(20 ವರ್ಷ, ₹80k, ಕಾಲೇಜು ವಿದ್ಯಾರ್ಥಿನಿ)' },
      artisan: { title: 'ಬಂಗಾಳ ಕುಶಲಕರ್ಮಿ', meta: '(42 ವರ್ಷ, ₹60k)' },
      rural_woman: { title: 'ಮಹಾರಾಷ್ಟ್ರ ಗ್ರಾಮೀಣ ಮಹಿಳೆ', meta: '(28 ವರ್ಷ, ₹45k)' }
    },
    understood_title: '✔️ ನಾವು ಅರ್ಥಮಾಡಿಕೊಂಡಿದ್ದು:',
    voice_listening_status: 'ಆಲಿಸಲಾಗುತ್ತಿದೆ... ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿ.',
    know_schemes: 'ನಿಮ್ಮ ಯೋಜನೆಗಳನ್ನು ತಿಳಿಯಿರಿ',
    understanding_progress: 'ನಿಮ್ಮ ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ...',
    searching_progress: 'ನಿಮಗಾಗಿ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲಾಗುತ್ತಿದೆ...',
    know_more: 'ವಿವರವಾಗಿ ತಿಳಿಯಿರಿ',
    compare: 'ಹೋಲಿಸಿ',
    compare_selected_btn: 'ಆಯ್ದ ಯೋಜನೆಗಳನ್ನು ಹೋಲಿಸಿ',
    selected_word: 'ಆಯ್ಕೆಯಾಗಿದೆ',
    clear_btn: 'ತೆರವುಗೊಳಿಸಿ',
    select_min_2: 'ಕನಿಷ್ಠ 2 ಯೋಜನೆಗಳನ್ನು ಆಯ್ಕೆಮಾಡಿ',
    preparing_compare: 'ಹೋಲಿಕೆ ಸಿದ್ಧವಾಗುತ್ತಿದೆ...',
    elig_tags: {
      eligible: '✅ ನೀವು ಅರ್ಹರು',
      likely: '✅ ಬಹುಶಃ ಅರ್ಹರು',
      incomplete: '📝 ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಬೇಕು',
      ineligible: '❌ ಅರ್ಹರಲ್ಲ'
    },
    per_year: '/ ವರ್ಷ',
    per_month: '/ ತಿಂಗಳು',
    one_time: 'ಒಮ್ಮೆ ಮಾತ್ರ',
    yrs_unit: 'ವರ್ಷ',
    owns_land: 'ಭೂಮಿ ಇದೆ',
    no_land: 'ಭೂಮಿ ಇಲ್ಲ',
    household_unit: 'ಕುಟುಂಬ',
    modal_benefits: '💰 ಪ್ರಯೋಜನಗಳು',
    modal_elig: '✅ ಅರ್ಹತಾ ಪರಿಶೀಲನೆ',
    modal_docs: '📄 ಅಗತ್ಯ ದಾಖಲೆಗಳು',
    modal_how: '📝 ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು ಹೇಗೆ',
    modal_qa: '💬 ಈ ಯೋಜನೆಯ ಬಗ್ಗೆ ಕೇಳಿ',
    modal_sources: 'ಅಧಿಕೃತ ಮೂಲಗಳು',
    guardrail_heading: 'ಅಧಿಕೃತ ದಾಖಲೆಗಳಲ್ಲಿ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ',
    apply_now: 'ಈಗಲೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ',
    apply_disclaimer: 'ಇದು ನಿಮ್ಮನ್ನು ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್‌ಗೆ ಕರೆದೊಯ್ಯುತ್ತದೆ',
    no_portal_disclaimer: 'ಆನ್‌ಲೈನ್ ಲಿಂಕ್ ಲಭ್ಯವಿಲ್ಲ — ಹತ್ತಿರದ ಸೇವಾ ಕೇಂದ್ರಕ್ಕೆ ಭೇಟಿ ನೀಡಿ.',
    central_govt: '🏛️ ಕೇಂದ್ರ ಸರ್ಕಾರ',
    state_govt: '🏛️ ರಾಜ್ಯ ಸರ್ಕಾರ',
    online_mode: '🌐 ಆನ್‌ಲೈನ್ ಅರ್ಜಿ',
    offline_mode: '🏢 ಆಫ್‌ಲೈನ್ ಅರ್ಜಿ',
    crit_met: '✅ ಪೂರೈಸಿದೆ',
    crit_not_met: '❌ ಪೂರೈಸಿಲ್ಲ',
    crit_missing: '❓ ಮಾಹಿತಿ ನೀಡಿಲ್ಲ',
    crit_verify: '🔎 ಕಚೇರಿಯಲ್ಲಿ ಪರಿಶೀಲಿಸಿ',
    th_status: 'ಸ್ಥಿತಿ',
    th_criterion: 'ಮಾನದಂಡ',
    th_required: 'ಅಗತ್ಯ',
    th_value: 'ನಿಮ್ಮ ಮಾಹಿತಿ',
    hide_ineligible: 'ಅನರ್ಹ ಯೋಜನೆಗಳನ್ನು ಮರೆಮಾಡಿ',
    show_ineligible_prefix: 'ಇತರ ಯೋಜನೆಗಳನ್ನು ನೋಡಿ',
    footer_disclaimer: 'ಹಕ್ಕುತ್ಯಾಗ: ಇದು ನಾಗರಿಕ ಸಹಾಯ ಸಾಧನವಾಗಿದೆ, ಅಧಿಕೃತ ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ಅಲ್ಲ.'
  },
  ml: {
    mode_badge: '🙏 ജനസേവന മോഡ്',
    step_1: 'ഘട്ടം 1',
    step_2: 'ഘട്ടം 2',
    step_3: 'ഘട്ടം 3',
    sahayak_1: 'നിങ്ങളെക്കുറിച്ച് പറയുക',
    sahayak_2: 'യോഗ്യമായ പദ്ധതികൾ കാണുക',
    sahayak_3: 'ഔദ്യോഗിക പോർട്ടലിൽ അപേക്ഷിക്കുക',
    personas: {
      farmer: { title: 'യു.പി. ചെറുകിട കർഷകൻ', meta: '(35 വയസ്സ്, ₹90k, 2 ഏക്കർ)' },
      student: { title: 'തമിഴ്നാട് വിദ്യാർത്ഥിനി', meta: '(20 വയസ്സ്, ₹80k, കോളേജ് വിദ്യാർത്ഥിനി)' },
      artisan: { title: 'ബംഗാൾ കരകൗശല വിദഗ്ദ്ധൻ', meta: '(42 വയസ്സ്, ₹60k)' },
      rural_woman: { title: 'മഹാരാഷ്ട്ര ഗ്രാമീണ വനിത', meta: '(28 വയസ്സ്, ₹45k)' }
    },
    understood_title: '✔️ ഞങ്ങൾ മനസ്സിലാക്കിയത്:',
    voice_listening_status: 'കേൾക്കുന്നു... നിങ്ങളുടെ ഭാഷയിൽ സംസാരിക്കുക.',
    know_schemes: 'നിങ്ങളുടെ പദ്ധതികൾ അറിയുക',
    understanding_progress: 'നിങ്ങളുടെ വിവരങ്ങൾ പരിശോധിക്കുന്നു...',
    searching_progress: 'നിങ്ങൾക്കായി പദ്ധതികൾ തിരയുന്നു...',
    know_more: 'കൂടുതൽ അറിയുക',
    compare: 'താരതമ്യം ചെയ്യുക',
    compare_selected_btn: 'തിരഞ്ഞെടുത്ത പദ്ധതികൾ താരതമ്യം ചെയ്യുക',
    selected_word: 'തിരഞ്ഞെടുത്തു',
    clear_btn: 'നീക്കം ചെയ്യുക',
    select_min_2: 'കുറഞ്ഞത് 2 പദ്ധതികൾ തിരഞ്ഞെടുക്കുക',
    preparing_compare: 'താരതമ്യം തയ്യാറാക്കുന്നു...',
    elig_tags: {
      eligible: '✅ നിങ്ങൾ യോഗ്യനാണ്',
      likely: '✅ യോഗ്യതയുണ്ടാകാം',
      incomplete: '📝 കൂടുതൽ വിവരങ്ങൾ വേണം',
      ineligible: '❌ യോഗ്യതയില്ല'
    },
    per_year: '/ വർഷം',
    per_month: '/ മാസം',
    one_time: 'ഒറ്റത്തവണ',
    yrs_unit: 'വയസ്സ്',
    owns_land: 'ഭൂമിയുണ്ട്',
    no_land: 'ഭൂമിയില്ല',
    household_unit: 'കുടുംബം',
    modal_benefits: '💰 ആനുകൂല്യങ്ങൾ',
    modal_elig: '✅ യോഗ്യതാ പരിശോധന',
    modal_docs: '📄 ആവശ്യമായ രേഖകൾ',
    modal_how: '📝 എങ്ങനെ അപേക്ഷിക്കാം',
    modal_qa: '💬 ഈ പദ്ധതിയെക്കുറിച്ച് ചോദിക്കുക',
    modal_sources: 'ഔദ്യോഗിക സ്രോതസ്സുകൾ',
    guardrail_heading: 'ഔദ്യോഗിക രേഖകളിൽ വിവരങ്ങൾ ലഭ്യമല്ല',
    apply_now: 'ഇപ്പോൾ അപേക്ഷിക്കുക',
    apply_disclaimer: 'ഇത് നിങ്ങളെ ഔദ്യോഗിക സർക്കാർ പോർട്ടലിലേക്ക് നയിക്കും',
    no_portal_disclaimer: 'ഓൺലൈൻ ലിങ്ക് ലഭ്യമല്ല — അടുത്തുള്ള അക്ഷയ / CSC കേന്ദ്രം സന്ദർശിക്കുക.',
    central_govt: '🏛️ കേന്ദ്ര സർക്കാർ',
    state_govt: '🏛️ സംസ്ഥാന സർക്കാർ',
    online_mode: '🌐 ഓൺലൈൻ അപേക്ഷ',
    offline_mode: '🏢 ഓഫ്‌ലൈൻ അപേക്ഷ',
    crit_met: '✅ പൂർത്തിയായി',
    crit_not_met: '❌ പൂർത്തിയായില്ല',
    crit_missing: '❓ വിവരങ്ങൾ നൽകിയിട്ടില്ല',
    crit_verify: '🔎 ഓഫീസിൽ പരിശോധിക്കുക',
    th_status: 'നില',
    th_criterion: 'നിബന്ധന',
    th_required: 'ആവശ്യം',
    th_value: 'നിങ്ങളുടെ വിവരം',
    hide_ineligible: 'യോഗ്യതയില്ലാത്ത പദ്ധതികൾ മറയ്ക്കുക',
    show_ineligible_prefix: 'മറ്റ് പദ്ധതികൾ കാണുക',
    footer_disclaimer: 'നിരാകരണം: ഇത് പൗരസഹായത്തിനുള്ള സംവിധാനമാണ്, ഔദ്യോഗിക സർക്കാർ പോർട്ടലല്ല.'
  },
  or: {
    mode_badge: '🙏 ଜନ ସେବା ମୋଡ୍',
    step_1: 'ପର୍ଯ୍ୟାୟ ୧',
    step_2: 'ପର୍ଯ୍ୟାୟ ୨',
    step_3: 'ପର୍ଯ୍ୟାୟ ୩',
    sahayak_1: 'ନିଜ ବିଷୟରେ କୁହନ୍ତୁ',
    sahayak_2: 'ଯୋଗ୍ୟ ଯୋଜନା ଦେଖନ୍ତୁ',
    sahayak_3: 'ସରକାରୀ ପୋର୍ଟାଲରେ ଆବେଦନ କରନ୍ତୁ',
    personas: {
      farmer: { title: 'ୟୁ.ପି. କ୍ଷୁଦ୍ର ଚାଷୀ', meta: '(୩୫ ବର୍ଷ, ₹୯୦k, ୨ ଏକର)' },
      student: { title: 'ତାମିଲନାଡୁ ଛାତ୍ରୀ', meta: '(୨୦ ବର୍ଷ, ₹୮୦k, କଲେଜ ଛାତ୍ରୀ)' },
      artisan: { title: 'ବଙ୍ଗଳା କାରିଗର', meta: '(୪୨ ବର୍ଷ, ₹୬୦k)' },
      rural_woman: { title: 'ମହାରାଷ୍ଟ୍ର ଗ୍ରାମୀଣ ମହିଳା', meta: '(୨୮ ବର୍ଷ, ₹45k)' }
    },
    understood_title: '✔️ ଆମେ ବୁଝିଲୁ:',
    voice_listening_status: 'ଶୁଣୁଛୁ... ଆପଣଙ୍କ ଭାଷାରେ କୁହନ୍ତୁ।',
    know_schemes: 'ଆପଣଙ୍କ ଯୋଜନା ଜାଣନ୍ତୁ',
    understanding_progress: 'ଆପଣଙ୍କ ସୂଚନା ବୁଝাଯାଉଛି...',
    searching_progress: 'ଆପଣଙ୍କ ପାଇଁ ଯୋଜନା ଖୋଜାଯାଉଛି...',
    know_more: 'ବିସ୍ତୃତ ଭାବେ ଜାଣନ୍ତୁ',
    compare: 'ତୁଳନା କରନ୍ତୁ',
    compare_selected_btn: 'ବଛାଯାଇଥିବା ଯୋଜନାର ତୁଳନା କରନ୍ତୁ',
    selected_word: 'ବଛାଯାଇଛି',
    clear_btn: 'ହଟାନ୍ତୁ',
    select_min_2: 'ଅତି କମରେ ୨ଟି ଯୋଜନା ବାଛନ୍ତୁ',
    preparing_compare: 'ତୁଳନା ପ୍ରସ୍ତୁତ ହେଉଛି...',
    elig_tags: {
      eligible: '✅ ଆପଣ ଯୋଗ୍ୟ',
      likely: '✅ ସମ୍ଭବତଃ ଯୋଗ୍ୟ',
      incomplete: '📝 ଅଧିକ ସୂଚନା ଆବଶ୍ୟକ',
      ineligible: '❌ ଯୋଗ୍ୟ ନୁହଁନ୍ତି'
    },
    per_year: '/ ବର୍ଷ',
    per_month: '/ ମାସ',
    one_time: 'ଥରେ ମାତ୍ର',
    yrs_unit: 'ବର୍ଷ',
    owns_land: 'ଜମି ଅଛି',
    no_land: 'ଜମି ନାହିଁ',
    household_unit: 'ପରିବାର',
    modal_benefits: '💰 ଲାଭ',
    modal_elig: '✅ ଯୋଗ୍ୟତା ଯାଞ୍ଚ',
    modal_docs: '📄 ଆବଶ୍ୟକ ଦସ୍ତାବିଜ',
    modal_how: '📝 କିପରି ଆବେଦନ କରିବେ',
    modal_qa: '💬 ଏହି ଯୋଜନା ବିଷୟରେ ପଚାରନ୍ତୁ',
    modal_sources: 'ସରକାରୀ ଉତ୍ସ',
    guardrail_heading: 'ସରକାରୀ ଦସ୍ତାବିଜରେ ସୂଚନା ମିଳିଲା ନାହିଁ',
    apply_now: 'ଏବେ ଆବେଦନ କରନ୍ତୁ',
    apply_disclaimer: 'ଏହା ଆପଣଙ୍କୁ ସରକାରୀ ପୋର୍ଟାଲକୁ ନେଇଯିବ',
    no_portal_disclaimer: 'ଅନଲାଇନ୍ ଲିଙ୍କ୍ ଉପଲବ୍ଧ ନାହିଁ — ନିକଟସ୍ଥ CSC କେନ୍ଦ୍ରକୁ ଯାଆନ୍ତୁ।',
    central_govt: '🏛️ କେନ୍ଦ୍ର ସରକାର',
    state_govt: '🏛️ ରାଜ୍ୟ ସରକାର',
    online_mode: '🌐 ଅନଲାଇନ୍ ଆବେଦନ',
    offline_mode: '🏢 ଅଫଲାଇନ୍ ଆବେଦନ',
    crit_met: '✅ ପୂରଣ ହୋଇଛି',
    crit_not_met: '❌ ପୂରଣ ହୋଇନାହିଁ',
    crit_missing: '❓ ସୂଚନା ଦିଆଯାଇନାହିଁ',
    crit_verify: '🔎 କାର୍ଯ୍ୟାଳୟରେ ଯାଞ୍ଚ କରନ୍ତୁ',
    th_status: 'ସ୍ଥିତି',
    th_criterion: 'ସର୍ତ୍ତ',
    th_required: 'ଆବଶ୍ୟକ',
    th_value: 'ଆପଣଙ୍କ ତଥ୍ୟ',
    hide_ineligible: 'ଅଯୋଗ୍ୟ ଯୋଜନା ଲୁଚାନ୍ତୁ',
    show_ineligible_prefix: 'ଅନ୍ୟ ଯୋଜନା ଦେଖନ୍ତୁ',
    footer_disclaimer: 'ଅସ୍ୱୀକରଣ: ଏହା ନାଗରିକ ସହାୟତା ସାଧନ ଅଟେ, ସରକାରୀ ପୋର୍ଟାଲ ନୁହେଁ।'
  }
};

function getJSLabels() {
  return JAN_SEVA_LABELS[state.languageCode] || JAN_SEVA_LABELS['en'];
}

// ── 2. Dynamic UI Language Application (Strict Single-Language) ───────────────
function applyLanguage(langCode, triggerToast = false) {
  const code = (langCode || 'en').toLowerCase();
  state.languageCode = code;
  state.currentLanguage = LANG_MAP[code] || 'English';

  const t = UI_TRANSLATIONS[code] || UI_TRANSLATIONS['en'];
  const js = JAN_SEVA_LABELS[code] || JAN_SEVA_LABELS['en'];

  // Global dropdown sync
  const globalSelect = document.getElementById('global-lang-select');
  if (globalSelect && globalSelect.value !== code) {
    globalSelect.value = code;
  }

  // Update Navigation & Hero
  setText('#jan-seva-badge', js.mode_badge);
  setText('.brand-sub', t.brand_sub);
  setText('.hero-tagline', t.hero_tagline);
  setText('.hero-heading', t.hero_heading);
  setText('.hero-subheadline', t.hero_subheadline);
  setText('#sahayak-step-1', js.sahayak_1);
  setText('#sahayak-step-2', js.sahayak_2);
  setText('#sahayak-step-3', js.sahayak_3);

  // Update Step badges
  setText('#step-1-badge', js.step_1);
  setText('#step-2-badge', js.step_2);
  setText('#step-3-badge', js.step_3);

  // Update Step 1 (Profile Intake)
  setText('#profile-section .section-title', t.step1_title);
  setText('#profile-section .section-desc', t.step1_desc);
  setText('.persona-prompt-label', t.try_samples);
  if (js.personas) {
    Object.keys(js.personas).forEach(pKey => {
      const p = js.personas[pKey];
      setText(`.persona-pill[data-persona="${pKey}"] .persona-title`, p.title);
      setText(`.persona-pill[data-persona="${pKey}"] .persona-meta`, p.meta);
    });
  }
  setText('.bot-bubble strong', t.bot_greeting_title);
  setText('.bot-bubble p', t.bot_greeting_sub);
  setText('#profile-summary-title', js.understood_title);
  setPlaceholder('#citizen-story-input', t.input_placeholder);
  setText('#mic-label', t.mic_label);
  setText('#voice-status-text', js.voice_listening_status);
  setText('#know-schemes-label', js.know_schemes);
  setText('#intake-progress-text', js.understanding_progress);
  setText('#clarification-box .clarification-title', t.clarification_title);

  // Update Step 2 (Recommendations)
  setText('#recommendations-section .section-title', t.step2_title);
  setText('#recommendations-section .section-desc', t.step2_desc);
  setText('#recs-empty-state .empty-title', t.recs_empty_title);
  setText('#recs-empty-state .empty-desc', t.recs_empty_desc);
  setText('#recs-empty-state .btn-outline', t.recs_empty_btn);
  setText('#recs-loading-text', js.searching_progress);
  setText('.sort-label', t.sort_label);
  setText('.cat-pill[data-category="all"]', t.cat_all);
  setText('.cat-pill[data-category="Agriculture"]', t.cat_agri);
  setText('.cat-pill[data-category="Education"]', t.cat_edu);
  setText('.cat-pill[data-category="Social Security"]', t.cat_sec);
  setText('.cat-pill[data-category="Financial"]', t.cat_fin);
  setText('.cat-pill[data-category="Health"]', t.cat_health);
  setText('.cat-pill[data-category="Women"]', t.cat_women);
  setText('.cat-pill[data-category="Employment"]', t.cat_emp);
  setText('#recs-sort-select option[value="score-desc"]', t.sort_score);
  setText('#recs-sort-select option[value="passed-desc"]', t.sort_rules);
  setText('#recs-sort-select option[value="name-asc"]', t.sort_name);

  // Update Step 3 (Comparison Matrix & Floating Bar)
  setText('#compare-section .section-title', t.step3_title);
  setText('#compare-section .section-desc', t.step3_desc);
  setText('#export-csv-btn span', t.export_csv);
  setText('#print-compare-btn span', t.print);
  setText('#compare-loading-text', js.preparing_compare);
  setText('#compare-selected-label', js.selected_word);
  setText('#clear-compare-btn', js.clear_btn);
  setText('#compare-launch-label', js.compare_selected_btn);
  setText('#compare-float-hint', js.select_min_2);

  // Update In-App Scheme Detail Modal headings & Step 4 (Document Q&A)
  setText('#modal-benefits-heading', js.modal_benefits);
  setText('#modal-elig-heading', js.modal_elig);
  setText('#modal-docs-heading', js.modal_docs);
  setText('#modal-how-heading', js.modal_how);
  setText('#modal-qa-heading', js.modal_qa);
  setText('.quick-questions-label', t.quick_questions_label);
  const qqBtns = document.querySelectorAll('#qa-section .qq-pill');
  if (qqBtns[0] && t.qq_benefit) qqBtns[0].textContent = t.qq_benefit;
  if (qqBtns[1] && t.qq_docs) qqBtns[1].textContent = t.qq_docs;
  if (qqBtns[2] && t.qq_apply) qqBtns[2].textContent = t.qq_apply;
  setPlaceholder('#qa-question-input', t.qa_placeholder);
  setText('#qa-submit-btn span', t.qa_btn);
  setText('.answer-label', t.qa_official_answer);
  setText('#qa-guardrail-heading', js.guardrail_heading);
  setText('#citations-header-label', js.modal_sources);
  setText('#modal-apply-label', js.apply_now);
  setText('#modal-apply-disclaimer', js.apply_disclaimer);
  setText('#footer-disclaimer', js.footer_disclaimer);

  // Update Speech Recognition language if active
  if (state.recognition) {
    state.recognition.lang = SPEECH_LOCALE_MAP[code] || 'en-IN';
  }

  // Persist preference in both canonical keys
  try {
    localStorage.setItem('scheme_saarthi_lang', code);
    localStorage.setItem('schemesaarthi_lang', code);
  } catch (e) {}

  if (triggerToast) {
    showLanguageToast(`🌐 ${state.currentLanguage}`);
  }

  // Re-render profile summary chips and recommendation cards in the active language
  if (state.extractedProfile && Object.keys(state.extractedProfile).length > 0) {
    renderProfileSummary(state.extractedProfile);
  }
  if (state.recommendations && state.recommendations.length > 0) {
    renderRecommendationCards();
  }
}

function setText(selector, text) {
  if (!text) return;
  const el = document.querySelector(selector);
  if (el) el.textContent = text;
}

function setPlaceholder(selector, text) {
  if (!text) return;
  const el = document.querySelector(selector);
  if (el) el.setAttribute('placeholder', text);
}

// Visual Toast Notifier for Auto-Adaptation
function showLanguageToast(message) {
  let toast = document.getElementById('lang-adaptive-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'lang-adaptive-toast';
    toast.className = 'lang-toast';
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.add('show');
  setTimeout(() => {
    toast.classList.remove('show');
  }, 3200);
}

// ── Bootstrap on DOM Ready ───────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initTelemetryAndHealth();
  setupLanguageSelector();
  setupFirstVisitLanguageModal();
  setupPersonas();
  setupSpeechRecognition();
  setupIntakeEvents();
  setupRecommendationEvents();
  setupCompareEvents();
  setupModalEvents();
  setupQAEvents();

  // Check first-visit language preference in localStorage
  let savedLang = null;
  try {
    savedLang = localStorage.getItem('scheme_saarthi_lang');
  } catch (e) {}

  const welcomeModal = document.getElementById('first-visit-lang-modal');
  if (!savedLang) {
    // Render page in clean English underneath while the welcome modal is open
    applyLanguage('en', false);
    try {
      localStorage.removeItem('scheme_saarthi_lang');
    } catch (e) {}
    if (welcomeModal) {
      welcomeModal.classList.remove('hidden');
      document.body.classList.add('modal-open');
    }
  } else {
    applyLanguage(savedLang, false);
  }
});

// ── First-Visit Language Selection Popup ─────────────────────────────────────
function setupFirstVisitLanguageModal() {
  const modal = document.getElementById('first-visit-lang-modal');
  if (!modal) return;

  modal.querySelectorAll('.lang-option-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const langCode = (btn.getAttribute('data-lang') || 'en').toLowerCase();
      try {
        localStorage.setItem('scheme_saarthi_lang', langCode);
        localStorage.setItem('schemesaarthi_lang', langCode);
      } catch (e) {}

      const globalSelect = document.getElementById('global-lang-select');
      if (globalSelect) {
        globalSelect.value = langCode;
      }

      modal.classList.add('hidden');
      document.body.classList.remove('modal-open');

      applyLanguage(langCode, true);
    });
  });
}

// Jan Seva Mode extra state
state.isBusy = false;
state.showIneligible = false;
state.activeSchemeId = null;
state.activeApplyUrl = null;
state.lastFocusedEl = null;

const MAX_COMPARE = 5;

// ── Shared fetch helper ──────────────────────────────────────────────────────
async function apiJSON(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = '';
    try {
      const body = await res.json();
      detail = body && body.detail ? (typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)) : '';
    } catch (e) {}
    throw new Error(`HTTP ${res.status}${detail ? ': ' + detail : ''}`);
  }
  return res.json();
}

function postJSON(url, payload) {
  return apiJSON(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
}

// ── 1. Telemetry (tucked into footer "Technical details") ────────────────────
async function initTelemetryAndHealth() {
  const statusPill = document.getElementById('live-status-pill');
  const statusText = document.getElementById('live-status-text');
  const pingMsg = document.getElementById('endpoint-ping-msg');
  const startTime = performance.now();

  try {
    const data = await apiJSON('/health');
    const elapsed = Math.round(performance.now() - startTime);
    if (statusPill) statusPill.className = 'status-pill status-online';
    if (statusText) statusText.textContent = 'API LIVE';

    const setNum = (id, val) => {
      const el = document.getElementById(id);
      if (el && val !== undefined && val !== null) el.textContent = val;
    };
    setNum('telemetry-schemes', data.database_schemes_count);
    setNum('telemetry-rules', data.active_rules_count);
    setNum('hero-chunks-val', data.indexed_chunks_count);

    if (pingMsg) pingMsg.textContent = `GET /health · ${elapsed}ms`;
  } catch (err) {
    if (statusPill) statusPill.className = 'status-pill status-offline';
    if (statusText) statusText.textContent = 'API OFFLINE';
    if (pingMsg) pingMsg.textContent = 'Could not reach /health';
    console.error('Health check failed:', err);
  }
}

// ── 2. Language Selector ─────────────────────────────────────────────────────
function setupLanguageSelector() {
  const select = document.getElementById('global-lang-select');
  if (select) {
    select.addEventListener('change', (e) => applyLanguage(e.target.value, true));
  }
}

// ── 3. Quick Personas (fill story + run the full 1-click flow) ───────────────
function setupPersonas() {
  const pills = document.querySelectorAll('.persona-pill');
  const textarea = document.getElementById('citizen-story-input');

  pills.forEach(pill => {
    pill.addEventListener('click', () => {
      const pKey = pill.getAttribute('data-persona');
      const langStories = PERSONA_STORIES[state.languageCode] || PERSONA_STORIES['en'];
      const story = langStories[pKey] || PERSONA_STORIES['en'][pKey];
      if (story) {
        // Reset conversation state for new persona run
        citizenConversationState.profile = {};
        citizenConversationState.missingFields = ['age', 'state', 'occupation', 'annual_income'];
        citizenConversationState.nextPrompt = null;
        citizenConversationState.isComplete = false;
        textarea.value = story;
        runKnowYourSchemes(story);
      }
    });
  });
}

// ── 4. Speech Recognition (Web Speech API) ───────────────────────────────────
function setupSpeechRecognition() {
  const micBtn = document.getElementById('mic-toggle-btn');
  const micLabel = document.getElementById('mic-label');
  const statusEl = document.getElementById('voice-recording-status');
  const textarea = document.getElementById('citizen-story-input');
  const knowBtn = document.getElementById('know-schemes-btn');

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    micBtn.addEventListener('click', () => {
      alert('Speech Recognition is not supported by your browser. Please type your details in the text box.');
    });
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.continuous = false;
  recognition.interimResults = true;

  recognition.onstart = () => {
    state.isRecording = true;
    micBtn.classList.add('recording');
    micLabel.textContent = '...';
    statusEl.classList.remove('hidden');
  };

  recognition.onresult = (event) => {
    let transcript = '';
    for (let i = event.resultIndex; i < event.results.length; ++i) {
      transcript += event.results[i][0].transcript;
    }
    textarea.value = transcript;
  };

  recognition.onerror = (event) => {
    console.error('Speech recognition error:', event.error);
    stopRecording();
  };

  recognition.onend = () => {
    stopRecording();
    if (textarea.value.trim().length > 10 && knowBtn) {
      knowBtn.classList.add('pulse-attention');
      knowBtn.focus();
      setTimeout(() => knowBtn.classList.remove('pulse-attention'), 2400);
    }
  };

  function stopRecording() {
    state.isRecording = false;
    micBtn.classList.remove('recording');
    const t = UI_TRANSLATIONS[state.languageCode] || UI_TRANSLATIONS['en'];
    micLabel.textContent = t.mic_label || 'Voice';
    statusEl.classList.add('hidden');
  }

  micBtn.addEventListener('click', () => {
    if (state.isRecording) {
      recognition.stop();
    } else {
      recognition.lang = SPEECH_LOCALE_MAP[state.languageCode] || 'en-IN';
      recognition.start();
    }
  });

  state.recognition = recognition;
}

// ── 5. Multi-Turn Conversational Intake: /profile/extract → /recommend ───────
const citizenConversationState = {
  profile: {},
  missingFields: ['age', 'state', 'occupation', 'annual_income'],
  nextPrompt: null,
  isComplete: false
};

function appendChatBubble(role, content) {
  const container = document.getElementById('chat-thread-container') || document.querySelector('.chat-card');
  if (!container) return null;

  const bubble = document.createElement('div');
  bubble.className = `chat-bubble ${role === 'user' ? 'user-bubble' : 'bot-bubble'}`;

  if (role === 'user') {
    bubble.innerHTML = `
      <div class="bubble-content"><p>${escapeHtml(content)}</p></div>
      <div class="user-avatar">👤</div>
    `;
  } else {
    bubble.innerHTML = `
      <div class="bot-avatar">🏛️</div>
      <div class="bubble-content"><p>${escapeHtml(content)}</p></div>
    `;
  }
  container.appendChild(bubble);
  container.scrollTop = container.scrollHeight;
  return bubble;
}

function setupIntakeEvents() {
  const btn = document.getElementById('know-schemes-btn');
  const textarea = document.getElementById('citizen-story-input');

  btn.addEventListener('click', () => runKnowYourSchemes(textarea.value));

  textarea.addEventListener('keydown', (e) => {
    // Send on Enter (Shift+Enter for newline)
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      runKnowYourSchemes(textarea.value);
    }
  });
}

function setIntakeProgress(stage) {
  const box = document.getElementById('intake-progress');
  const text = document.getElementById('intake-progress-text');
  if (!box || !text) return;
  if (!stage) {
    box.classList.add('hidden');
    return;
  }
  const js = getJSLabels();
  const messages = {
    understanding: js.understanding_progress || 'Understanding your details...',
    searching: js.searching_progress || 'Searching matching schemes...'
  };
  text.textContent = messages[stage] || stage;
  box.classList.remove('hidden');
}

async function runKnowYourSchemes(rawText) {
  const textarea = document.getElementById('citizen-story-input');
  const btn = document.getElementById('know-schemes-btn');
  const text = (rawText || (textarea ? textarea.value : '') || '').trim();

  if (!text) {
    if (textarea) textarea.focus();
    return;
  }
  if (state.isBusy) return;

  state.isBusy = true;
  btn.disabled = true;
  btn.classList.add('is-loading');

  // Append user message into the conversational chat loop
  appendChatBubble('user', text);
  if (textarea) textarea.value = '';

  setIntakeProgress('understanding');

  try {
    const result = await postJSON('/profile/extract', {
      text,
      current_profile: citizenConversationState.profile,
      language: state.currentLanguage || undefined
    });

    state.rawProfileExtraction = result;
    citizenConversationState.profile = result.normalized_profile || {};
    citizenConversationState.missingFields = result.missing_fields || [];
    citizenConversationState.nextPrompt = result.next_prompt;
    citizenConversationState.isComplete = Boolean(result.mandatory_fields_present && (result.missing_fields || []).length === 0);

    state.extractedProfile = citizenConversationState.profile;

    // Conversational input language mirroring
    const detectedLang = result.detected_language || 'English';
    const targetCode = LANG_CODE_REVERSE[detectedLang.toLowerCase()];
    if (targetCode && targetCode !== state.languageCode) {
      applyLanguage(targetCode, true);
    }

    renderProfileSummary(state.extractedProfile);
    renderClarifications(result);

    // Sequential Two-Person Chatting Loop
    if (!citizenConversationState.isComplete && result.next_prompt) {
      // Step-by-step: bot asks the next missing parameter
      appendChatBubble('bot', result.next_prompt);
      if (textarea) {
        textarea.focus();
        textarea.placeholder = result.next_prompt;
      }
      setIntakeProgress(null);
    } else {
      // Seamless Transition: All mandatory fields collected -> reveal recommendations
      const completionMsg = {
        en: '🎉 Thank you! I have all your core details (Age, State, Occupation, Income). Finding the best government schemes for you...',
        hi: '🎉 धन्यवाद! आपके सभी मुख्य विवरण प्राप्त हो गए हैं। आपके लिए उपयुक्त सरकारी योजनाएं खोजी जा रही हैं...',
        ta: '🎉 நன்றி! உங்கள் முக்கிய விவரங்கள் அனைத்தும் பெறப்பட்டன. உங்களுக்கான அரசு திட்டங்கள் கண்டறியப்படுகின்றன...',
        bn: '🎉 ধন্যবাদ! আপনার প্রয়োজনীয় তথ্য পাওয়া গেছে। আপনার জন্য উপযুক্ত সরকারি প্রকল্প খোঁজা হচ্ছে...',
        te: '🎉 ధన్యవాదాలు! మీ వివరాలు పూర్తయ్యాయి. మీ కోసం సరైన ప్రభుత్వ పథకాలను వెతుకుతున్నాము...',
        mr: '🎉 धन्यवाद! आपले सर्व आवश्यक तपशील मिळाले आहेत. आपल्यासाठी पात्र योजना शोधल्या जात आहेत...',
        gu: '🎉 આભાર! તમારી વિગતો પ્રાપ્ત થઈ ગઈ છે. તમારા માટે સરકારી યોજનાઓ શોધવામાં આવી રહી છે...',
        pa: '🎉 ਧੰਨਵਾਦ! ਤੁਹਾਡੇ ਸਾਰੇ ਵੇਰਵੇ ਪ੍ਰਾਪਤ ਹੋ ਗਏ ਹਨ। ਯੋਜਨਾਵਾਂ ਦੀ ਖੋਜ ਕੀਤੀ ਜਾ ਰਹੀ ਹੈ...',
        kn: '🎉 ಧನ್ಯವಾದಗಳು! ನಿಮ್ಮ ಎಲ್ಲಾ ವಿವರಗಳನ್ನು ಪಡೆಯಲಾಗಿದೆ. ನಿಮಗಾಗಿ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಲಾಗುತ್ತಿದೆ...',
        ml: '🎉 നന്ദി! നിങ്ങളുടെ വിവരങ്ങൾ ലഭിച്ചു. നിങ്ങൾക്ക് അനുയോജ്യമായ പദ്ധതികൾ കണ്ടെത്തുന്നു...',
        or: '🎉 ଧନ୍ୟବାଦ! ଆପଣଙ୍କ ସମସ୍ତ ବିବରଣୀ ପ୍ରାପ୍ତ ହୋଇଛି। ଯୋଜନାଗୁଡ଼ିକ ଖୋଜାଯାଉଛି...',
        hinglish: '🎉 Dhanyawad! Aapki saari core details mil gayi hain. Schemes search ho rahi hain...'
      };
      const doneText = completionMsg[state.languageCode] || completionMsg['en'];
      appendChatBubble('bot', doneText);

      const clarBox = document.getElementById('clarification-box');
      if (clarBox) clarBox.classList.add('hidden');

      const recsSection = document.getElementById('recommendations-section');
      recsSection.classList.remove('hidden');
      document.getElementById('recs-empty-state').classList.add('hidden');
      document.getElementById('recs-grid').classList.add('hidden');
      document.getElementById('ineligible-toggle-row').classList.add('hidden');
      document.getElementById('recs-loading-state').classList.remove('hidden');

      setIntakeProgress('searching');
      await executeRecommendations(text);

      recsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  } catch (err) {
    console.error('Know Your Schemes flow failed:', err);
    document.getElementById('recs-loading-state').classList.add('hidden');
    document.getElementById('recs-empty-state').classList.remove('hidden');
    alert(err.message);
  } finally {
    state.isBusy = false;
    btn.disabled = false;
    btn.classList.remove('is-loading');
    setIntakeProgress(null);
  }
}

function renderProfileSummary(profile) {
  const box = document.getElementById('profile-summary-box');
  const chips = document.getElementById('profile-summary-chips');
  if (!box || !chips) return;

  const js = getJSLabels();
  const fields = [
    { key: 'age', icon: '🎂', fmt: v => `${v} ${js.yrs_unit}` },
    { key: 'gender', icon: '👤', fmt: v => titleCase(v) },
    { key: 'state', icon: '📍', fmt: v => titleCase(v) },
    { key: 'occupation', icon: '💼', fmt: v => titleCase(String(v).replace(/_/g, ' ')) },
    { key: 'annual_income', icon: '💰', fmt: v => `${formatINR(v)} ${js.per_year}` },
    { key: 'household_annual_income', icon: '🏠', fmt: v => `${formatINR(v)} ${js.per_year} (${js.household_unit})` },
    { key: 'land_ownership', icon: '🌾', fmt: v => (v === true ? js.owns_land : (v === false ? js.no_land : null)) },
    { key: 'education_level', icon: '🎓', fmt: v => titleCase(String(v).replace(/_/g, ' ')) },
    { key: 'social_category', icon: '🏷️', fmt: v => String(v).toUpperCase() },
    { key: 'area_of_residence', icon: '🏘️', fmt: v => titleCase(v) }
  ];

  chips.innerHTML = '';
  fields.forEach(({ key, icon, fmt }) => {
    const val = profile ? profile[key] : undefined;
    if (val === undefined || val === null || val === '') return;
    const label = fmt(val);
    if (!label) return;
    const chip = document.createElement('span');
    chip.className = 'profile-chip';
    chip.textContent = `${icon} ${label}`;
    chips.appendChild(chip);
  });

  box.classList.toggle('hidden', chips.children.length === 0);
}

const MISSING_FIELD_CONFIG = {
  age: {
    icon: '🎂',
    labels: {
      en: 'Add Age', hi: 'उम्र बताएं', ta: 'வயதை சேர்க்க', bn: 'বয়স যোগ করুন',
      te: 'వయస్సు తెలపండి', mr: 'वय सांगा', gu: 'ઉંમર જણાવો', pa: 'ਉਮਰ ਦੱਸੋ',
      kn: 'ವಯಸ್ಸು ತಿಳಿಸಿ', ml: 'പ്രായം ചേർക്കുക', or: 'ବୟସ ଯୋଡନ୍ତୁ', hinglish: 'Age batayein'
    },
    prompt: {
      en: 'Please enter your age in years (e.g. 25):',
      hi: 'कृपया अपनी सही उम्र (साल में) बताएं (उदा. 25):',
      ta: 'உங்கள் சரியான வயதை குறிப்பிடவும் (எ.கா. 25):',
      bn: 'আপনার বয়স উল্লেখ করুন (যেমন ২৫):',
      te: 'మీ వయస్సును తెలపండి (ఉదా. 25):',
      mr: 'आपले वय सांगा (उदा. 25):',
      gu: 'તમારી ઉંમર જણાવો (દા.ત. 25):',
      pa: 'ਆਪਣੀ ਉਮਰ ਦੱਸੋ (ਜਿਵੇਂ 25):',
      kn: 'ನಿಮ್ಮ ವಯಸ್ಸನ್ನು ತಿಳಿಸಿ (ಉದಾ. 25):',
      ml: 'നിങ്ങളുടെ പ്രായം വ്യക്തമാക്കുക (ഉദാ. 25):',
      or: 'ଆପଣଙ୍କ ବୟସ ଉଲ୍ଲେଖ କରନ୍ତୁ (ଯଥା 25):',
      hinglish: 'Kripya apni age (saal me) batayein (e.g. 25):'
    },
    format: ans => `Age: ${ans.replace(/\D/g, '') || ans}`
  },
  state: {
    icon: '📍',
    labels: {
      en: 'Select State', hi: 'राज्य बताएं', ta: 'மாநிலம் சேர்க்க', bn: 'রাজ্য যোগ করুন',
      te: 'రాష్ట్రం తెలపండి', mr: 'राज्य सांगा', gu: 'રાજ્ય જણાવો', pa: 'ਰਾਜ ਦੱਸੋ',
      kn: 'ರಾಜ್ಯ ತಿಳಿಸಿ', ml: 'സംസ്ഥാനം വ്യക്തമാക്കുക', or: 'ରାଜ୍ୟ ଯୋଡନ୍ତୁ', hinglish: 'State batayein'
    },
    prompt: {
      en: 'Which Indian state or UT do you live in? (e.g. Uttar Pradesh, Bihar, Tamil Nadu):',
      hi: 'आप किस राज्य के निवासी हैं? (जैसे उत्तर प्रदेश, बिहार, राजस्थान):',
      ta: 'நீங்கள் எந்த மாநிலத்தை சேர்ந்தவர்? (எ.கா. தமிழ்நாடு):',
      bn: 'আপনি কোন রাজ্যের বাসিন্দা? (যেমন পশ্চিমবঙ্গ, বিহার):',
      te: 'మీరు ఏ రాష్ట్రానికి చెందినవారు? (ఉదా. ఆంధ్రప్రదేశ్, తెలంగాణ):',
      mr: 'तुम्ही कोणत्या राज्याचे रहिवासी आहात? (उदा. महाराष्ट्र):',
      gu: 'તમે કયા રાજ્યના રહેવાસી છો? (દા.ત. ગુજરાત):',
      pa: 'ਤੁਸੀਂ ਕਿਸ ਰਾਜ ਦੇ ਵਸਨੀਕ ਹੋ? (ਜਿਵੇਂ ਪੰਜਾਬ):',
      kn: 'ನೀವು ಯಾವ ರಾಜ್ಯದ ನಿವಾಸಿ? (ಉದಾ. ಕರ್ನಾಟಕ):',
      ml: 'നിങ്ങൾ ഏത് സംസ്ഥാനത്തിലെ താമസക്കാരനാണ്? (ഉദാ. കേരളം):',
      or: 'ଆପଣ କେଉଁ ରାଜ୍ୟର ବାସିନ୍ଦା? (ଯଥା ଓଡ଼ିଶା):',
      hinglish: 'Aap kis state / rajya ke niwasi hain? (e.g. Uttar Pradesh, Bihar):'
    },
    format: ans => `State: ${ans}`
  },
  annual_income: {
    icon: '💰',
    labels: {
      en: 'Add Income (₹0 if none)', hi: 'आय बताएं (शून्य है तो 0)', ta: 'வருமானம் (இல்லை எனில் 0)', bn: 'বার্ষিক আয় (আয় না থাকলে ০)',
      te: 'ఆదాయం (లేకపోతే 0)', mr: 'उत्पन्न (नसल्यास 0)', gu: 'આવક જણાવો (ન હોય તો 0)', pa: 'ਸਾਲਾਨਾ ਆਮਦਨ (ਨਹੀਂ ਤਾਂ 0)',
      kn: 'ಆದಾಯ ತಿಳಿಸಿ (ಇಲ್ಲದಿದ್ದರೆ 0)', ml: 'വരുമാനം (ഇല്ലെങ്കിൽ 0)', or: 'ଆୟ ଉଲ୍ଲେଖ କରନ୍ତୁ (ନଥିଲେ 0)', hinglish: 'Income batayein (0 if none)'
    },
    prompt: {
      en: 'What is your annual income in rupees? (Enter 0 if you have no income):',
      hi: 'आपकी वार्षिक आय कितनी है? (यदि कोई आय नहीं है तो 0 लिखें):',
      ta: 'உங்கள் ஆண்டு வருமானம் எவ்வளவு? (வருமானம் இல்லை என்றால் 0 எனக் குறிப்பிடவும்):',
      bn: 'আপনার বার্ষিক আয় কত টাকা? (কোনো আয় না থাকলে ০ লিখুন):',
      te: 'మీ వార్షిక ఆదాయం ఎంత? (ఆదాయం లేకపోతే 0 అని నమోదు చేయండి):',
      mr: 'आपले वार्षिक उत्पन्न किती आहे? (उत्पन्न नसल्यास 0 लिहा):',
      gu: 'તમારી વાર્ષિક આવક કેટલી છે? (આવક ન હોય તો 0 લખો):',
      pa: 'ਤੁਹਾਡੀ ਸਾਲਾਨਾ ਆਮਦਨ ਕਿੰਨੀ ਹੈ? (ਜੇਕਰ ਨਹੀਂ ਹੈ ਤਾਂ 0 ਲਿਖੋ):',
      kn: 'ನಿಮ್ಮ ವಾರ್ಷಿಕ ಆದಾಯ ಎಷ್ಟು? (ಆದಾಯವಿಲ್ಲದಿದ್ದರೆ 0 ನಮೂದಿಸಿ):',
      ml: 'നിങ്ങളുടെ വാർഷിക വരുമാനം എത്രയാണ്? (ഇല്ലെങ്കിൽ 0 നൽകുക):',
      or: 'ଆପଣଙ୍କ ବାର୍ଷିକ ଆୟ କେତେ? (ନଥିଲେ 0 ଲେଖନ୍ତୁ):',
      hinglish: 'Aapki annual income kitni hai? (Koi kamai nahi hai toh 0 likhein):'
    },
    format: ans => {
      const trimmed = ans.trim().toLowerCase();
      if (['0', 'zero', 'nil', 'none', 'shunya', 'nahi', 'no'].includes(trimmed)) {
        return 'Annual income: 0 rupees (No income)';
      }
      return `Annual income: ${ans} rupees`;
    }
  },
  occupation: {
    icon: '💼',
    labels: {
      en: 'Add Occupation', hi: 'व्यवसाय बताएं', ta: 'தொழில் சேர்க்க', bn: 'পেশা যোগ করুন',
      te: 'వృత్తి తెలపండి', mr: 'वयवसाय सांगा', gu: 'વ્યવસાય જણાવો', pa: 'ਕਿੱਤਾ ਦੱਸੋ',
      kn: 'ವೃತ್ತಿ ತಿಳಿಸಿ', ml: 'തൊഴിൽ വ്യക്തമാക്കുക', or: 'ବୃତ୍ତି ଯୋଡନ୍ତୁ', hinglish: 'Occupation batayein'
    },
    prompt: {
      en: 'What do you do for work or studies? (For example: student, farmer, daily worker, artisan, or homemaker)',
      hi: 'आप क्या काम करते हैं या पढ़ाई करते हैं? (जैसे: छात्र, किसान, दैनिक मजदूर, कारीगर या गृहणी)',
      ta: 'நீங்கள் என்ன வேலை அல்லது படிப்பு செய்கிறீர்கள்? (எடுத்துக்காட்டாக: மாணவர், விவசாயி, தினசரி தொழிலாளி, கைவினைஞர் அல்லது இல்லத்தரசி)',
      bn: 'আপনি কি কাজ বা পড়াশোনা করেন? (যেমন: ছাত্র, কৃষক, দিনমজুর, কারিগর বা গৃহিণী)',
      te: 'మీరు ఏ పని లేదా చదువు చేస్తున్నారు? (ఉదాహరణకు: విద్యార్థి, రైతు, దినసరి కూలీ, చేతివృత్తి పనివారు లేదా గృహిణి)',
      mr: 'तुम्ही काय काम किंवा शिक्षण करता? (उदा: विद्यार्थी, शेतकरी, रोजंदारी मजूर, कारागीर किंवा गृहिणी)',
      gu: 'તમે શું કામ અથવા અભ્યાસ કરો છો? (દાખલા તરીકે: વિદ્યાર્થી, ખેડૂત, દૈનિક મજૂર, કારીગર અથવા ગૃહિણી)',
      pa: 'ਤੁਸੀਂ ਕੀ ਕੰਮ ਜਾਂ ਪੜ੍ਹਾਈ ਕਰਦੇ ਹੋ? (ਜਿਵੇਂ: ਵਿਦਿਆਰਥੀ, ਕਿਸਾਨ, ਦਿਹਾੜੀਦਾਰ ਮਜ਼ਦੂਰ, ਕਾਰੀਗਰ ਜਾਂ ਘਰੇਲੂ ਔਰਤ)',
      kn: 'ನೀವು ಏನು ಕೆಲಸ ಅಥವಾ ವ್ಯಾಸಂಗ ಮಾಡುತ್ತಿದ್ದೀರಿ? (ಉದಾಹರಣೆಗೆ: ವಿದ್ಯಾರ್ಥಿ, ರೈತ, ದಿನಗೂಲಿ ಕಾರ್ಮಿಕ, ಕುಶಲಕರ್ಮಿ ಅಥವಾ ಗೃಹಿಣಿ)',
      ml: 'നിങ്ങൾ എന്ത് ജോലിയോ പഠനമോ ആണ് ചെയ്യുന്നത്? (ഉദാഹരണത്തിന്: വിദ്യാർത്ഥി, കർഷകൻ, ദിവസവേതനക്കാരൻ, കരകൗശല വിദഗ്ധൻ അല്ലെങ്കിൽ വീട്ടമ്മ)',
      or: 'ଆପଣ କ’ଣ କାମ କିମ୍ବା ପାଠ ପଢ଼ୁଛନ୍ତି? (ଯଥା: ଛାତ୍ର, କୃଷକ, ଦିନମଜୁରିଆ, କାରିଗର କିମ୍ବା ଗୃହିଣୀ)',
      hinglish: 'Aap kya kaam ya padhai karte hain? (Jaise: student, kisan, daily worker, karigar ya homemaker/grihani)'
    },
    format: ans => `Occupation: ${ans}`
  }
};

function renderClarifications(result) {
  const clarBox = document.getElementById('clarification-box');
  const clarChips = document.getElementById('clarification-chips');
  const textarea = document.getElementById('citizen-story-input');
  if (!clarBox || !clarChips) return;

  const missingFields = result.missing_fields || result.missing_mandatory_fields || [];
  const questions = result.follow_up_questions || [];

  if (result.mandatory_fields_present && missingFields.length === 0 && questions.length === 0) {
    clarBox.classList.add('hidden');
    return;
  }

  clarChips.innerHTML = '';
  const langKey = state.languageCode || 'en';

  // 1. Render interactive tap-chips for specific missing parameters
  missingFields.forEach(field => {
    const cfg = MISSING_FIELD_CONFIG[field];
    if (!cfg) return;

    const label = (cfg.labels && cfg.labels[langKey]) || cfg.labels['en'] || field;
    const promptText = (cfg.prompt && cfg.prompt[langKey]) || cfg.prompt['en'];

    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'clarification-chip';
    chip.textContent = `${cfg.icon} ${label}`;
    chip.title = `Click to enter ${field}`;
    chip.addEventListener('click', () => {
      const answer = prompt(promptText);
      if (answer && answer.trim()) {
        const formatted = cfg.format(answer.trim());
        const current = textarea.value.trim();
        const combined = current ? `${current}. ${formatted}` : formatted;
        textarea.value = combined;
        runKnowYourSchemes(combined);
      }
    });
    clarChips.appendChild(chip);
  });

  // 2. Render conversational question chips
  questions.forEach(q => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'clarification-chip';
    chip.textContent = `❓ ${q}`;
    chip.addEventListener('click', () => {
      const answer = prompt(q);
      if (answer && answer.trim()) {
        const current = textarea.value.trim();
        const combined = current ? `${current}. ${answer.trim()}` : answer.trim();
        textarea.value = combined;
        runKnowYourSchemes(combined);
      }
    });
    clarChips.appendChild(chip);
  });

  if (clarChips.children.length > 0) {
    clarBox.classList.remove('hidden');
  } else {
    clarBox.classList.add('hidden');
  }
}

// ── 6. Recommendations ───────────────────────────────────────────────────────
function setupRecommendationEvents() {
  const catFilterContainer = document.getElementById('category-filter-container');
  const sortSelect = document.getElementById('recs-sort-select');
  const ineligibleBtn = document.getElementById('ineligible-toggle-btn');

  catFilterContainer.addEventListener('click', (e) => {
    const pill = e.target.closest('.cat-pill');
    if (!pill) return;
    catFilterContainer.querySelectorAll('.cat-pill').forEach(b => b.classList.remove('active'));
    pill.classList.add('active');
    state.selectedCategory = pill.getAttribute('data-category');
    renderRecommendationCards();
  });

  if (sortSelect) {
    sortSelect.addEventListener('change', (e) => {
      state.sortOrder = e.target.value;
      renderRecommendationCards();
    });
  }

  ineligibleBtn.addEventListener('click', () => {
    state.showIneligible = !state.showIneligible;
    renderRecommendationCards();
  });

  document.getElementById('recs-grid').addEventListener('click', (e) => {
    const moreBtn = e.target.closest('.btn-know-more');
    if (moreBtn) {
      openSchemeModal(moreBtn.getAttribute('data-id'));
    }
  });
  document.getElementById('recs-grid').addEventListener('change', (e) => {
    const cb = e.target.closest('.jan-compare-input');
    if (cb) {
      toggleCompare(cb.getAttribute('data-id'), cb.checked, cb);
    }
  });
}

async function executeRecommendations(userText) {
  const loadingState = document.getElementById('recs-loading-state');
  const profile = state.extractedProfile || {};
  const hasProfile = Object.keys(profile).length > 0;

  const recs = await postJSON('/recommend', {
    profile: hasProfile ? profile : undefined,
    text: hasProfile ? undefined : userText,
    user_query: userText || undefined,
    top_k: 12
  });

  state.recommendations = Array.isArray(recs) ? recs : [];
  state.showIneligible = false;
  loadingState.classList.add('hidden');
  renderRecommendationCards();
}

function getEligibilityTag(status) {
  const js = getJSLabels();
  const key = (status || '').toLowerCase();
  if (key === 'eligible') return { cls: 'eligible', label: js.elig_tags.eligible };
  if (key === 'unmapped_criteria') return { cls: 'likely', label: js.elig_tags.likely };
  if (key === 'ineligible') return { cls: 'ineligible', label: js.elig_tags.ineligible };
  return { cls: 'incomplete', label: js.elig_tags.incomplete };
}

function isIneligible(rec) {
  return (rec.eligibility_status || '').toLowerCase() === 'ineligible';
}

function getRecommendation(schemeId) {
  return (state.recommendations || []).find(r => r.scheme_id === schemeId) || null;
}

function renderRecommendationCards() {
  const grid = document.getElementById('recs-grid');
  const emptyState = document.getElementById('recs-empty-state');
  const ineligibleRow = document.getElementById('ineligible-toggle-row');
  const ineligibleBtn = document.getElementById('ineligible-toggle-btn');
  const js = getJSLabels();

  if (!state.recommendations || state.recommendations.length === 0) {
    grid.classList.add('hidden');
    ineligibleRow.classList.add('hidden');
    emptyState.classList.remove('hidden');
    return;
  }

  const byCategory = state.recommendations.filter(rec => {
    if (state.selectedCategory === 'all') return true;
    return (rec.category || '').toLowerCase().includes(state.selectedCategory.toLowerCase());
  });

  const sorter = (a, b) => {
    if (state.sortOrder === 'passed-desc') return (b.passed_criteria_count || 0) - (a.passed_criteria_count || 0);
    if (state.sortOrder === 'name-asc') return (a.scheme_name || '').localeCompare(b.scheme_name || '');
    return (b.final_score || 0) - (a.final_score || 0);
  };

  const primary = byCategory.filter(r => !isIneligible(r)).sort(sorter);
  const ineligible = byCategory.filter(isIneligible).sort(sorter);
  const visible = state.showIneligible ? primary.concat(ineligible) : primary;

  emptyState.classList.add('hidden');
  grid.classList.remove('hidden');
  grid.innerHTML = '';

  if (visible.length === 0) {
    const t = UI_TRANSLATIONS[state.languageCode] || UI_TRANSLATIONS['en'];
    grid.innerHTML = `<div class="empty-state-box" style="grid-column: 1/-1;"><p>${escapeHtml(t.recs_empty_title)}</p></div>`;
  } else {
    visible.forEach(scheme => grid.appendChild(buildSchemeCard(scheme)));
  }

  if (ineligible.length > 0) {
    ineligibleBtn.textContent = state.showIneligible
      ? js.hide_ineligible
      : `${js.show_ineligible_prefix} (${ineligible.length})`;
    ineligibleRow.classList.remove('hidden');
  } else {
    ineligibleRow.classList.add('hidden');
  }
}

function buildSchemeCard(scheme) {
  const js = getJSLabels();
  const tag = getEligibilityTag(scheme.eligibility_status);
  const isCompared = state.selectedForCompare.has(scheme.scheme_id);
  const matchScore = Math.round(scheme.final_score || 0);

  const amount = scheme.benefit_amount ? String(scheme.benefit_amount).trim() : '';
  const benefitType = scheme.benefit_type || (scheme.benefit_summary || '').split(':')[0] || 'Welfare Assistance';
  const periodLabel = amount ? formatBenefitPeriod(scheme.benefit_period, amount) : '';
  const headline = amount || benefitType;
  const isLong = headline.length > 18;

  const card = document.createElement('article');
  card.className = `jan-card status-${tag.cls}`;
  card.innerHTML = `
    <div class="jan-card-top">
      <span class="jan-status-tag ${tag.cls}">${escapeHtml(tag.label)}</span>
      <span class="badge-cat">${escapeHtml(scheme.category || 'General')}</span>
    </div>
    <div class="jan-benefit ${amount ? '' : 'textual'} ${isLong ? 'long' : ''}">
      <span class="jan-benefit-amount">${escapeHtml(headline)}</span>
      ${periodLabel ? `<span class="jan-benefit-period">${escapeHtml(periodLabel)}</span>` : ''}
    </div>
    ${amount ? `<div class="jan-benefit-type">${escapeHtml(benefitType)}</div>` : ''}
    <h3 class="jan-scheme-name">${escapeHtml(scheme.scheme_name)}</h3>
    <div class="jan-card-meta">
      <span>${escapeHtml(scheme.level || 'Central')}${scheme.state ? ' · ' + escapeHtml(scheme.state) : ''}</span>
      <span class="jan-match" title="Overall match score">★ ${matchScore}%</span>
    </div>
    <div class="jan-card-actions">
      <button type="button" class="btn btn-know-more" data-id="${escapeHtml(scheme.scheme_id)}">
        📖 ${escapeHtml(js.know_more)}
      </button>
      <label class="jan-compare-check ${isCompared ? 'checked' : ''}">
        <input type="checkbox" class="jan-compare-input" data-id="${escapeHtml(scheme.scheme_id)}" ${isCompared ? 'checked' : ''}>
        <span>⚖️ ${escapeHtml(js.compare)}</span>
      </label>
    </div>
  `;
  return card;
}

function formatBenefitPeriod(period, amountText) {
  if (/year|annum|month|annual|वर्ष|माह/i.test(amountText || '')) return '';
  const js = getJSLabels();
  if (period === 'year') return js.per_year;
  if (period === 'month') return js.per_month;
  if (period === 'one_time') return js.one_time;
  return '';
}

// ── 7. Comparison: floating bar + matrix ─────────────────────────────────────
function setupCompareEvents() {
  document.getElementById('execute-compare-btn').addEventListener('click', executeCompareRequest);
  document.getElementById('export-csv-btn').addEventListener('click', exportCompareCsv);
  document.getElementById('print-compare-btn').addEventListener('click', () => window.print());
  document.getElementById('clear-compare-btn').addEventListener('click', () => {
    state.selectedForCompare.clear();
    syncCompareUI();
  });
  document.getElementById('close-compare-btn').addEventListener('click', () => {
    document.getElementById('compare-section').classList.add('hidden');
    document.getElementById('recommendations-section').scrollIntoView({ behavior: 'smooth' });
  });
  document.getElementById('chips-list').addEventListener('click', (e) => {
    const removeBtn = e.target.closest('.chip-remove-btn');
    if (removeBtn) {
      state.selectedForCompare.delete(removeBtn.getAttribute('data-id'));
      syncCompareUI();
    }
  });
  syncCompareUI();
}

function toggleCompare(schemeId, checked, inputEl) {
  if (checked) {
    if (state.selectedForCompare.size >= MAX_COMPARE) {
      if (inputEl) inputEl.checked = false;
      return;
    }
    state.selectedForCompare.add(schemeId);
  } else {
    state.selectedForCompare.delete(schemeId);
  }
  syncCompareUI();
}

function syncCompareUI() {
  const bar = document.getElementById('compare-float-bar');
  const chipsContainer = document.getElementById('chips-list');
  const countEl = document.getElementById('compare-count');
  const executeBtn = document.getElementById('execute-compare-btn');
  const hint = document.getElementById('compare-float-hint');
  const count = state.selectedForCompare.size;

  countEl.textContent = count;
  executeBtn.disabled = count < 2;
  hint.classList.toggle('hidden', count >= 2);
  bar.classList.toggle('hidden', count === 0);
  document.body.classList.toggle('has-compare-bar', count > 0);

  chipsContainer.innerHTML = '';
  state.selectedForCompare.forEach(id => {
    const rec = getRecommendation(id);
    const name = rec ? rec.scheme_name : id;
    const chip = document.createElement('span');
    chip.className = 'scheme-chip';
    chip.title = name;
    chip.innerHTML = `<span class="scheme-chip-name">${escapeHtml(shortName(name))}</span>
      <button type="button" class="chip-remove-btn" title="Remove" aria-label="Remove ${escapeHtml(name)}" data-id="${escapeHtml(id)}">×</button>`;
    chipsContainer.appendChild(chip);
  });

  document.querySelectorAll('.jan-compare-input').forEach(cb => {
    const on = state.selectedForCompare.has(cb.getAttribute('data-id'));
    cb.checked = on;
    const label = cb.closest('.jan-compare-check');
    if (label) label.classList.toggle('checked', on);
  });
}

async function executeCompareRequest() {
  const ids = Array.from(state.selectedForCompare);
  if (ids.length < 2) return;

  const section = document.getElementById('compare-section');
  const tableWrapper = document.getElementById('compare-table-wrapper');
  const loading = document.getElementById('compare-loading');
  const exportBtn = document.getElementById('export-csv-btn');
  const printBtn = document.getElementById('print-compare-btn');

  section.classList.remove('hidden');
  tableWrapper.classList.add('hidden');
  loading.classList.remove('hidden');
  section.scrollIntoView({ behavior: 'smooth', block: 'start' });

  try {
    const data = await postJSON('/compare', { scheme_ids: ids, language: state.currentLanguage });
    state.comparisonData = data;
    renderComparisonTable(data.schemes || []);
    tableWrapper.classList.remove('hidden');
    exportBtn.disabled = false;
    printBtn.disabled = false;
  } catch (err) {
    alert(err.message);
  } finally {
    loading.classList.add('hidden');
  }
}

function renderComparisonTable(schemes) {
  const thead = document.getElementById('compare-thead');
  const tbody = document.getElementById('compare-tbody');
  const js = getJSLabels();

  let headerHtml = '<tr><th>Feature Matrix</th>';
  schemes.forEach(s => {
    headerHtml += `<th><strong>${escapeHtml(s.scheme_name)}</strong><br><span style="font-family:var(--font-mono);font-size:0.75rem;color:#0f766e;">[${escapeHtml(s.scheme_id)}]</span></th>`;
  });
  headerHtml += '</tr>';
  thead.innerHTML = headerHtml;

  const features = [
    { label: 'Category & Level', getter: s => escapeHtml(`${s.category} (${s.level})`) },
    { label: 'Benefit Type & Amount', getter: s => `<strong>${escapeHtml(s.benefit_type)}</strong>: ${escapeHtml(s.benefit_amount)}` },
    { label: 'Key Eligibility', getter: s => escapeHtml(s.key_eligibility || '-') },
    { label: 'Required Documents', getter: s => escapeHtml((s.key_documents && s.key_documents.length) ? s.key_documents.join(', ') : 'None listed') },
    { label: 'Application Mode', getter: s => escapeHtml(s.application_mode) },
    {
      label: 'Details',
      getter: s => `<button type="button" class="btn btn-know-more btn-sm" data-compare-open="${escapeHtml(s.scheme_id)}">📖 ${escapeHtml(js.know_more)}</button>`
    }
  ];

  let bodyHtml = '';
  features.forEach(f => {
    bodyHtml += `<tr><td style="font-weight:600;background:#f8fafc;">${escapeHtml(f.label)}</td>`;
    schemes.forEach(s => { bodyHtml += `<td>${f.getter(s)}</td>`; });
    bodyHtml += '</tr>';
  });
  tbody.innerHTML = bodyHtml;

  tbody.querySelectorAll('[data-compare-open]').forEach(btn => {
    btn.addEventListener('click', () => openSchemeModal(btn.getAttribute('data-compare-open')));
  });
}

function exportCompareCsv() {
  if (!state.comparisonData || !state.comparisonData.schemes) return;
  const schemes = state.comparisonData.schemes;
  const q = v => `"${String(v === null || v === undefined ? '' : v).replace(/"/g, '""')}"`;

  const csvRows = [];
  csvRows.push(['Feature', ...schemes.map(s => `${s.scheme_name} [${s.scheme_id}]`)].map(q).join(','));
  const rows = [
    ['Category & Level', ...schemes.map(s => `${s.category} (${s.level})`)],
    ['Benefit', ...schemes.map(s => `${s.benefit_type}: ${s.benefit_amount}`)],
    ['Key Eligibility', ...schemes.map(s => s.key_eligibility || '')],
    ['Documents Required', ...schemes.map(s => (s.key_documents || []).join('; '))],
    ['Application Mode', ...schemes.map(s => s.application_mode)],
    ['Official Portal', ...schemes.map(s => s.official_portal || '')]
  ];
  rows.forEach(row => csvRows.push(row.map(q).join(',')));

  const blob = new Blob(['\uFEFF' + csvRows.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', `SchemeSaarthi_Comparison_${Date.now()}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ── 8. In-App Scheme Detail Modal ("Know More") ──────────────────────────────
function setupModalEvents() {
  const modal = document.getElementById('scheme-modal');

  modal.addEventListener('click', (e) => {
    if (e.target.closest('[data-close-modal]')) closeSchemeModal();
  });

  document.addEventListener('keydown', (e) => {
    if (modal.classList.contains('hidden')) return;
    if (e.key === 'Escape') {
      closeSchemeModal();
    } else if (e.key === 'Tab') {
      trapFocus(e, modal.querySelector('.scheme-modal-panel'));
    }
  });

  document.getElementById('modal-apply-btn').addEventListener('click', handleApplyNow);
}

function trapFocus(e, container) {
  const focusables = Array.from(container.querySelectorAll(
    'button:not([disabled]), [href], input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])'
  )).filter(el => el.offsetParent !== null);
  if (focusables.length === 0) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault();
    last.focus();
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault();
    first.focus();
  }
}

function closeSchemeModal() {
  const modal = document.getElementById('scheme-modal');
  modal.classList.add('hidden');
  document.body.classList.remove('modal-open');
  state.activeSchemeId = null;
  state.activeApplyUrl = null;
  if (state.lastFocusedEl && typeof state.lastFocusedEl.focus === 'function') {
    state.lastFocusedEl.focus();
  }
}

async function openSchemeModal(schemeId) {
  if (!schemeId) return;
  const modal = document.getElementById('scheme-modal');
  const rec = getRecommendation(schemeId);

  state.lastFocusedEl = document.activeElement;
  state.activeSchemeId = schemeId;
  state.activeApplyUrl = null;

  document.getElementById('modal-scheme-id').textContent = `[${schemeId}]`;
  document.getElementById('modal-scheme-title').textContent = rec ? rec.scheme_name : schemeId;
  document.getElementById('modal-scheme-category').textContent = rec ? (rec.category || 'General') : '…';
  document.getElementById('modal-scheme-authority').textContent = rec ? formatAuthority(rec.level, rec.state) : '';
  renderModalStatusBanner(rec ? rec.eligibility_status : null);

  document.getElementById('modal-benefit-amount').textContent = rec && rec.benefit_amount ? rec.benefit_amount : '…';
  document.getElementById('modal-benefit-type').textContent = rec && rec.benefit_type ? rec.benefit_type : '';
  document.getElementById('modal-benefit-details').innerHTML = '<li class="modal-loading-line">…</li>';
  document.getElementById('modal-eligibility-summary').textContent = '';
  document.getElementById('modal-eligibility-table').innerHTML = '<div class="modal-loading-line">…</div>';
  document.getElementById('modal-documents').innerHTML = '<li class="modal-loading-line">…</li>';
  document.getElementById('modal-app-mode').textContent = '';
  document.getElementById('modal-app-steps').innerHTML = '';
  resetModalQA();
  setApplyButton(rec ? rec.official_portal : null, true);

  modal.classList.remove('hidden');
  document.body.classList.add('modal-open');
  document.getElementById('scheme-modal-body').scrollTop = 0;
  modal.querySelector('.scheme-modal-header .icon-close-btn').focus();

  const lang = encodeURIComponent(state.currentLanguage || 'English');
  const [detailRes, guidanceRes, eligibilityRes] = await Promise.allSettled([
    apiJSON(`/scheme/${encodeURIComponent(schemeId)}`),
    apiJSON(`/scheme/${encodeURIComponent(schemeId)}/guidance?language=${lang}`),
    postJSON('/eligibility/check', {
      scheme_id: schemeId,
      profile: state.extractedProfile || {},
      language: state.currentLanguage
    })
  ]);

  if (state.activeSchemeId !== schemeId) return;

  const detail = detailRes.status === 'fulfilled' ? detailRes.value : null;
  const guidance = guidanceRes.status === 'fulfilled' ? guidanceRes.value : null;
  const eligibility = eligibilityRes.status === 'fulfilled' ? eligibilityRes.value : null;

  if (detail) {
    document.getElementById('modal-scheme-title').textContent = detail.scheme_name;
    document.getElementById('modal-scheme-category').textContent = detail.category || 'General';
    document.getElementById('modal-scheme-authority').textContent = formatAuthority(detail.level, detail.state);
  }

  renderModalBenefits(detail, rec);
  renderModalEligibility(eligibility, eligibilityRes.status === 'rejected' ? eligibilityRes.reason : null);
  renderModalDocuments(detail, guidance);
  renderModalApplication(detail, guidance);

  const portal = (detail && detail.official_portal) || (guidance && guidance.portal_url) || (rec && rec.official_portal) || null;
  setApplyButton(portal, false);
}

function formatAuthority(level, stateName) {
  const js = getJSLabels();
  const lvl = (level || 'Central').toLowerCase();
  if (lvl.startsWith('state')) {
    return `${js.state_govt}${stateName ? ' — ' + stateName : ''}`;
  }
  return js.central_govt;
}

function renderModalStatusBanner(status) {
  const banner = document.getElementById('modal-status-banner');
  if (!status) {
    banner.className = 'modal-status-banner hidden';
    banner.textContent = '';
    return;
  }
  const tag = getEligibilityTag(status);
  banner.className = `modal-status-banner ${tag.cls}`;
  banner.textContent = tag.label;
}

function renderModalBenefits(detail, rec) {
  const amountEl = document.getElementById('modal-benefit-amount');
  const typeEl = document.getElementById('modal-benefit-type');
  const list = document.getElementById('modal-benefit-details');

  const amount = (detail && detail.benefit_amount) || (rec && rec.benefit_amount) || '';
  const type = (detail && detail.benefit_type) || (rec && rec.benefit_type) || '';
  const period = rec ? formatBenefitPeriod(rec.benefit_period, amount) : '';

  amountEl.textContent = amount ? `${amount}${period ? ' ' + period : ''}` : (type || '—');
  typeEl.textContent = amount ? type : '';

  const items = [];
  if (detail && Array.isArray(detail.benefit_details)) items.push(...detail.benefit_details);
  if (detail && detail.benefit_disbursal) items.push(`Disbursal: ${detail.benefit_disbursal}`);

  list.innerHTML = '';
  items.forEach(txt => {
    const li = document.createElement('li');
    li.innerHTML = formatMarkdownAnswer(txt).replace(/^<br>•\s*/, '');
    list.appendChild(li);
  });
}

function renderModalEligibility(data, error) {
  const container = document.getElementById('modal-eligibility-table');
  const summaryEl = document.getElementById('modal-eligibility-summary');
  const js = getJSLabels();

  if (!data) {
    container.innerHTML = `<div class="modal-error-line">${error ? escapeHtml(error.message) : ''}</div>`;
    return;
  }

  renderModalStatusBanner(data.overall_status);
  summaryEl.textContent = data.summary || '';

  const statusMap = {
    passed: { cls: 'pass', label: js.crit_met },
    failed: { cls: 'fail', label: js.crit_not_met },
    missing: { cls: 'missing', label: js.crit_missing },
    unmapped: { cls: 'unmapped', label: js.crit_verify }
  };

  const rows = [
    ...(data.passed_criteria || []).map(c => ({ ...c, s: 'passed' })),
    ...(data.failed_criteria || []).map(c => ({ ...c, s: 'failed' })),
    ...(data.missing_criteria || []).map(c => ({ ...c, s: 'missing' })),
    ...(data.unmapped_criteria || []).map(c => ({ ...c, s: 'unmapped' }))
  ];

  if (rows.length === 0) {
    container.innerHTML = '';
    return;
  }

  container.innerHTML = `
    <div class="table-scroll">
      <table class="audit-table jan-audit-table">
        <thead>
          <tr>
            <th>${escapeHtml(js.th_status)}</th>
            <th>${escapeHtml(js.th_criterion)}</th>
            <th>${escapeHtml(js.th_required)}</th>
            <th>${escapeHtml(js.th_value)}</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(item => {
            const st = statusMap[item.s];
            return `<tr>
              <td><span class="badge-status ${st.cls}">${escapeHtml(st.label)}</span></td>
              <td><strong>${escapeHtml(item.criterion_name || item.field)}</strong></td>
              <td>${escapeHtml(item.required_condition || '-')}</td>
              <td>${escapeHtml(item.user_provided_value || '-')}</td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;
}

function renderModalDocuments(detail, guidance) {
  const list = document.getElementById('modal-documents');
  const docs = (detail && detail.documents_required && detail.documents_required.length)
    ? detail.documents_required
    : ((guidance && guidance.documents_required) || []);

  list.innerHTML = '';
  docs.forEach((doc, idx) => {
    const id = `doc-check-${idx}`;
    const li = document.createElement('li');
    li.innerHTML = `<label for="${id}"><input type="checkbox" id="${id}"> <span>${escapeHtml(doc)}</span></label>`;
    list.appendChild(li);
  });
}

function renderModalApplication(detail, guidance) {
  const modeEl = document.getElementById('modal-app-mode');
  const stepsEl = document.getElementById('modal-app-steps');
  const js = getJSLabels();
  const mode = (guidance && guidance.application_mode) || (detail && detail.application_mode) || 'Offline';
  const isOnline = /online/i.test(mode);

  modeEl.innerHTML = `<span class="app-mode-pill ${isOnline ? 'online' : 'offline'}">${
    escapeHtml(isOnline ? js.online_mode : js.offline_mode)
  }</span>`;

  const steps = (guidance && guidance.steps) || [];
  stepsEl.innerHTML = '';
  steps.forEach(step => {
    const li = document.createElement('li');
    li.textContent = step;
    stepsEl.appendChild(li);
  });
  if (guidance && guidance.guardrail_notice) {
    const note = document.createElement('li');
    note.className = 'muted step-note';
    note.textContent = `ℹ️ ${guidance.guardrail_notice}`;
    stepsEl.appendChild(note);
  }
}

// ── 9. "Apply Now" — validated external redirect ─────────────────────────────
function isTrustedGovHost(hostname) {
  return /(^|\.)(gov\.in|nic\.in)$/i.test(hostname || '');
}

function setApplyButton(url, loading) {
  const btn = document.getElementById('modal-apply-btn');
  const disclaimer = document.getElementById('modal-apply-disclaimer');
  const js = getJSLabels();
  let safeUrl = null;

  if (url) {
    try {
      const parsed = new URL(url);
      if (parsed.protocol === 'https:' || parsed.protocol === 'http:') safeUrl = parsed.href;
    } catch (e) {
      safeUrl = null;
    }
  }

  state.activeApplyUrl = safeUrl;
  btn.disabled = !safeUrl;

  if (safeUrl) {
    const host = new URL(safeUrl).hostname;
    btn.title = safeUrl;
    disclaimer.innerHTML = `${escapeHtml(js.apply_disclaimer)} <span class="apply-host ${isTrustedGovHost(host) ? 'trusted' : 'untrusted'}">🔗 ${escapeHtml(host)}</span>`;
  } else if (loading) {
    btn.title = '';
    disclaimer.textContent = js.apply_disclaimer;
  } else {
    btn.title = '';
    disclaimer.textContent = js.no_portal_disclaimer;
  }
}

function handleApplyNow() {
  const url = state.activeApplyUrl;
  if (!url) return;

  let parsed;
  try {
    parsed = new URL(url);
  } catch (e) {
    return;
  }
  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    return;
  }

  if (!isTrustedGovHost(parsed.hostname)) {
    const ok = confirm(`${parsed.hostname}`);
    if (!ok) return;
  }

  const a = document.createElement('a');
  a.href = parsed.href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}

// ── 10. Embedded Document Q&A (/scheme/{id}/qa) ──────────────────────────────
function setupQAEvents() {
  const submitBtn = document.getElementById('qa-submit-btn');
  const inputEl = document.getElementById('qa-question-input');
  const citationsToggle = document.getElementById('citations-toggle-btn');

  document.querySelectorAll('.qq-pill').forEach(pill => {
    pill.addEventListener('click', () => {
      const q = pill.getAttribute('data-question');
      if (q) {
        inputEl.value = q;
        executeSchemeQA();
      }
    });
  });

  submitBtn.addEventListener('click', executeSchemeQA);
  inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') executeSchemeQA();
  });

  const toggleCitations = () => {
    const list = document.getElementById('citations-list');
    const isHidden = list.classList.contains('hidden');
    list.classList.toggle('hidden');
    citationsToggle.classList.toggle('open', isHidden);
  };
  citationsToggle.addEventListener('click', toggleCitations);
  citationsToggle.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      toggleCitations();
    }
  });
}

function resetModalQA() {
  document.getElementById('qa-question-input').value = '';
  document.getElementById('qa-result-box').classList.add('hidden');
  document.getElementById('citations-list').classList.add('hidden');
  document.getElementById('citations-toggle-btn').classList.remove('open');
}

async function executeSchemeQA() {
  const inputEl = document.getElementById('qa-question-input');
  const submitBtn = document.getElementById('qa-submit-btn');
  const schemeId = state.activeSchemeId;
  const question = inputEl.value.trim();

  if (!schemeId) return;
  if (!question) {
    inputEl.focus();
    return;
  }

  const t = UI_TRANSLATIONS[state.languageCode] || UI_TRANSLATIONS['en'];
  submitBtn.disabled = true;
  submitBtn.textContent = t.qa_btn_searching || 'Searching Docs...';

  try {
    const data = await postJSON(`/scheme/${encodeURIComponent(schemeId)}/qa`, {
      question,
      language: state.currentLanguage || 'Auto'
    });
    if (state.activeSchemeId === schemeId) renderQAResult(data);
  } catch (err) {
    alert(err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<span>${escapeHtml(t.qa_btn || 'Ask Document')}</span>`;
  }
}

function renderQAResult(data) {
  const resultBox = document.getElementById('qa-result-box');
  const guardrailBanner = document.getElementById('qa-guardrail-banner');
  const guardrailText = document.getElementById('qa-guardrail-text');
  const answerTextEl = document.getElementById('qa-answer-text');
  const citationsCountEl = document.getElementById('citations-count');
  const citationsListEl = document.getElementById('citations-list');

  resultBox.classList.remove('hidden');

  if (data.guardrail_notice) {
    guardrailBanner.classList.remove('hidden');
    guardrailText.textContent = data.guardrail_notice;
  } else {
    guardrailBanner.classList.add('hidden');
  }

  answerTextEl.innerHTML = formatMarkdownAnswer(data.answer);

  const citations = data.citations || [];
  const excerpts = data.excerpts || [];
  citationsCountEl.textContent = citations.length + excerpts.length;
  citationsListEl.innerHTML = '';

  citations.forEach(c => {
    const div = document.createElement('div');
    div.className = 'citation-item';
    const isUrl = /^https?:\/\//i.test(c);
    if (isUrl) {
      const a = document.createElement('a');
      a.href = c;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = `📜 ${c}`;
      div.appendChild(a);
    } else {
      div.textContent = `📜 ${c}`;
    }
    citationsListEl.appendChild(div);
  });

  excerpts.forEach(ex => {
    const div = document.createElement('div');
    div.className = 'citation-item';
    div.textContent = `“${ex}”`;
    citationsListEl.appendChild(div);
  });

  if (typeof data.confidence_score === 'number') {
    const meta = document.createElement('div');
    meta.className = 'citation-meta';
    meta.textContent = `Semantic match: ${data.confidence_score.toFixed(2)}`;
    citationsListEl.appendChild(meta);
  }
}

// ── Utility Functions ────────────────────────────────────────────────────────
function formatMarkdownAnswer(text) {
  if (!text) return '';
  let formatted = escapeHtml(text);
  formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  formatted = formatted.replace(/(?:^|\n)\s*[-*•]\s+(.*)/g, '<br>• $1');
  return formatted;
}

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function titleCase(str) {
  return String(str || '').replace(/\w\S*/g, w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase());
}

function formatINR(val) {
  const n = Number(val);
  if (!isFinite(n)) return String(val);
  return '₹' + n.toLocaleString('en-IN');
}

function shortName(name) {
  const s = String(name || '');
  const paren = s.match(/\(([^)]{2,20})\)\s*$/);
  if (paren) return paren[1];
  return s.length > 28 ? s.slice(0, 26) + '…' : s;
}
