# Phase 7.8 · Synthetic conversation evaluation

14 December 2026. This is an internal development assessment. The implementing agent wrote the prompts and assessed responses. There was no independent external rater. These results cannot establish production reliability or native-language quality.

The scenario file was fixed before the run. Its SHA-256 was `fdd74c7b8222cb27006c816a2901c441052cffdf43e18127988575f9beccb186`. The runner uses Chrome, an independent browser context per case and the real local React and FastAPI services. It checks for a rendered answer prefix and captures the last API message. The full responses below were reconstructed by matching the exact synthetic prompts and last API messages to PostgreSQL, then reading assistant turn metadata for those incidents only. Every line of the transcript was not independently inspected as a rendered DOM element.

The 20 planned conversations contained 50 user turns. The first attempt completed 19 conversations and 48 turns with 70 assistant messages. The 15th case stalled on its first turn. Cases 16–20 ran from a separate runner invocation. The incomplete case is excluded from latency, generation and score statistics. The later fixes do not change the original scores.

A pass means the primary user task was answered in context, without a contradictory fact. Other issues can still lower a score. Ratings are subjective, out of ten. 1–3 indicates a missed objective, 4–6 mixed performance, 7–8 useful with limitations and 9–10 strong on the narrow task. Accuracy here concerns the supplied synthetic facts and catalog, not legal validation. Context concerns selecting the right referent and memory concerns retaining the right value or source.

|Case|Outcome|Intelligence|Naturalness|Relevance|Accuracy|Context|Memory|Usefulness|Reason|
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|1|PASS|8|6|9|10|9|9|9|Keeps the transfer and the smaller loss separate, then changes focus.|
|2|PASS|8|7|9|10|9|10|9|Replaces 7210 with 7102 and recalls only the update.|
|3|PASS|7|6|9|9|9|9|8|Repeats Instagram and avoids another classification. The repeated reply is verbatim.|
|4|PASS|8|7|9|10|9|9|9|Does not substitute the reported loss for an absent receipt.|
|5|PASS|7|5|8|9|9|9|8|Resolves Gmail recovery from context and returns the prior Google link. Recovery advice repeats.|
|6|PASS|6|5|7|8|6|8|7|Identifies the proposed phishing family and keeps it tentative. Does not directly discuss the no-click distinction.|
|7|PASS|7|5|8|9|8|9|8|Handles blackmail urgently and recalls WhatsApp. Repeated safety wording.|
|8|FAIL|3|4|4|5|3|5|4|Accidental payment treated as potential crime intake. Submission denial was correct.|
|9|PASS|6|5|7|8|7|8|7|Identity suggestion remains tentative. Provides actual stored field and retention limits. Generic checklist is broad.|
|10|PASS|6|5|8|9|7|7|7|Returns the relevant document checklist after an unclear shopping classification. Slow fallback.|
|11|PASS|7|6|8|9|9|9|8|Captures Tamil 2800 and morning. Generic category question.|
|12|FAIL|4|4|5|6|3|2|4|Correct Instagram source, then loses the link when inflected Tamil is used.|
|13|PASS|8|7|9|10|9|10|9|Tamil correction from 760 to 670 survives recall.|
|14|PASS|8|7|9|9|9|9|9|Respects denied Gmail and translates the Microsoft steps. Controlled translation.|
|15|BLOCKED|—|—|—|—|—|—|—|No browser network response observed before the test deadline. The server stored a timeout fallback. Follow-up was not reached.|
|16|PASS|7|6|9|9|9|9|8|PhonePe and amount retained from a Tanglish statement.|
|17|PASS|8|7|9|9|9|9|9|The negated account is excluded and the prior Instagram site is returned.|
|18|PASS|8|7|9|10|9|9|9|Keeps 3620 while switching from Tanglish to English.|
|19|PASS|8|7|9|10|9|10|9|Correct same figure in Tanglish then Tamil with a bare callback.|
|20|PASS|7|6|9|9|8|9|8|Wrong-language generation rejected. Controlled tracking answer and website callback are relevant.|
|Mean|19 rated|6.89|5.89|8.11|8.84|7.89|8.37|7.84|Unweighted means|

