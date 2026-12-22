"""Reads a caller's message and turns it into an incident."""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

EXAMPLES = {
 "Building fire": "fire in a building|house is burning|smoke coming from shop|flames in the apartment|factory caught fire|kitchen fire spreading",
 "Road accident": "car accident on road|bike crash|two vehicles collided|lorry hit an auto|bus overturned|people injured in accident",
 "Heart attack": "man having chest pain|heart attack|person collapsed and not breathing|cardiac arrest|father unconscious with chest pain|severe pain in chest",
 "Flood rescue": "water entered houses|people stuck in flood|family trapped by rising water|drowning in canal|flooded street need boat|heavy rain people stranded",
 "Minor fall": "child fell from bicycle|old woman slipped|fell down stairs small injury|twisted ankle|minor cut after a fall|slipped in bathroom",
 "Fight": "two groups fighting|men beating a person|street fight with knives|violent quarrel in the road|someone attacked with a stick|crowd fighting need police",
 "Building collapse": "building collapsed|wall fell on people|roof caved in|house fell down|people under debris|construction site collapse",
 "Not emergency": "hello how are you|test message|what is the time|i want pizza|happy birthday|just checking the app|nice weather today|call me later|prank message lol",
}
# Approximate demo locations
PLACES = {"rk beach": (17.7142, 83.3236), "railway station": (17.7215, 83.2896), "rtc complex": (17.726, 83.307), "jagadamba junction": (17.7123, 83.3022), "maddilapalem": (17.737, 83.322), "mvp colony": (17.7404, 83.337), "nad junction": (17.745, 83.232), "gajuwaka": (17.69, 83.209), "simhachalam": (17.7665, 83.25), "madhurawada": (17.819, 83.349)}
BASE_SEVERITY = {"Building fire": 4, "Road accident": 3, "Heart attack": 4, "Flood rescue": 3, "Minor fall": 1, "Fight": 3, "Building collapse": 4}

texts = [t for v in EXAMPLES.values() for t in v.split("|")]
labels = [k for k, v in EXAMPLES.items() for _ in v.split("|")]
model = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),
                      LogisticRegression(C=20)).fit(texts, labels)

def read(message):
    m = message.lower()
    probs = model.predict_proba([m])[0]
    kind, conf = model.classes_[probs.argmax()], float(probs.max())
    if kind == "Not emergency":
        return None, "Ignored: not an emergency"
    place = next((p for p in PLACES if p in m), None)
    if place is None:
        return None, "Needs a call back: no known location"
    urgent = re.search("unconscious|not breathing|trapped|bleeding|spreading|serious", m)
    number = re.search(r"\b(\d{1,3})\b", m)
    return {"type": kind, "severity": min(5, BASE_SEVERITY[kind] + bool(urgent)),
            "people": max(1, int(number.group(1))) if number else 1,
            "lat": PLACES[place][0], "lon": PLACES[place][1], "confidence": conf}, ""
