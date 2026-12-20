"""Resolve requests about a previous answer before incident classification."""

import re
from app.llm.composition import section_text, URL
from app.llm.language import language, requested_language

REFERENCE = re.compile(
    r"\b(previous|those|that|these|it|above|last answer|your answer|your instructions)\b|அதை|adha[i]?",
    re.I,
)
TRANSFORM = re.compile(
    r"summari[sz]e|summary|translat|explain|simpl(?:er|y|ify)|shorter|clearer|rephrase|repeat|சுருக்க|விளக்க|surukk|sollunga",
    re.I,
)
COUNTS = "one two three four five six".split()


# A language-only turn refers to the last answer, not a new incident.
ONE_TURN_LANGUAGE = re.compile(
    r"(?:(?:அதை |இதை )?(?:தமிழில்|ஆங்கிலத்தில்|தங்கிலிஷில்)(?: (?:சொல்லுங்கள்|சொல்லுங்க|கூறுங்கள்|மொழிபெயர்க்கவும்))?"
    r"|(?:please )?(?:(?:say|repeat|translate|tell me)(?: that| it)? )?(?:in|into) (?:english|tamil|th?anglish)"
    r"|(?:(?:adha|atha) )?(?:tamil|english|th?anglish)[ -]la(?: sollunga)?)(?: please)?[.?! ]*",
    re.IGNORECASE,
)


def intent(text):
    if ONE_TURN_LANGUAGE.fullmatch(text.strip()):
        return "rewrite"
    if re.fullmatch(
        r"(?:please )?(?:answer in|reply in|switch to|speak|use|I prefer) (?:tamil|english|th?anglish)(?: from now on)?[.! ]*",
        text.strip(),
        re.I,
    ):
        return "language"
    if re.search(
        r"\b(?:missing|still need|still required)\b", text, re.I
    ) and re.search(r"information|details|fields|what", text, re.I):
        return "missing"
    if re.search(
        r"(?:information|details|facts).*?(?:provided|shared|given|recorded)|what .*?(?:already (?:told|given)|remember about)",
        text,
        re.I,
    ):
        return "recall"
    if re.search(
        r"(?:website|site|link|portal).*?(?:mention|earlier|previous|just mean|refer)|which link was",
        text,
        re.I,
    ):
        return "links"
    if REFERENCE.search(text) and re.search(
        r"(?:can|could|do|is).*?(?:online|in person)|where .*go", text, re.I
    ):
        return "related"
    if re.search(r"(?:what .*do next|next step)", text, re.I):
        return "next"
    if REFERENCE.search(text) and requested_language(text) and re.match(
        r"^(?:please )?(?:say|repeat|translate|tell me|adha|atha|அதை|இதை)\b|^அதை|^இதை", text, re.I
    ):
        return "rewrite"
    if TRANSFORM.search(text) and (
        REFERENCE.search(text)
        or re.fullmatch(
            r"(?:please )?(?:make (?:it )?)?(?:shorter|clearer|summari[sz]e)(?: (?:in|into) \w+ points)?[.!? ]*",
            text,
            re.I,
        )
    ):
        return "rewrite"
    return None


def output_language(text, ctx, action):
    target = requested_language(text)
    code = target or language(text, ctx.language)
    if action == "language" and not target:
        if re.search("tamil|தமிழ்|தமிழில்",text,re.I):
            code = "ta"
        elif re.search("english|ஆங்கில",text,re.I):
            code = "en"
        ctx.preferred_language = code
    if action == "rewrite" and re.search(r"\btamil (?:la|le)\b", text, re.I):
        return "ta"
    if target and (
        action == "language"
        or re.search(
            r"from now|always|prefer|rest of|keep (?:speaking|replying)|future",
            text,
            re.I,
        )
    ):
        ctx.preferred_language = code
    if target and action == "rewrite":
        return code
    ctx.language = code if target else ctx.preferred_language or code
    return ctx.language


