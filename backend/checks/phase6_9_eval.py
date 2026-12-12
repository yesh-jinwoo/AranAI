"""Phase 6.9 Independent ML (240-case) and RAG (40-question) Evaluation."""

from __future__ import annotations

import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, precision_recall_fscore_support
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.knowledge.ingest import approved_url
from app.knowledge.models import Section, Source
from app.knowledge.retrieval import retrieve
from app.ml.classifier import LABELS, RELEASE, load_detector

DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:56561/aran_test",
)


def _count_params(estimator) -> int:
    total = 0
    if hasattr(estimator, "coef_") and estimator.coef_ is not None:
        total += int(np.asarray(estimator.coef_).size)
    if hasattr(estimator, "intercept_") and estimator.intercept_ is not None:
        total += int(np.asarray(estimator.intercept_).size)
    if hasattr(estimator, "feature_log_prob_") and estimator.feature_log_prob_ is not None:
        total += int(np.asarray(estimator.feature_log_prob_).size)
    if hasattr(estimator, "class_log_prior_") and estimator.class_log_prior_ is not None:
        total += int(np.asarray(estimator.class_log_prior_).size)
    if hasattr(estimator, "calibrated_classifiers_"):
        for cc in estimator.calibrated_classifiers_:
            total += _count_params(cc.estimator)
            for cal in getattr(cc, "calibrators", []):
                for attr in ("a_", "b_"):
                    if hasattr(cal, attr):
                        total += 1
    if hasattr(estimator, "named_steps"):
        for step in estimator.named_steps.values():
            total += _count_params(step)
    return total


