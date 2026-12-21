import re


LANGUAGE_ACK = {
    "en": "I’ll reply in English.",
    "ta": "இனி தமிழில் பதிலளிக்கிறேன்.",
    "ta-Latn": "Inime Tanglish-la badhil solren.",
}


# A one-turn language request is distinct from a persistent preference.
def requested_language(text):
    if re.search(r"\btamil in english(?: letters| script)?\b", text, re.I):
        return "ta-Latn"
    target = re.search(
        r"\b(?:in|into|use|speak|prefer|switch to)\s+(english|tamil|th?anglish)\b"
        r"|\b(english|tamil|th?anglish)[ -](?:la|le)\b|தமிழில்|ஆங்கிலத்தில்|தங்கிலிஷில்",
        text, re.I,
    )
    if target:
        name = (target[1] or target[2] or target[0]).casefold()
        if name in {"english", "ஆங்கிலத்தில்"}:
            return "en"
        return "ta" if name in {"tamil", "தமிழில்"} else "ta-Latn"
    return None


def language(text, previous="en"):
    if target := requested_language(text):
        return target
    if re.search(r"in English|ஆங்கிலத்தில்", text, re.I):
        return "en"
    if re.search(r"தங்கிலி|tanglish|thanglish|tamil in english", text, re.I):
        return "ta-Latn"
    if re.search(r"[\u0b80-\u0bff]|in tamil", text, re.I):
        return "ta"
    if re.search(
        r"\b(izhakkalai?|pochu|evlo|evvalavu|evalo|evvalo|edhu|endha|sonna|sonnen|enoda|ennoda|izhappu|nashtam|thogai|thethi|neram|pannunga|nethu|netru|innaiku|indru|kaalai|maalai|roobai|izhandhen|izhanthen|marubadi|thirumba|adhu|adha|naan|maathunga|mathunga|panniten|pannala|epdi|eppadi|pugaar|pukar|enga|enna|panradhu|pannanum|aatharam|sollu|sollunga|vanakkam|vanakam)\b",
        text,
        re.I,
    ):
        return "ta-Latn"
    if re.search(
        r"(?:^|[.!?]\s+)(?:how|which|what|where|when|can (?:you|i)|should i|change category|actually|someone|i have|i received)\b",
        text.strip(),
        re.I,
    ):
        return "en"
    return previous if previous in {"en", "ta", "ta-Latn"} else "en"