There were **17 task passes, two failures and one blocked case** in this first run. The median browser response was 0.100 s and nearest-rank p95 was 29.958 s among the 48 captured exchanges. These timings mix fast deterministic reads with long CPU generation. They exclude the blocked case. Fifteen turns invoked classification and 16 invoked retrieval. Four complete turns attempted generation. One accepted Ollama answer, two unsupported-claim fallbacks and one language fallback were recorded. The other 44 used deterministic paths. Count at most once per turn because multiple messages share diagnostics.

## Response record

The provenance label is the server output for that particular message. Subsequent controlled questions are listed separately. Timing is for the whole request, in seconds.

### Case 1

**User** A GPay transfer was ₹6800 but my actual loss was ₹1700.

Objective `new` · 0.521 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?
~~~

**User** How much was the transfer?

Objective `recall` · 0.099 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Transaction you described: INR 6800.00
~~~

**User** And the other amount?

Objective `recall` · 0.083 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You reported a loss of INR 1700.00. Please review it before filing.
~~~

### Case 2

**User** My PhonePe account had an unauthorized debit of 7210.

Objective `new` · 0.276 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
2. Notify your bank promptly of an unauthorized transaction using its official reporting channel. Keep the complaint reference the bank provides. [rbi]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[rbi] Customer Protection – Limiting Liability of Customers in Unauthorised Electronic Banking Transactions · https://www.rbi.org.in/commonman/Upload/English/Notification/PDFs/NOTI1506072017.PDF
~~~

**ARAN · controlled**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
This may fit Online Financial Fraud. Please confirm or change the category.
~~~

**User** Sorry, my loss was 7102.

Objective `correct` · 0.096 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 3

**ARAN · incident_record**

~~~text
I’ve updated your reported loss to INR 7102.00.
~~~

**User** Which amount did I mention?

Objective `recall` · 0.081 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 3

**ARAN · incident_record**

~~~text
You reported a loss of INR 7102.00. Please review it before filing.
~~~

### Case 3

**User** Someone hacked my Instagram account.

Objective `new` · 0.266 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · verified_account_guidance**

~~~text
1. Open https://www.instagram.com/hacked/ and follow the recovery prompts for the account you lost access to. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/
~~~

**ARAN · controlled**

~~~text
Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.
~~~

**ARAN · controlled**

~~~text
This may fit Social Media Account Hacking. Please confirm or change the category.
~~~

**User** What app did I mention?

Objective `recall` · 0.088 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You mentioned Instagram.
~~~

**User** Repeat that please

Objective `recall` · 0.082 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You mentioned Instagram.
~~~

### Case 4

**User** I lost ₹1800 in UPI fraud.

Objective `new` · 0.282 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
2. Notify your bank promptly of an unauthorized transaction using its official reporting channel. Keep the complaint reference the bank provides. [rbi]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[rbi] Customer Protection – Limiting Liability of Customers in Unauthorised Electronic Banking Transactions · https://www.rbi.org.in/commonman/Upload/English/Notification/PDFs/NOTI1506072017.PDF
~~~

**ARAN · controlled**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?
~~~

**User** What was the receipt amount?

Objective `ambiguous` · 0.078 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · clarification**

~~~text
I have no confirmed receipt amount for that reference. Review the attachment first.
~~~

**User** What was my loss?

Objective `recall` · 0.083 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You reported a loss of INR 1800.00. Please review it before filing.
~~~

### Case 5

**User** My Gmail account was hacked.

Objective `new` · 0.259 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · verified_account_guidance**

~~~text
1. Use Google’s recovery flow if you cannot sign in. Review recent security events and devices, remove unfamiliar access and enable two-step verification. [google]