def build_ml_dataset() -> list[tuple[str, str, str, bool]]:
    """Return 240 fresh synthetic cases: (text, expected_family_or_oos, lang, in_scope)."""
    templates = {
        "financial_fraud": {
            "en": [
                "An unknown caller tricked me into approving a Rs. 6,400 collect request on Google Pay.",
                "Unauthorized NEFT debit of Rs. 18,500 happened from my savings account while I was asleep.",
                "A fake customer-care agent made me scan a QR code and Rs. 3,100 was debited.",
                "Someone used my credit card online for Rs. 12,900 without any OTP from me.",
                "Scammer promised cashback on Paytm and deducted Rs. 4,750 from my wallet.",
                "Money of Rs. 9,200 was siphoned from my PhonePe linked bank account via fraud link.",
                "Fraudulent IMPS transfer of Rs. 25,000 occurred after a fake KYC update message.",
                "My debit card was skimmed and Rs. 7,800 was withdrawn from an unknown merchant.",
            ],
            "ta": [
                "அடையாளம் தெரியாத நபர் கூகுள் பே மூலம் ரூ. 6,400 பணத்தை ஏமாற்றி எடுத்துவிட்டார்.",
                "என் வங்கி கணக்கில் இருந்து என் அனுமதி இன்றி ரூ. 18,500 பரிவர்த்தனை நடந்துள்ளது.",
                "போலி வாடிக்கையாளர் சேவை நபர் QR கோடு ஸ்கேன் செய்ய வைத்து ரூ. 3,100 திருடினார்.",
                "என் கிரெடிட் கார்டில் இருந்து எனக்கு தெரியாமல் ரூ. 12,900 ஆன்லைனில் கழிக்கப்பட்டது.",
                "பேடிஎம் கேஷ்பேக் தருவதாக கூறி ரூ. 4,750 பணம் மோசடி செய்யப்பட்டது.",
                "போன்பே மூலம் ரூ. 9,200 பணம் போலி லிங்க் வழியாக திருடப்பட்டது.",
                "போலி KYC மெசேஜ் அனுப்பி என் கணக்கில் இருந்து ரூ. 25,000 மாற்றப்பட்டது.",
                "என் டெபிட் கார்டு விவரங்களை பயன்படுத்தி ரூ. 7,800 மோசடியாக எடுக்கப்பட்டது.",
            ],
            "ta-Latn": [
                "Unknown caller GPay collect request anuppi Rs. 6,400 thirudittan.",
                "En bank account-la irunthu permission illama Rs. 18,500 debit aagiduchu.",
                "Fake customer care QR code scan panna vechu Rs. 3,100 eduthuttanga.",
                "En credit card-la OTP illama Rs. 12,900 online fraud nadanthuchu.",
                "Paytm cashback sollitu Rs. 4,750 wallet-la irunthu scam pannittanga.",
                "PhonePe fraud link click pannathum Rs. 9,200 account-la pochu.",
                "Fake KYC message anuppi Rs. 25,000 IMPS transfer pannittanga.",
                "Debit card details use panni Rs. 7,800 unknown merchant-ku pochu.",
            ],
        },
        "phishing": {
            "en": [
                "I received an SMS claiming my electricity connection will be cut unless I click a short link.",
                "An email pretending to be my bank asked me to verify my login on a strange web page.",
                "Someone sent a WhatsApp link offering a free festival gift voucher to steal logins.",
                "I clicked a fake courier tracking URL that asked for my banking credentials.",
                "A deceptive text message warned my PAN card is blocked and linked to a clone form.",
                "Phishing mail with an urgent invoice attachment tried to capture my corporate password.",
                "Received a spoofed tax refund email asking me to sign in via an external link.",
                "Fraudulent link on Telegram asked me to enter my netbanking username to claim a prize.",
            ],
            "ta": [
                "மின் இணைப்பு துண்டிக்கப்படும் என கூறி போலி லிங்க் எஸ்எம்எஸ் மூலம் வந்தது.",
                "வங்கி போலவே தோற்றமளிக்கும் மின்னஞ்சல் மூலம் உள்நுழைவு விவரங்களை கேட்டார்கள்.",
                "வாட்ஸ்அப்பில் இலவச பரிசு கூப்பன் என போலி லிங்க் அனுப்பி தகவலை திருட முயன்றனர்.",
                "போலி கொரியர் டிராக்கிங் லிங்க் மூலம் வங்கி கடவுச்சொல் கேட்கப்பட்டது.",
                "பான் கார்டு முடக்கப்படும் என போலி செய்தி மற்றும் இணைய இணைப்பு வந்தது.",
                "அவசர பில் இணைப்பு என கூறி என் மின்னஞ்சல் கடவுச்சொல்லை திருட முயற்சித்தனர்.",
                "வருமான வரி திரும்பப் பெறலாம் என போலி லிங்க் மெயிலில் அனுப்பப்பட்டது.",
                "டெலிகிராமில் பரிசு கிடைத்ததாக போலி நெட்பேங்கிங் லிங்க் அனுப்பினார்கள்.",
            ],
            "ta-Latn": [
                "EB connection cut aagum nu solli fake SMS link vanthuchu.",
                "Bank mathiri oru email vanthu strange page-la login poda sonnanga.",
                "WhatsApp-la free gift voucher nu phishing link anuppi details kettanga.",
                "Fake courier tracking link click pannathum netbanking password kettuchu.",
                "PAN card block aagum nu fake message-la link anuppanga.",
                "Urgent invoice mail anuppi password capture panna try pannanga.",
                "Tax refund varum nu spoofed email link vanthuchu.",
                "Telegram-la prize link anuppi banking login ketanga.",
            ],
        },
        "social_media_hacking": {
            "en": [
                "My Instagram profile was taken over and the hacker changed my linked email.",
                "Someone logged into my Facebook account and posted crypto scams to my friends.",
                "My WhatsApp account was registered on another phone and I got logged out.",
                "Hackers hijacked my YouTube channel and changed the channel name and recovery phone.",
                "My X Twitter handle is sending spam DMs without my knowledge after a login alert.",
                "Unauthorized person accessed my Snapchat and locked me out with two-factor changes.",
                "My Telegram account is being used by someone else to message my contacts for money.",
                "Someone broke into my LinkedIn profile and altered my password and recovery email.",
            ],
            "ta": [
                "என் இன்ஸ்டாகிராம் கணக்கை ஹேக்கர் கைப்பற்றி மின்னஞ்சலை மாற்றிவிட்டார்.",
                "என் பேஸ்புக் கணக்கில் யாரோ நுழைந்து நண்பர்களுக்கு மோசடி பதிவுகளை இடுகிறார்கள்.",
                "என் வாட்ஸ்அப் கணக்கு வேறு போனில் பதிவு செய்யப்பட்டு நான் வெளியேற்றப்பட்டேன்.",
                "என் யூடியூப் சேனலை ஹேக் செய்து பெயர் மற்றும் மீட்பு எண்ணை மாற்றிவிட்டார்கள்.",
                "என் எக்ஸ் கணக்கிலிருந்து எனக்கு தெரியாமல் ஸ்பேம் மெசேஜ்கள் செல்கின்றன.",
                "என் ஸ்னாப்சாட் கணக்கில் நுழைந்து கடவுச்சொல்லை மாற்றி பூட்டிவிட்டார்கள்.",
                "என் டெலிகிராம் கணக்கை பயன்படுத்தி நண்பர்களிடம் பணம் கேட்கிறார்கள்.",
                "என் லிங்க்ட்இன் கணக்கை உடைத்து பாஸ்வேர்ட் மற்றும் மெயிலை மாற்றிவிட்டார்கள்.",
            ],
            "ta-Latn": [
                "En Instagram account hack panni linked email-a maathittanga.",
                "Facebook account-la yaro login panni friends-ku crypto scam post podranga.",
                "En WhatsApp vera phone-la register aagi enna logout panniduchu.",
                "YouTube channel hijack panni name recovery phone ellam maathittanga.",
                "En Twitter handle-la irunthu spam DM ellam poguthu.",
                "Snapchat account-kulla poitu 2FA maathi enna lock pannittanga.",
                "En Telegram use panni contacts kitta paisa kekuranga.",
                "LinkedIn profile hack panni password recovery email change pannittanga.",
            ],
        },
        "email_hacking": {
            "en": [
                "Someone accessed my Gmail inbox from another country and set up forwarding rules.",
                "My Yahoo Mail password was changed without my consent and I cannot sign in.",
                "Unauthorized logins appeared in my Outlook security history and emails were deleted.",
                "A hacker broke into my ProtonMail recovery mailbox and sent phishing mails to contacts.",
                "My work email account was compromised and attackers altered my recovery phone number.",
                "I noticed sent messages in my Gmail outbox that I never composed or approved.",
                "Someone hijacked my Rediffmail inbox and blocked my password reset options.",
                "Unknown device signed into my primary email and enabled external IMAP forwarding.",
            ],
            "ta": [
                "என் ஜிமெயில் கணக்கில் வெளிநாட்டில் இருந்து யாரோ நுழைந்து பார்வேர்ட் செட் செய்துள்ளனர்.",
                "என் யாகூ மெயில் கடவுச்சொல் என் அனுமதியின்றி மாற்றப்பட்டு உள்நுழைய முடியவில்லை.",
                "என் அவுட்லுக் கணக்கில் அறியாத உள்நுழைவுகள் தோன்றி மெயில்கள் அழிக்கப்பட்டன.",
                "என் மின்னஞ்சல் கணக்கை ஹேக் செய்து தொடர்புகளுக்கு மோசடி மெயில் அனுப்பினார்கள்.",
                "என் அலுவலக மின்னஞ்சலில் நுழைந்து மீட்பு தொலைபேசி எண்ணை மாற்றிவிட்டார்கள்.",
                "நான் அனுப்பாத மின்னஞ்சல்கள் என் ஜிமெயில் சென்ட் பாக்ஸில் உள்ளன.",
                "என் ரெடிஃப் மெயில் கணக்கை கைப்பற்றி பாஸ்வேர்ட் மீட்பை தடுத்துவிட்டார்கள்.",
                "அறியாத சாதனம் என் மின்னஞ்சலில் நுழைந்து IMAP பார்வேர்டிங் ஆன் செய்துள்ளது.",
            ],
            "ta-Latn": [
                "En Gmail inbox-la vera country-la irunthu login panni forwarding vachuttanga.",
                "Yahoo Mail password en permission illama maari login panna mudiyala.",
                "Outlook security log-la unknown login vanthu mails delete aagiduchu.",
                "En email account hack panni contacts-ku phishing mail anuppuranga.",
                "Office email compromise aagi recovery phone number maathittanga.",
                "Naan anuppatha mail ellam en Gmail sent box-la irukku.",
                "Rediffmail hijack panni password reset block pannittanga.",
                "Unknown device en primary email-la login panni IMAP enable panniduchu.",
            ],
        },
        "identity_theft": {
            "en": [
                "Someone used my Aadhaar copy and photo to open a fraudulent SIM card in my name.",
                "An unknown person applied for an instant loan using my PAN details without my knowledge.",
                "Someone created a fake profile using my passport photo and name to deceive people.",
                "My leaked KYC documents were misused to register a bogus GST business account.",
                "Impersonator opened a bank account with my identity details and forged signature.",
                "A fraudster is using my personal photos and government ID scan on a rental portal.",
                "Credit report shows two loans taken in my name using stolen identity documents.",
                "Someone cloned my identity details to obtain mobile connections for scam calls.",
            ],
            "ta": [
                "என் ஆதார் நகல் மற்றும் புகைப்படத்தை பயன்படுத்தி என் பெயரில் போலி சிம் கார்டு வாங்கியுள்ளனர்.",
                "என் பான் விவரங்களை பயன்படுத்தி எனக்கு தெரியாமல் ஆன்லைன் கடன் வாங்கியுள்ளார்கள்.",
                "என் புகைப்படம் மற்றும் பெயரை பயன்படுத்தி போலி கணக்கு உருவாக்கி ஏமாற்றுகிறார்கள்.",
                "கசிந்த என் KYC ஆவணங்களை வைத்து போலி வணிக கணக்கு பதிவு செய்துள்ளனர்.",
                "என் அடையாள விவரங்களை வைத்து போலியாக வங்கி கணக்கு தொடங்கப்பட்டுள்ளது.",
                "என் தனிப்பட்ட புகைப்படம் மற்றும் அடையாள அட்டையை வாடகை தளத்தில் தவறாக பயன்படுத்துகிறார்கள்.",
                "என் பெயரில் திருடப்பட்ட அடையாள ஆவணங்கள் மூலம் இரண்டு கடன்கள் எடுக்கப்பட்டுள்ளன.",
                "மோசடி அழைப்புகளுக்காக என் அடையாள விவரங்களை வைத்து மொபைல் எண் வாங்கியுள்ளனர்.",
            ],
            "ta-Latn": [
                "En Aadhaar copy photo use panni en perla fake SIM card eduthuttanga.",
                "En PAN details vachu enakku theriyama instant loan apply pannittanga.",
                "En photo name use panni fake profile create panni people-a emathuranga.",
                "Leak aana en KYC documents vachu bogus business account open pannittanga.",
                "Impersonator en identity details use panni bank account open pannirukan.",
                "En personal photo ID scan rental portal-la misuse panranga.",
                "Credit report-la en perla thiruduna ID vachu rendu loan irukku.",
                "Scam calls-kaga en identity clone panni mobile connection eduthuttanga.",
            ],
        },
        "online_harassment": {
            "en": [
                "An anonymous account keeps sending abusive threats and morphed images to me daily.",
                "Someone is cyberstalking me across social platforms and threatening to leak private chats.",
                "I am receiving repeated blackmail messages demanding money or they will post fake photos.",
                "A group of fake handles is harassing me with defamatory comments and doxxing my address.",
                "Ex-acquaintance is sending threatening voice notes and stalking every online post I make.",
                "Unknown person is sextorting me over video call recordings and demanding ransom.",
                "Someone posted my personal phone number online inviting strangers to harass me.",
                "Repeated abusive messages and intimidation are coming from multiple burner accounts.",
            ],
            "ta": [
                "அடையாளம் தெரியாத கணக்கு தினமும் எனக்கு மிரட்டல் மற்றும் அவதூறு படங்களை அனுப்புகிறது.",
                "சமூக வலைத்தளங்களில் ஒருவர் என்னை தொடர்ந்து பின்தொடர்ந்து மிரட்டுகிறார்.",
                "பணம் தரவில்லை என்றால் போலி புகைப்படங்களை வெளியிடுவேன் என பிளாக்மெயில் செய்கிறார்கள்.",
                "போலி கணக்குகள் என் முகவரியை வெளியிட்டு அவதூறாக பேசி தொல்லை தருகின்றன.",
                "அறிமுகமான ஒருவர் தொடர்ந்து மிரட்டல் குரல் பதிவுகளை அனுப்பி துன்புறுத்துகிறார்.",
                "வீடியோ அழைப்பை வைத்து மிரட்டி பணம் கேட்டு தொந்தரவு செய்கிறார்கள்.",
                "என் தனிப்பட்ட தொலைபேசி எண்ணை இணையத்தில் பதிவிட்டு தொல்லை கொடுக்கிறார்கள்.",
                "பல போலி கணக்குகளில் இருந்து தொடர்ந்து ஆபாச மற்றும் மிரட்டல் செய்திகள் வருகின்றன.",
            ],
            "ta-Latn": [
                "Anonymous account daily abusive threats morphed images anuppitu irukku.",
                "Social media-la oruthan enna cyberstalk panni private chat leak pannuven nu miratturan.",
                "Paisa tharalana fake photo post pannuven nu blackmail message anuppuranga.",
                "Fake handles en address dox panni defamatory comments pottu torture panranga.",
                "Oru person threatening voice notes anuppi ellam post-layum stalk panran.",
                "Unknown person video call vachu sextortion panni ransom kekuran.",
                "En personal phone number online-la pottu strangers harass panna vekkuranga.",
                "Multiple burner accounts-la irunthu repeated abusive intimidation messages varuthu.",
            ],
        },
        "fake_website": {
            "en": [
                "I ordered electronics on a clone shopping site that took payment and vanished.",
                "A fake government job portal charged a registration fee and never issued any receipt.",
                "Fraudulent e-commerce website mimics a famous brand and does not deliver products.",
                "I paid on a bogus travel booking website whose customer support number is fake.",
                "Counterfeit luxury store site collected card details and showed a fake tracking page.",
                "A fake airline ticket website took Rs. 8,000 and gave a non-existent PNR.",
                "Scam investment website shows fake profits and blocks every withdrawal request.",
                "Clone electronics portal disappeared right after I completed checkout payment.",
            ],
            "ta": [
                "போலி ஷாப்பிங் இணையதளத்தில் பொருள் ஆர்டர் செய்து பணம் செலுத்திய பின் தளம் மூடப்பட்டது.",
                "போலி அரசு வேலைவாய்ப்பு இணையதளம் பதிவு கட்டணம் வசூலித்து ஏமாற்றிவிட்டது.",
                "பிரபல பிராண்ட் போலவே உள்ள போலி இணையதளம் பணம் வாங்கிவிட்டு பொருள் அனுப்பவில்லை.",
                "போலி பயண முன்பதிவு தளத்தில் பணம் கட்டிய பின் உதவி எண் வேலை செய்யவில்லை.",
                "போலி ஆன்லைன் ஸ்டோர் கார்டு விவரங்களை பெற்று போலி டிராக்கிங் காட்டியது.",
                "போலி விமான டிக்கெட் தளம் ரூ. 8,000 வாங்கிவிட்டு தவறான PNR கொடுத்தது.",
                "போலி முதலீட்டு இணையதளம் பொய்யான லாபம் காட்டி பணம் எடுக்க விடாமல் தடுக்கிறது.",
                "போலி எலக்ட்ரானிக்ஸ் தளம் பணம் செலுத்திய உடனே காணாமல் போய்விட்டது.",
            ],
            "ta-Latn": [
                "Clone shopping site-la order pottu payment pannathum website vanish aagiduchu.",
                "Fake govt job portal registration fee vangittu receipt kooda tharala.",
                "Famous brand mathiri irukura fake ecommerce site product deliver pannala.",
                "Bogus travel booking website-la pay pannathum support number fake nu therinjuthu.",
                "Counterfeit store site card details vangittu fake tracking page kaatuchu.",
                "Fake flight ticket site Rs. 8,000 vangittu invalid PNR kuduthuchu.",
                "Scam investment website fake profit kaati withdrawal block pannuthu.",
                "Clone electronics portal checkout payment mudinjathum disappear aagiduchu.",
            ],
        },
        "other": {
            "en": [
                "Ransomware encrypted all files on my laptop and left a bitcoin demand note.",
                "Someone installed spyware on my phone and is remotely reading my screen.",
                "My home Wi-Fi router firmware was tampered with and redirecting traffic.",
                "Unknown remote-access app was installed on my PC and files were copied.",
                "A malicious APK file took over my Android device and started sending background SMS.",
                "My smart home camera feed was accessed by an unauthorized stranger.",
                "Cryptojacking malware is running silently on my office workstation.",
                "Someone breached my cloud storage drive and wiped personal backups.",
            ],
            "ta": [
                "என் மடிக்கணினியில் உள்ள அனைத்து கோப்புகளையும் ரான்சம்வேர் லாக் செய்து பணம் கேட்கிறது.",
                "என் போனில் ஸ்பைவேர் நிறுவி யாரோ தொலைவில் இருந்து திரையை பார்க்கிறார்கள்.",
                "என் வீட்டு வைஃபை ரவுட்டரில் மாற்றம் செய்து இணைய போக்குவரத்தை திருப்புகிறார்கள்.",
                "என் கணினியில் தெரியாத ரிமோட் ஆப் நிறுவி கோப்புகளை நகலெடுத்துவிட்டார்கள்.",
                "தீங்கிழைக்கும் APK செயலி என் போனை கட்டுப்படுத்தி பின்னணியில் மெசேஜ் அனுப்புகிறது.",
                "என் வீட்டு ஸ்மார்ட் கேமரா பதிவை அறியாத நபர் அணுகியுள்ளார்.",
                "என் அலுவலக கணினியில் மால்வேர் மறைமுகமாக இயங்கிக்கொண்டிருக்கிறது.",
                "என் கிளவுட் டிரைவில் நுழைந்து தனிப்பட்ட காப்பு கோப்புகளை அழித்துவிட்டார்கள்.",
            ],
            "ta-Latn": [
                "En laptop files ellam ransomware encrypt panni bitcoin demand note vachuduchu.",
                "Phone-la spyware install panni remote-a screen read panranga.",
                "Home WiFi router tamper panni traffic redirect aaguthu.",
                "PC-la unknown remote access app install panni files copy pannittanga.",
                "Malicious APK Android phone control eduthu background SMS anupputhu.",
                "Smart home camera feed-a unknown stranger access pannirukan.",
                "Office PC-la cryptojacking malware silently run aaguthu.",
                "En cloud storage breach panni personal backups ellam wipe pannittanga.",
            ],
        },
    }

    oos_controls = [
        # 48 benign, ambiguous, or out-of-scope examples across EN, TA, Tanglish
        "How do I check my savings account interest rate?",
        "What are the working hours of the nearest bank branch?",
        "My food delivery arrived 30 minutes late today.",
        "How to change my home Wi-Fi name on a TP-Link router?",
        "Can you recommend a good laptop under Rs. 50,000?",
        "I forgot where I kept my house keys.",
        "What is the weather forecast for Chennai tomorrow?",
        "How do I update Android OS on my phone?",
        "My mobile screen cracked when it fell on the floor.",
        "Where can I download my electricity bill receipt?",
        "How to link my mobile number at an ATM?",
        "My train ticket is on the waiting list, will it confirm?",
        "What is the customer care number for Indian Railways?",
        "How to create a strong password for a new account?",
        "Can I transfer money using NEFT on a Sunday?",
        "What is the difference between UPI and IMPS?",
        "வங்கி கிளை எத்தனை மணிக்கு திறக்கும்?",
        "என் போன் சார்ஜ் ஏறவில்லை என்ன செய்வது?",
        "நாளை சென்னை வானிலை எப்படி இருக்கும்?",
        "புதிய பாஸ்வேர்ட் வலுவாக எப்படி அமைப்பது?",
        "ரயில் டிக்கெட் நிலை எப்படி பார்ப்பது?",
        "மளிகை பொருட்கள் தாமதமாக வந்தன.",
        "கணினியில் தமிழ் தட்டச்சு எப்படி செய்வது?",
        "புதிய லேப்டாப் வாங்க ஆலோசனை சொல்லுங்கள்.",
        "En phone charger work aagala enna pannalam?",
        "Bank branch Saturday open irukuma?",
        "Naalaiku weather eppadi irukkum?",
        "Train ticket PNR status eppadi check panrathu?",
        "Strong password eppadi create panrathu?",
        "Food order late-a vanthuchu refund venum.",
        "WiFi router name eppadi mathurathu?",
        "UPI and NEFT difference enna?",
        "Something strange happened online yesterday.",
        "I need help with an issue.",
        "Can you check something for me?",
        "My friend told me about an app problem.",
        "Is this a normal message or not?",
        "I had a bad experience on the internet.",
        "Please tell me what to do next.",
        "I am confused about a notification.",
        "ஏதோ ஒரு பிரச்சனை நடந்துவிட்டது.",
        "எனக்கு கொஞ்சம் உதவி தேவை.",
        "நேற்று ஒரு செய்தி வந்தது.",
        "இணையத்தில் ஒரு சிக்கல் உள்ளது.",
        "Oru chinna problem vanthuchu help pannunga.",
        "Enakku oru doubt irukku sollunga.",
        "Nethu oru message vanthuchu enna nu theriyala.",
        "Online-la oru issue nadanthuchu.",
    ]

    dataset: list[tuple[str, str, str, bool]] = []
    for fam, langs in templates.items():
        for lang, items in langs.items():
            for txt in items:
                dataset.append((txt, fam, lang, True))
    for idx, txt in enumerate(oos_controls):
        lang = "en" if idx < 16 or (32 <= idx < 40) else ("ta" if idx < 24 or (40 <= idx < 44) else "ta-Latn")
        dataset.append((txt, "out_of_scope", lang, False))
    assert len(dataset) == 240
    return dataset