# Short fallback summaries for the reviewed English catalog. Used only for exact
# catalog/source matches. Source titles and destination URLs remain verbatim.
LOCAL = {
    "report": (
        "அதிகாரப்பூர்வ இணையதளத்தில் பொருத்தமான புகார் வகையைத் தேர்ந்தெடுக்கவும். மொபைல் சரிபார்ப்பை அங்கே மட்டுமே செய்யவும்.",
        "Official portal-la unga sambavathukku poruthamaana complaint option-ai therndhedunga. Mobile verification-ai ange mattum seiyunga.",
    ),
    "track": (
        "ஒப்புகை எண்ணைச் சேமிக்கவும். கண்காணிக்கக்கூடிய புகாருக்கு, இணையதளத்தில் உள்நுழைந்து அந்த எண்ணுடன் நிலையைப் பார்க்கவும்.",
        "Acknowledgement number-ai vechukkonga. Track panna mudiyura complaint-na portal-la sign in panni andha number vechu status paarunga.",
    ),
    "evidence": (
        "சம்பவத்தின் தேதி, நேரம், விவரங்கள், ஆதாரங்களைத் தயாராக வையுங்கள். பண மோசடிக்கு வங்கி பெயர், தொகை, பரிமாற்ற தேதி மற்றும் குறிப்பு எண் உதவும். அடையாள ஆவணங்களை அதிகாரப்பூர்வ தளத்தில் மட்டுமே வழங்கவும்.",
        "Sambava thethi, neram, vivaram, aatharam ellam thayaar pannunga. Panam mosadikku bank peyar, thogai, transfer thethi, reference number udhavum. ID documents-ai official portal-la mattum kudunga.",
    ),
    "financial": (
        "இந்தியாவில் பண மோசடி எனச் சந்தேகித்தால் உடனே 1930 எண்ணை அழைக்கவும்.",
        "India-la panam mosadi-nu sandhegam irundha udane 1930-ku call pannunga.",
    ),
    "submit": (
        "விவரங்களைச் சரிபார்த்து நீங்களே புகாரைச் சமர்ப்பிக்கவும். உறுதிப்படுத்தும் செய்தியைப் பார்க்கவும்.",
        "Vivaram sariyaa irukka-nu paarthu neengale complaint-ai submit pannunga. Confirmation message-ai paarunga.",
    ),
    "bank": (
        "வங்கியின் அதிகாரப்பூர்வ வழியில் உடனே தொடர்பு கொள்ளவும்.",
        "Unga bank-ai official channel moolama udane thodarbu kollunga.",
    ),
    "danger": (
        "இந்தியாவில் உடனடி உடல் ஆபத்து இருந்தால் 112 எண்ணை அழைக்கவும்.",
        "India-la udanadi udal aabathu irundha 112-ku call pannunga.",
    ),
    "mistake": (
        "உங்கள் யுபிஐ செயலி அல்லது வங்கியில் பரிமாற்றச் சிக்கலைத் தெரிவிக்கவும். குறிப்பு எண்ணை வைத்திருங்கள்.",
        "UPI app illai bank-kitta transfer prachanaiyai sollunga. Reference number-ai vechukkonga.",
    ),
    "phishing": (
        "சந்தேகமான இணைப்புகளைத் திறக்க வேண்டாம். நம்பகமான வழியில் செய்தியைச் சரிபார்க்கவும்.",
        "Sandhegamaana link-ai thirakkaadheenga. Nambagamaana vazhiyil message-ai verify pannunga.",
    ),
    "google": (
        "Google கணக்கு மீட்பைப் பயன்படுத்தவும். அறிமுகமற்ற சாதனங்களின் அணுகலை நீக்கவும்.",
        "Google recovery-ai use pannunga. Theriyaadha device access-ai neekkunga.",
    ),
    "microsoft": (
        "Microsoft உள்நுழைவு உதவியைப் பயன்படுத்தவும். கடவுச்சொல்லை மாற்றும் முன் சாதனத்தைச் சோதிக்கவும்.",
        "Microsoft sign-in helper-ai use pannunga. Password maathura munnaadi device-ai scan pannunga.",
    ),
    "instagram": (
        "Instagram கணக்கை மீட்க அதன் அதிகாரப்பூர்வ இணைப்பில் உள்ள வழிமுறைகளைப் பின்பற்றவும்.",
        "Instagram account-ai meetka official link-la irukkura steps-ai pinpatrunga.",
    ),
    "facebook": (
        "Facebook கணக்கு மீட்பில் உங்களுக்குப் பொருத்தமான சிக்கலைத் தேர்ந்தெடுக்கவும்.",
        "Facebook recovery-la unga access prachanaiyai therndhedunga.",
    ),
    "whatsapp": (
        "ஆதாரத்தில் உள்ள WhatsApp மீட்பு வழியைப் பயன்படுத்தவும். அதிகாரப்பூர்வ சேவையில் மட்டுமே சரிபார்க்கவும்.",
        "Source-la irukkura WhatsApp recovery vazhiyai use pannunga. Official service-la mattum verification seiyunga.",
    ),
    "malware": (
        "பாதிக்கப்பட்ட சாதனத்தைத் தனிமைப்படுத்தி நம்பகமான தொழில்நுட்ப உதவியை நாடவும்.",
        "Baadhikkappatta device-ai thaniyaa vechu nambagamaana IT udhaviya naadunga.",
    ),
    "identitylaw": (
        "பிரிவு 66C அடையாளத் திருட்டைப் பற்றியது. உங்கள் சூழ்நிலைக்கு சட்ட ஆலோசகரை அணுகவும்.",
        "Section 66C adaiyaala thiruttu pathiyadhu. Unga soozhnilaikku satta aalosagarai anugunga.",
    ),
}

BOUNDARY = {
    "en": "I can help with cybercrime incidents, evidence and reporting. Which part would you like help with?",
    "ta": "இணையக் குற்றம், ஆதாரங்கள், புகார் அளித்தல் குறித்து உதவ முடியும். எந்தப் பகுதியில் உதவி வேண்டும்?",
    "ta-Latn": "Cybercrime, aatharam, pugaar pathi udhava mudiyum. Endha vishayathula udhavi venum?",
}

