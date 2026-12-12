"""Frozen synthetic audit probes. Never use these evaluation cases for training."""
import json
import statistics
import time
from pathlib import Path
from sklearn.metrics import accuracy_score, f1_score
from app.ml.classifier import FAMILY, LABELS, load_detector

# One independently worded example per family and language, including uncommon vocabulary.
CASES = {
    "financial_fraud": ("I woke up to a debit for a railway ticket I never bought.", "நான் வாங்காத ரயில் பயணச்சீட்டுக்கு என் வங்கிக் கணக்கிலிருந்து பணம் போயிருக்கிறது.", "Rail ticket vaangave illa aana en bank balance la kaasu koranjirukku."),
    "phishing": ("A text posing as the tax office wants me to verify my password on its page.", "வரித்துறை என்று சொல்லி கடவுச்சொல்லை ஒரு பக்கத்தில் உள்ளிடுமாறு குறுஞ்செய்தி வந்தது.", "Tax office madhiri SMS vandhu link la password podunga nu solludhu."),
    "social_media_hacking": ("My Instagram bio was replaced overnight and a stranger is posting reels as me.", "என் இன்ஸ்டாகிராம் பக்கத்தில் வேறொருவர் என் பெயரில் காணொளிகள் போடுகிறார்.", "En Insta bio maathitaanga, yaaro en profile la reels podraanga."),
    "email_hacking": ("My Outlook sent folder contains letters to landlords I have never contacted.", "என் மின்னஞ்சலில் நான் அனுப்பாத கடிதங்கள் அனுப்பியவை பகுதியில் உள்ளன.", "Outlook sent folder la naan anuppadha mail ellam irukku."),
    "identity_theft": ("A lender wants instalments on a loan someone opened in my name.", "என் பெயரைப் பயன்படுத்தி வேறொருவர் கடன் வாங்கியதை இப்போதுதான் கண்டேன்.", "En peyarla yaaro loan eduthirukaanga, collection call enakku varudhu."),
    "online_harassment": ("An anonymous chat member keeps threatening my sister every night.", "ஒவ்வொரு இரவும் ஒரு நபர் என் தங்கைக்கு மிரட்டல் செய்திகள் அனுப்புகிறார்.", "Daily night en thangachikku anonymous account la irundhu mirattal varudhu."),
    "fake_website": ("An online crockery shop took my advance and vanished before delivery.", "இணையத்தில் பாத்திரம் வாங்க முன்பணம் கொடுத்தேன், கடை இப்போது காணவில்லை.", "Online paathira kadaikku advance anuppinen, parcel um varala kadaiyum kaanom."),
    "other": ("Every photo on my laptop now has a strange extension and a ransom note.", "என் கணினியில் படங்கள் பூட்டப்பட்டு அவற்றைத் திறக்க பணம் கேட்கப்படுகிறது.", "Laptop photos ellam lock aayiduchu, unlock panna kaasu kekkaraanga."),
}
NEGATIVES = (
    "My niece needs a recipe for lemon rice.", "I meant to pay this shop and the amount was correct.",
    "புதிய வங்கிக் கிளை எந்த நேரத்தில் திறக்கும்?", "நான் விரும்பியே பணம் அனுப்பினேன்.",
    "Cricket score enna innikku?", "Enakku pudhu cheque book venum.",
)

def main():
    detector = load_detector()
    assert detector.version == "prototype-2"
    corpus = "\n".join(p.read_text(errors="replace").casefold() for p in Path("ml").rglob("*")
                       if p.suffix in {".tsv",".csv",".jsonl",".json",".txt"})
    print("model",detector.version,"scope/family thresholds",detector.scope_threshold,detector.threshold)
    for i, lang in enumerate(("English","Tamil","Tanglish")):
        expected, forced, decisions, latencies = [], [], [], []
        for label, cases in CASES.items():
            text = cases[i]
            assert text.casefold() not in corpus
            start = time.perf_counter()
            answer = detector.detect(text)
            latencies.append(1000*(time.perf_counter()-start))
            predicted = str(detector.model.predict([text])[0])
            accepted = FAMILY.get(answer.candidates[0],answer.candidates[0]) if len(answer.candidates)==1 else None
            print(json.dumps([lang,label,predicted,accepted,answer.method,answer.confidence]))
            expected.append(label)
            forced.append(predicted)
            decisions.append(accepted)
        print(lang,"forced accuracy",accuracy_score(expected,forced),"macro-F1",f1_score(expected,forced,labels=LABELS,average="macro"),
              "accepted",sum(v is not None for v in decisions),"accepted errors",sum(v is not None and v!=e for v,e in zip(decisions,expected)),
              "median ms",round(statistics.median(latencies),2))
    print("controls accepted",sum(bool(detector.detect(text).candidates) for text in NEGATIVES),"of",len(NEGATIVES))

if __name__ == "__main__":
    main()