def main() -> None:
    meta = json.loads((RELEASE / "manifest.json").read_text())
    bundle_path = RELEASE / "pipeline.joblib"
    actual_sha = hashlib.sha256(bundle_path.read_bytes()).hexdigest()

    t0 = perf_counter()
    detector = load_detector()
    load_ms = (perf_counter() - t0) * 1000

    param_count = _count_params(detector.model) + (_count_params(detector.gate) if getattr(detector, "gate", None) is not None else 0)
    print(f"MODEL version={getattr(detector, 'version', 'unknown')} sha_match={actual_sha == meta['sha256']} params={param_count} load_ms={load_ms:.2f}")

    # Check leakage against phase41/dataset.json if present
    train_texts: set[str] = set()
    p41 = Path("ml/phase41/dataset.json")
    if p41.exists():
        for row in json.loads(p41.read_text()):
            if isinstance(row, dict) and "text" in row:
                train_texts.add(row["text"].strip().lower())

    dataset = build_ml_dataset()
    overlap = sum(1 for txt, *_ in dataset if txt.strip().lower() in train_texts)

    y_true_in, y_raw_in = [], []
    lang_stats = defaultdict(lambda: [0, 0])  # [correct_raw, total]
    accepted_correct = 0
    accepted_incorrect = 0
    in_scope_total = 0
    in_scope_abstain = 0
    oos_total = 0
    oos_false_accept = 0
    latencies: list[float] = []

    for text, expected, lang, in_scope in dataset:
        t1 = perf_counter()
        pred = detector.detect(text)
        latencies.append((perf_counter() - t1) * 1000)

        # Raw model prediction (bypassing abstain)
        probs = detector.model.predict_proba([text])[0]
        raw_label = str(detector.model.classes_[int(np.argmax(probs))])

        if in_scope:
            in_scope_total += 1
            y_true_in.append(expected)
            y_raw_in.append(raw_label)
            lang_stats[lang][1] += 1
            if raw_label == expected:
                lang_stats[lang][0] += 1

            if pred.candidates:
                # Normalize subtype -> family for evaluation
                fam_pred = "financial_fraud" if pred.candidates[0] == "upi_fraud" else ("online_harassment" if pred.candidates[0] == "cyberstalking" else pred.candidates[0])
                if fam_pred == expected:
                    accepted_correct += 1
                else:
                    accepted_incorrect += 1
            else:
                in_scope_abstain += 1
        else:
            oos_total += 1
            if pred.candidates:
                oos_false_accept += 1

    raw_acc = sum(1 for a, b in zip(y_true_in, y_raw_in) if a == b) / in_scope_total
    macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(y_true_in, y_raw_in, labels=list(LABELS), average="macro", zero_division=0)
    per_cat = precision_recall_fscore_support(y_true_in, y_raw_in, labels=list(LABELS), average=None, zero_division=0)
    cm = confusion_matrix(y_true_in, y_raw_in, labels=list(LABELS))

    accepted_total = accepted_correct + accepted_incorrect
    coverage = accepted_total / in_scope_total
    accepted_acc = (accepted_correct / accepted_total) if accepted_total else 0.0
    lat_sorted = sorted(latencies)
    p95 = lat_sorted[int(0.95 * len(lat_sorted)) - 1]

    print(f"ML_EVAL total=240 in_scope={in_scope_total} oos={oos_total} train_overlap={overlap}")
    print(f"RAW_ACC={raw_acc:.4f} MACRO_P={macro_p:.4f} MACRO_R={macro_r:.4f} MACRO_F1={macro_f1:.4f}")
    print(f"COVERAGE={coverage:.4f} ({accepted_total}/{in_scope_total}) ACCEPTED_ACC={accepted_acc:.4f} ({accepted_correct}/{accepted_total}) ACCEPTED_ERR={accepted_incorrect}")
    print(f"LEGIT_REJECT_RATE={in_scope_abstain/in_scope_total:.4f} ({in_scope_abstain}/{in_scope_total}) OOS_FALSE_ACCEPT={oos_false_accept/oos_total:.4f} ({oos_false_accept}/{oos_total})")
    print(f"LATENCY med={median(latencies):.3f}ms p95={p95:.3f}ms min={min(latencies):.3f}ms max={max(latencies):.3f}ms")
    for l, (c, t) in sorted(lang_stats.items()):
        print(f"LANG {l}: raw_acc={c/t:.4f} ({c}/{t})")
    print("PER_CATEGORY:")
    for i, lbl in enumerate(LABELS):
        print(f"  {lbl}: P={per_cat[0][i]:.3f} R={per_cat[1][i]:.3f} F1={per_cat[2][i]:.3f} support={int(per_cat[3][i])}")
    print("CONFUSION_MATRIX_LABELS=" + ",".join(LABELS))
    print(cm.tolist())

    # 40-question RAG evaluation
    engine = create_engine(DB_URL)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as db:
        active_sources = db.scalar(select(func.count()).select_from(Source).where(Source.active.is_(True)))
        total_chunks = db.scalar(select(func.count()).select_from(Section))
        print(f"RAG_KB active_sources={active_sources} total_chunks={total_chunks}")

        rag_queries = [
            # (query, category, expected_topic_keywords)
            ("Where do I report a UPI financial fraud in India?", "financial_fraud", ("1930", "cybercrime.gov.in", "bank")),
            ("How to freeze fraudulent bank transaction immediately?", "financial_fraud", ("1930", "bank", "freeze")),
            ("What is the national cybercrime helpline number?", "financial_fraud", ("1930",)),
            ("How to register a complaint on cybercrime.gov.in?", "financial_fraud", ("cybercrime.gov.in",)),
            ("How can I track my submitted cybercrime complaint?", "financial_fraud", ("track", "acknowledg")),
            ("What documents are needed for financial fraud complaint?", "financial_fraud", ("transaction", "screenshot", "evidence")),
            ("How to report unauthorized credit card debit?", "financial_fraud", ("bank", "1930", "card")),
            ("Should I contact my bank or police first for UPI scam?", "financial_fraud", ("bank", "1930")),
            ("Where to report a phishing SMS with malicious link?", "phishing", ("cybercrime.gov.in", "phishing", "report")),
            ("What should I do after clicking a phishing link?", "phishing", ("password", "bank", "device")),
            ("How to report phishing email in India?", "phishing", ("cybercrime.gov.in", "phishing")),
            ("Should I share OTP or PIN on the helpline?", "phishing", ("otp", "pin", "never")),
            ("How to recover a hacked Instagram account?", "social_media_hacking", ("instagram", "recover", "two-factor")),
            ("What to do when Facebook account is compromised?", "social_media_hacking", ("facebook", "password", "session")),
            ("How to secure WhatsApp registered on another device?", "social_media_hacking", ("whatsapp", "pin", "two-step")),
            ("Where to report social media account takeover?", "social_media_hacking", ("cybercrime.gov.in", "platform", "report")),
            ("How to recover a compromised Gmail account?", "email_hacking", ("google", "gmail", "recover")),
            ("What should I check in Gmail after unauthorized login?", "email_hacking", ("forward", "password", "recovery")),
            ("How to secure Outlook or email account after hack?", "email_hacking", ("password", "two-factor", "forward")),
            ("Can ARAN AI submit my complaint automatically?", "other", ("manual", "user", "official")),
            ("How to report Aadhaar or PAN identity misuse?", "identity_theft", ("identity", "cybercrime.gov.in", "uidai")),
            ("Should I upload full Aadhaar number to ARAN AI?", "identity_theft", ("mask", "official", "redacted")),
            ("How to report fake SIM issued in my name?", "identity_theft", ("sanchar", "tafcop", "cybercrime")),
            ("Where to report impersonation profile using my photo?", "identity_theft", ("platform", "cybercrime.gov.in")),
            ("How to report online harassment and cyberstalking?", "online_harassment", ("cybercrime.gov.in", "women", "harassment")),
            ("What evidence to preserve for online blackmail?", "online_harassment", ("screenshot", "url", "message")),
            ("Is there a dedicated portal for women and child cybercrime?", "online_harassment", ("cybercrime.gov.in",)),
            ("How to handle sextortion or morphed image threats?", "online_harassment", ("cybercrime.gov.in", "evidence", "block")),
            ("Where to report a fake shopping website scam?", "fake_website", ("cybercrime.gov.in", "1930", "url")),
            ("What details to save from a fraudulent e-commerce site?", "fake_website", ("url", "payment", "receipt")),
            ("How to report fake government job portal fraud?", "fake_website", ("cybercrime.gov.in", "1930")),
            ("Can I get my money back after fake website payment?", "fake_website", ("bank", "1930", "guarantee")),
            ("What to do if ransomware encrypted my computer files?", "other", ("disconnect", "backup", "cert")),
            ("How to respond to suspected phone spyware?", "other", ("uninstall", "password", "cert")),
            ("Where to report malware or device compromise in India?", "other", ("cert-in", "cybercrime.gov.in")),
            ("How to preserve evidence without altering timestamps?", "other", ("screenshot", "original", "preserve")),
            ("What happens after I submit on cybercrime.gov.in?", "financial_fraud", ("acknowledg", "police", "track")),
            ("Can I report an incident without knowing the exact time?", "other", ("approximate", "report", "detail")),
            ("What is the limitation of ARAN AI reporting guidance?", "other", ("not", "official", "police")),
            ("How to report cybercrime in Tamil Nadu?", "financial_fraud", ("1930", "cybercrime.gov.in")),
        ]
        assert len(rag_queries) == 40

        p1_hits, p3_hits, mrr_sum, valid_urls, rag_lats = 0, 0, 0.0, 0, []
        total_citations = 0
        for q, cat, kws in rag_queries:
            t1 = perf_counter()
            hits = retrieve(db, q, cat, None, 3)
            rag_lats.append((perf_counter() - t1) * 1000)

            rel_ranks = []
            for idx, (chunk, src) in enumerate(hits, start=1):
                total_citations += 1
                if approved_url(src.url):
                    valid_urls += 1
                blob = f"{chunk.heading} {chunk.body} {src.title}".lower()
                if any(k in blob for k in kws):
                    rel_ranks.append(idx)
            if 1 in rel_ranks:
                p1_hits += 1
            if rel_ranks:
                p3_hits += 1
                mrr_sum += 1.0 / rel_ranks[0]

        rag_lats_s = sorted(rag_lats)
        print(
            f"RAG_EVAL queries=40 P@1={p1_hits/40:.4f} P@3={p3_hits/40:.4f} MRR={mrr_sum/40:.4f} "
            f"URL_OK={valid_urls}/{total_citations} med={median(rag_lats):.3f}ms p95={rag_lats_s[37]:.3f}ms"
        )
    engine.dispose()


if __name__ == "__main__":
    main()