def count_points(text):
    local = re.search(r"(\d+|ஒன்று|இரண்டு|மூன்று|நான்கு|ஐந்து|ஆறு)\s*(?:புள்ளி|குறிப்பு|படி)", text)
    if local:
        number = local[1]
        if number.isdigit():
            return int(number) if len(number) < 3 else 100
        return ("ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து", "ஆறு").index(number) + 1
    m = re.search(
        r"\b(\d+|one|two|three|four|five|six)\s+(?:short\s+)?(?:points?|bullets?|steps?)\b",
        text,
        re.I,
    )
    if not m:
        return None
    number = m[1].lower()
    if number.isdigit():
        return int(number) if len(number) < 3 else 100
    return COUNTS.index(number) + 1


def numbered_supports(previous, hits, count, lang):
    # Prior text selects salient reviewed sentences; historical prose never
    # becomes authority for a reporting claim, including during fallback.
    atoms = []
    for chunk, source in hits:
        localized = section_text(chunk, lang, False)
        for sentence in re.split(
            r"(?<=[.!?])\s+", URL.sub("the official portal", localized)
        ):
            sentence = sentence.strip()
            if sentence and sentence not in [s for s, _ in atoms]:
                atoms.append((sentence, (chunk, source)))
    if not atoms:
        return []
    size = min(count, len(atoms))
    points = []
    for i in range(size):
        group = atoms[i * len(atoms) // size : (i + 1) * len(atoms) // size]
        # Keep the transaction reference for evidence and preserve privacy/urgency.
        transaction = next(
            (x for x in group if x[1][0].topic == "evidence"
             and re.search(r"transaction reference|குறிப்பு எண்|reference number", x[0], re.I)),
            None,
        )
        selected = transaction or next(
            (
                x
                for x in group
                if re.search(r"only on the official|1930|112", x[0], re.I)
            ),
            max(
                group,
                key=lambda item: len(
                    set(item[0].lower().split()) & set(previous.lower().split())
                ),
            ),
        )
        points.append(selected)
    return points


FIELD_LABELS = {
    "category": ("Confirmed category", "உறுதிப்படுத்திய வகை", "Urudhiyaana vagai"),
    "platform": ("Platform", "செயலி", "Seyali"),
    "occurredAt": ("Incident date", "சம்பவத் தேதி", "Sambava thethi"),
    "timeApprox": ("Approximate time", "சுமார் நேரம்", "Sumaar neram"),
    "financialLoss": ("Reported loss", "தெரிவித்த இழப்பு", "Sonna izhappu"),
    "transactionAuthorized": ("Transaction authorized", "பரிவர்த்தனை அனுமதி", "Transaction anumanthi"),
    "accountAccessible": ("Account accessible", "கணக்கு அணுகல்", "Account access"),
    "actionsTaken": ("Actions taken", "எடுத்த நடவடிக்கைகள்", "Edutha nadavadikkai"),
    "complaintSubmitted": ("Complaint submitted", "புகார் சமர்ப்பிப்பு", "Complaint submit"),
    "confirmedDocuments": (
        "Confirmed document details",
        "உறுதிப்படுத்திய ஆவண விவரங்கள்",
        "Confirm panna aavana vivaram",
    ),
}


TEMPORAL = {
    "today": ("today", "இன்று", "innaiku"),
    "yesterday": ("yesterday", "நேற்று", "nethu"),
    "morning": ("morning", "காலை", "kaalai"),
    "afternoon": ("afternoon", "மதியம்", "madhiyam"),
    "evening": ("evening", "மாலை", "maalai"),
    "night": ("night", "இரவு", "iravu"),
}


def display_value(key, value, index):
    if key in {"occurredAt", "timeApprox"} and isinstance(value, str):
        words = TEMPORAL.get(value.casefold())
        if words:
            return words[index]
    return value


def recall(facts, lang):
    index = {"en": 0, "ta": 1, "ta-Latn": 2}[lang]
    lines = []
    for key, value in facts.items():
        value = display_value(key, value, index)
        label = FIELD_LABELS[key][index]
        lines.append(
            f"{label}: " + ("; ".join(value) if isinstance(value, list) else str(value))
        )
    return (
        "\n".join(lines)
        or (
            "There are no confirmed structured incident details yet.",
            "சம்பவ விவரங்கள் இன்னும் உறுதிப்படுத்தப்படவில்லை.",
            "Sambava vivarangal innum confirm aagala.",
        )[index]
    )