QUESTIONS_LOCAL = {
    "description": (
        "என்ன நடந்தது என்று ரகசிய விவரங்களைச் சேர்க்காமல் சொல்ல முடியுமா?",
        "Ragasiya vivarangal illaama enna nadandhuchu-nu solla mudiyuma?",
    ),
    "category": (
        "எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?",
        "Idhu endha vagai sambavam-nu ninaikkireenga?",
    ),
    "occurredAt": (
        "இது சுமார் எப்போது நடந்தது? தெரியாவிட்டால் தவிர்க்கலாம்.",
        "Idhu sumaar eppo nadandhuchu? Theriyaavittaal skip pannalaam.",
    ),
    "financialLoss": (
        "சுமார் எத்தனை ரூபாய் இழப்பு ஏற்பட்டது? தெரியாவிட்டால் தவிர்க்கலாம்.",
        "Sumaar eththanai roobai izhappu? Theriyaavittaal skip pannalaam.",
    ),
    "transactionAuthorized": (
        "இந்தப் பரிமாற்றத்திற்கு நீங்கள் அனுமதி அளித்தீர்களா?",
        "Indha transfer-ku neenga anumadhi kudutheengala?",
    ),
    "accountAccessible": (
        "அந்தக் கணக்கை இப்போதும் அணுக முடியுமா?",
        "Andha account-ai ippavum access panna mudiyudha?",
    ),
    "platform": (
        "எந்தச் செயலி அல்லது சேவையில் இது நடந்தது?",
        "Endha app illa service-la idhu nadandhuchu?",
    ),
    "suspects": (
        "சந்தேகத்திற்குரிய நபர் பற்றி பகிர விரும்பும் விவரம் உள்ளதா? தவிர்க்கலாம்.",
        "Sandhegappadum nabar pathi pagira virumbura vivaram irukka? Skip pannalaam.",
    ),
    "actionsTaken": (
        "பாதுகாப்பிற்காக இதுவரை என்ன செய்தீர்கள்?",
        "Paadhugaappukkaaga idhuvarai enna senjeenga?",
    ),
    "evidenceReferences": (
        "உங்களிடம் என்ன ஆதாரம் உள்ளது? ரகசிய விவரங்கள் வேண்டாம்.",
        "Ungakitta enna aatharam irukku? Ragasiya vivarangal vendaam.",
    ),
}
NOTICE_LOCAL = {
    "Contact your bank": (
        LOCAL["bank"][0] + " OTP, PIN அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம். அறிக்கைக்காகக் காத்திருக்க வேண்டாம்.",
        LOCAL["bank"][1] + " OTP, PIN, password share pannaadheenga. Report-ku kaathirukkaadheenga.",
    ),
    "If you face immediate danger": (
        "உடனடி ஆபத்து இருந்தால் உள்ளூர் அவசர உதவியை நாடுங்கள். மிரட்டல் செய்திகளைப் பாதுகாக்கவும்.",
        "Udanadi aabathu irundha local emergency udhaviya naadunga. Mirattal messages-ai paadhugaanga.",
    ),
    "Use the provider": (
        "நம்பகமான சாதனத்தில் அதிகாரப்பூர்வ மீட்பு வழியைப் பயன்படுத்தவும். கணக்கை அணுகும் சாதனங்களைச் சரிபார்க்கவும்.",
        "Nambagamaana device-la official recovery vazhiyai use pannunga. Account access irukkura devices-ai paarunga.",
    ),
    "There are no confirmed document": (
        "ஆவணத்தின் விவரங்கள் இன்னும் உறுதி செய்யப்படவில்லை. பிரித்தெடுத்த விவரங்களை முதலில் சரிபார்க்கவும்.",
        "Document vivarangal innum confirm aagala. Edutha vivarangalai mudhalil paarunga.",
    ),
    "The document date is unconfirmed": (
        "ஆவணத்தின் தேதி உறுதியாகவில்லை. தெரிந்தால் காலவரிசைக்காக அதை உறுதிப்படுத்தலாம்.",
        "Document thethi confirm aagala. Therinja timeline-kkaaga confirm pannalaam.",
    ),
    "For a balance check": (
        "இருப்புத் தொகையை அறிய வங்கியின் அதிகாரப்பூர்வ செயலியைப் பயன்படுத்தவும்.",
        "Balance paakka bank-oda official app-ai use pannunga.",
    ),
    "You can continue": (
        "சம்பவ விவரங்களைத் தொடரலாம் அல்லது ஆதாரம், புகார் குறித்து கேட்கலாம்.",
        "Sambava vivarangalai thodaralaam illa aatharam, pugaar pathi ketkalaam.",
    ),
    "Your details are ready": (
        "உங்கள் விவரங்களை இப்போது சரிபார்த்து திருத்தலாம்.",
        "Unga vivarangalai ippo paarthu thiruthalaam.",
    ),
    "Several categories": (
        "பல வகைகள் பொருந்தலாம். முதலில் எந்தச் சம்பவத்தைப் பற்றி பேச விரும்புகிறீர்கள்?",
        "Pala vagaigal porundhalaam. Mudhalil endha sambavam pathi pesa virumbureenga?",
    ),
}


def local_notice(notice, ctx):
    from app.agent.questions import QUESTIONS
    from app.agent.detector import CATEGORIES

    if ctx.language == "en":
        return notice
    index = 0 if ctx.language == "ta" else 1
    for key, question in QUESTIONS.items():
        if notice == question:
            return QUESTIONS_LOCAL[key][index]
    if notice.startswith("This may fit") and ctx.category in CATEGORIES:
        category = CATEGORIES[ctx.category]
        return (
            f"{category} என்ற வகை பொருந்தலாம். இதை உறுதி செய்ய அல்லது மாற்ற விரும்புகிறீர்களா?",
            f"{category} porundhalaam. Idhai confirm panreengala illa maathanuma?",
        )[index]
    for prefix, translations in NOTICE_LOCAL.items():
        if notice.startswith(prefix):
            return translations[index]
    prefix = "You confirmed these details from a document: "
    if notice.startswith(prefix):
        return (
            "ஆவணத்தில் நீங்கள் உறுதிப்படுத்திய விவரங்கள் — ",
            "Document-la neenga confirm panna vivarangal — ",
        )[index] + notice[len(prefix) :]
    return notice