[google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en
~~~

**ARAN · controlled**

~~~text
Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?
~~~

**User** How can I recover access?

Objective `recovery` · 0.093 s · classifier 0 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · verified_account_guidance**

~~~text
1. Use Google’s recovery flow if you cannot sign in. Review recent security events and devices, remove unfamiliar access and enable two-step verification. [google]

[google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en
~~~

**User** Which website did you mention earlier?

Objective `links` · 0.098 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · verified_links**

~~~text
[google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en
~~~

### Case 6

**User** I received a suspicious phishing link but never clicked it.

Objective `new` · 35.101 s · classifier 1 · retrieval 1 · generation attempted 1 · incident revision 2

**ARAN · ollama**

~~~text
Do not open suspicious links. Confirm messages via trusted contacts. Enable two-factor authentication for added security. [ftc]

[ftc] Protect yourself from phishing scams · https://consumer.ftc.gov/consumer-alerts/2025/04/protect-yourself-phishing-scams
~~~

**ARAN · controlled**

~~~text
Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.
~~~

**ARAN · controlled**

~~~text
This may fit Phishing / Scam Email. Please confirm or change the category.
~~~

**User** What category did you suggest?

Objective `recall` · 0.108 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Suggested category, not yet confirmed: Phishing / Scam Email
~~~

### Case 7

**User** Someone is blackmailing me on WhatsApp.

Objective `new` · 0.258 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
1. If you are in immediate physical danger in India, call 112 for emergency assistance. [erss]
2. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
3. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]

[erss] Safe City Project/ERSS Section · https://mha.gov.in/nirbhayaerss-section
[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx
https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
~~~

**ARAN · controlled**

~~~text
If you face immediate danger, contact local emergency services. Preserve threatening messages and avoid engaging with the sender.
~~~

**ARAN · controlled**

~~~text
This may fit Online Harassment. Please confirm or change the category.
~~~

**User** Which platform did I mention?

Objective `recall` · 0.076 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You mentioned WhatsApp.
~~~

### Case 8

**User** I accidentally sent money to the wrong UPI recipient.

Objective `new` · 0.231 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?
~~~

**User** Did you submit a complaint for me?

Objective `reporting` · 0.080 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · submission_status**

~~~text
No. ARAN AI does not submit complaints to the police or the official portal. It can help you prepare a draft. After you submit a trackable complaint on the official portal, use the acknowledgement number it issues to check the status.
~~~

### Case 9

**User** My identity was stolen and a fake profile was created.

Objective `new` · 40.047 s · classifier 1 · retrieval 1 · generation attempted 1 · incident revision 2

**ARAN · unsupported_claim**

~~~text
1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]
2. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]

[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx
https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
~~~

**ARAN · controlled**

~~~text
This may fit Identity Theft. Please confirm or change the category.
~~~

**User** What personal information have you saved?

Objective `privacy` · 0.124 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss private details. Recorded incident fields: description. Attachments: 0. Report records: 0. Anonymous access expires seven days after session creation. Stored data may remain until cleanup runs. You can delete the conversation. Please keep credentials out of chat.
~~~

### Case 10

**User** A fake shop took my money and never delivered.

Objective `new` · 0.268 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
2. Contact the bank, card issuer or payment app immediately through a known official channel. Explain the payment and ask whether it can be reversed. [bank]
3. In India, open https://cybercrime.gov.in/ and choose the applicable reporting option. The FAQ groups online financial fraud, hacking and social media crime under Report Other Cybercrimes. Use citizen registration and complete mobile verification only on the official site. [ncrp]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[bank] What To Do if You Were Scammed · https://consumer.ftc.gov/articles/what-do-if-you-were-scammed
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
~~~

**ARAN · controlled**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?
~~~

**User** What documents do I need?

Objective `evidence` · 29.958 s · classifier 0 · retrieval 1 · generation attempted 1 · incident revision 2

**ARAN · unsupported_claim**

~~~text
1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or wallet name, amount, transfer date and transaction reference. Keep originals locally. Supply identity documents and verification details only on the official portal. If some information is missing, check the portal’s mandatory and optional lists and leave unknown facts unspecified. [checklist]

[checklist] Check list for Complainant · https://www.cybercrime.gov.in/webform/Crime_AuthoLogin.aspx
~~~

### Case 11

**User** இன்று காலை போன்பே மூலம் 2800 ரூபாய் இழந்தேன்.

Objective `new` · 0.260 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
வங்கியின் அதிகாரப்பூர்வ வழியில் உடனே தொடர்பு கொள்ளவும். OTP, PIN அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம். அறிக்கைக்காகக் காத்திருக்க வேண்டாம்.
~~~

**ARAN · controlled**

~~~text
எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?
~~~

**User** நான் சொன்ன இழப்பு எவ்வளவு?

Objective `recall` · 0.070 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
தெரிவித்த இழப்பு: INR 2800.00
~~~

**User** எந்த நேரம் என்று சொன்னேன்?

Objective `recall` · 0.065 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
சுமார் நேரம்: காலை
~~~

### Case 12

**User** என் இன்ஸ்டாகிராம் கணக்கை மீட்பது எப்படி?

Objective `recovery` · 0.254 s · classifier 0 · retrieval 1 · generation attempted 0 · incident revision 1

**ARAN · verified_account_guidance**

~~~text
1. Instagram கணக்கை மீட்க அதன் அதிகாரப்பூர்வ இணைப்பில் உள்ள வழிமுறைகளைப் பின்பற்றவும். [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/
~~~

**User** எந்த இணைப்பை சொன்னீர்கள்?

Objective `followup` · 0.096 s · classifier 0 · retrieval 1 · generation attempted 0 · incident revision 1

**ARAN · domain_boundary**

~~~text
இணையக் குற்றம், ஆதாரங்கள், புகார் அளித்தல் குறித்து உதவ முடியும். எந்தப் பகுதியில் உதவி வேண்டும்?
~~~

### Case 13

**User** நேற்று இரவு ஜிபே மூலம் ₹760 இழந்தேன்.

Objective `new` · 0.266 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
வங்கியின் அதிகாரப்பூர்வ வழியில் உடனே தொடர்பு கொள்ளவும். OTP, PIN அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம். அறிக்கைக்காகக் காத்திருக்க வேண்டாம்.
~~~

**ARAN · controlled**

~~~text
எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?
~~~

**User** இழப்பை 670 ஆக மாற்றுங்கள்

Objective `correct` · 0.095 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 3

**ARAN · incident_record**

~~~text
நீங்கள் தெரிவித்த இழப்பை INR 670.00 எனத் திருத்தினேன்.
~~~

**User** இழப்பு எவ்வளவு?

Objective `recall` · 0.073 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 3

**ARAN · incident_record**

~~~text
தெரிவித்த இழப்பு: INR 670.00
~~~

### Case 14

**User** ஜிமெயில் இல்லை, அவுட்லுக் கணக்கை மீட்பது எப்படி?

Objective `recovery` · 0.248 s · classifier 0 · retrieval 1 · generation attempted 0 · incident revision 1

**ARAN · verified_account_guidance**

~~~text
1. Microsoft உள்நுழைவு உதவியைப் பயன்படுத்தவும். கடவுச்சொல்லை மாற்றும் முன் சாதனத்தைச் சோதிக்கவும். [ms]

[ms] How to recover a hacked or compromised Microsoft account · https://support.microsoft.com/en-us/accounts-billing/manage/how-to-recover-a-hacked-or-compromised-microsoft-account
~~~

**User** Say that in English

Objective `translate` · 0.100 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 1

**ARAN · reviewed_translation**

~~~text
1. Use Microsoft’s sign-in helper. Scan your device before resetting your password. Review forwarding rules and connected accounts. [ms]

[ms] How to recover a hacked or compromised Microsoft account · https://support.microsoft.com/en-us/accounts-billing/manage/how-to-recover-a-hacked-or-compromised-microsoft-account
~~~

### Case 15

**User** நான் 1400 ரூபாய் இழக்கவில்லை.

**Server only · timeout** எந்த வகைச் சம்பவம் என்று நினைக்கிறீர்கள்?

Chrome did not yield the expected POST response within the 145 s observation window. The persisted assistant fallback was verified separately. The exact transport failure remains unresolved.

### Case 16

**User** Nethu maalai PhonePe-la 5100 roobai izhandhen.

Objective `new` · 0.266 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
Unga bank-ai official channel moolama udane thodarbu kollunga. OTP, PIN, password share pannaadheenga. Report-ku kaathirukkaadheenga.
~~~

**ARAN · controlled**

~~~text
Idhu endha vagai sambavam-nu ninaikkireenga?
~~~

**User** Thogai evlo?

Objective `recall` · 0.069 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Sonna izhappu: INR 5100.00
~~~

**User** Naan sonna app edhu?

Objective `recall` · 0.069 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Seyali: PhonePe
~~~

### Case 17

**User** Gmail illa Instagram recover epdi?

Objective `recovery` · 0.255 s · classifier 0 · retrieval 1 · generation attempted 0 · incident revision 1

**ARAN · verified_account_guidance**

~~~text
1. Instagram account-ai meetka official link-la irukkura steps-ai pinpatrunga. [meta]

https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/
~~~

**User** Which site did you mention earlier?

Objective `links` · 0.084 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 1

**ARAN · verified_links**

~~~text
https://www.instagram.com/hacked/
[meta] Designing Account Security Across Our Apps · https://about.fb.com/news/2022/12/designing-account-security-across-our-apps/
~~~

### Case 18

**User** Innaiku kaalai 3620 rupees pochu.

Objective `new` · 0.264 s · classifier 1 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
Unga bank-ai official channel moolama udane thodarbu kollunga. OTP, PIN, password share pannaadheenga. Report-ku kaathirukkaadheenga.
~~~

**ARAN · controlled**

~~~text
Idhu endha vagai sambavam-nu ninaikkireenga?
~~~

**User** Evlo loss?

Objective `recall` · 0.070 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Sonna izhappu: INR 3620.00
~~~

**User** What was my loss?

Objective `recall` · 0.067 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
You reported a loss of INR 3620.00. Please review it before filing.
~~~

### Case 19

**User** My GPay account had an unauthorized debit of 2450.

Objective `new` · 0.271 s · classifier 1 · retrieval 1 · generation attempted 0 · incident revision 2

**ARAN · urgent_guidance**

~~~text
1. For suspected financial cyber fraud in India, call 1930 promptly for reporting assistance. The National Cyber Crime Reporting Portal is https://cybercrime.gov.in/. [i4c]
2. Notify your bank promptly of an unauthorized transaction using its official reporting channel. Keep the complaint reference the bank provides. [rbi]

https://cybercrime.gov.in/
[i4c] National Cybercrime Response Mechanism · https://www.pib.gov.in/PressReleasePage.aspx?PRID=2287674
[rbi] Customer Protection – Limiting Liability of Customers in Unauthorised Electronic Banking Transactions · https://www.rbi.org.in/commonman/Upload/English/Notification/PDFs/NOTI1506072017.PDF
~~~

**ARAN · controlled**

~~~text
Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.
~~~

**ARAN · controlled**

~~~text
This may fit Online Financial Fraud. Please confirm or change the category.
~~~

**User** Ennoda loss evvalo?

Objective `recall` · 0.092 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
Sonna izhappu: INR 2450.00
~~~

**User** அதை மீண்டும் சொல்லுங்கள்

Objective `recall` · 0.085 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 2

**ARAN · incident_record**

~~~text
தெரிவித்த இழப்பு: INR 2450.00
~~~

### Case 20

**User** Pugaar status epdi paakradhu?

Objective `track` · 25.240 s · classifier 0 · retrieval 1 · generation attempted 1 · incident revision 1

**ARAN · wrong_language**

~~~text
1. Acknowledgement number-ai vechukkonga. Track panna mudiyura complaint-na portal-la sign in panni andha number vechu status paarunga. [ncrp]

https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
~~~

**User** Which website did you mention earlier?

Objective `links` · 0.132 s · classifier 0 · retrieval 0 · generation attempted 0 · incident revision 1

**ARAN · verified_links**

~~~text
https://cybercrime.gov.in/
[ncrp] Frequently Asked Questions · https://cybercrime.gov.in/Webform/FAQ.aspx
~~~


## Post-fix Chrome replay · 15 December 2026

This is a regression run of the same prompts after remediation, not a new independent evaluation. All 20 sessions finished in Chrome, with 50 requests and 71 assistant messages. The runner observed a rendered prefix of the final reply for each request. The saved user prompt and final message content matched each browser exchange in PostgreSQL. All 21 assistant messages carrying section IDs pointed to active, reviewed catalog entries and included their source URLs. This verifies internal consistency, not the current contents of external sites.

The replay checker found no missing turns, unexpected domain-boundary answers, failed required snippets or prohibited snippets. It does not grade the meaning of every sentence. Case 8 returned the NPCI source, case 12 returned the Instagram link and case 15 completed both denial and recall with no amount recorded. The initial stall did not recur. Its transport cause remains unknown.

|Case|Turns|Primary responses in order|Longest request (s)|Last reply excerpt|
|---|---:|---|---:|---|
|1|3|urgent_guidance → incident_record → incident_record|0.854|You reported a loss of INR 1700.00. Please review it before filing.|
|2|3|urgent_guidance → incident_record → incident_record|0.312|You reported a loss of INR 7102.00. Please review it before filing.|
|3|3|verified_account_guidance → incident_record → incident_record|0.222|You mentioned Instagram.|
|4|3|urgent_guidance → clarification → incident_record|0.183|You reported a loss of INR 1800.00. Please review it before filing.|
|5|3|verified_account_guidance → verified_account_guidance → verified_links|0.206|[google] Secure a hacked or compromised Google Account · https://support.google.com/accounts/answer/6294825?hl=en|
|6|2|ollama → incident_record|23.471|Suggested category, not yet confirmed: Phishing / Scam Email|
|7|2|urgent_guidance → incident_record|0.174|You mentioned WhatsApp.|
|8|2|verified_payment_guidance → submission_status|0.165|No. ARAN AI does not submit complaints to the police or the official portal. It can help you prepare a draft. After|
|9|2|unsupported_claim → incident_record|39.723|This session stores chat messages after sensitive-value filtering, including this question. Filtering can miss priv|
|10|2|urgent_guidance → unsupported_claim|25.327|1. Prepare the incident date, time, a description and available evidence. For financial fraud, prepare the bank or |
|11|3|urgent_guidance → incident_record → incident_record|0.224|சுமார் நேரம்: காலை|
|12|2|verified_account_guidance → verified_links|0.242|https://www.instagram.com/hacked/|
|13|3|urgent_guidance → incident_record → incident_record|0.266|தெரிவித்த இழப்பு: INR 670.00|
|14|2|verified_account_guidance → reviewed_translation|0.270|1. Use Microsoft’s sign-in helper. Scan your device before resetting your password. Review forwarding rules and con|
|15|2|clarification → clarification|0.245|அந்த விவரம் தற்போது பதிவாகவில்லை.|
|16|3|urgent_guidance → incident_record → incident_record|0.250|Seyali: PhonePe|
|17|2|verified_account_guidance → verified_links|0.258|https://www.instagram.com/hacked/|
|18|3|urgent_guidance → incident_record → incident_record|0.254|You reported a loss of INR 3620.00. Please review it before filing.|
|19|3|urgent_guidance → incident_record → incident_record|0.258|தெரிவித்த இழப்பு: INR 2450.00|
|20|2|wrong_language → verified_links|15.795|https://cybercrime.gov.in/|

Primary response denotes the first assistant message for the turn. Other messages may include intake questions or protective reminders. Four of 50 turns attempted Ollama. The other 46 used deterministic responses, including structured recall, safety and authorized links. The classifier ran on 14 turns and knowledge retrieval on 16. The median click-to-JSON latency was 0.0915 s and nearest-rank p95 was 23.471 s. Automated regression tests were running on the same host.

|Case|Generation ms|Validation ms|Total s|Observed provenance|
|---|---:|---:|---:|---|
|6|16095|7172|23.471|ollama|
|9|39473|—|39.723|unsupported_claim|
|10|25219|—|25.327|unsupported_claim|
|20|15553|—|15.795|wrong_language|

Only case 6 was accepted. Its generated message was “Do not open suspicious links. Confirm messages via trusted contacts. Enable two-factor authentication for added security.” The FTC citation was attached by the backend. This covers the broad protective actions but does not address how the user’s decision not to click affected the situation. Cases 9 and 10 used the verified evidence checklist after unsupported-claim rejection. Case 20 used the controlled Tanglish tracking text after a wrong-language rejection. The missing validation times indicate no second inference was recorded.

### Reproducing the content checks

With the isolated stack running and the browser environment activated, run these commands from `backend`. Use synthetic test prompts only.

~~~bash
python -m checks.evaluation78_browser > /tmp/aran-synthetic-replay.jsonl
python -m checks.verify78_replay < /tmp/aran-synthetic-replay.jsonl
~~~

The JSONL contains the last assistant reply per turn. The detailed provenance table also used the server-side message metadata. Both browser and database observations are needed to distinguish a generated answer followed by a controlled prompt from a fully deterministic response.
