"""Control room call-taking screen. The operator fills it while speaking to the caller."""
import base64
import uuid
from datetime import datetime, timedelta

import streamlit as st
import ai, db

PLACES = ['RK Beach', 'Railway station', 'RTC Complex', 'Jagadamba Junction', 'Maddilapalem', 'MVP Colony', 'NAD Junction', 'Gajuwaka', 'Simhachalam', 'Madhurawada']

NUMBERS = {
    "112": "National emergency number",
    "100": "Police",
    "101": "Fire",
    "108": "Emergency ambulance (most states)",
    "102": "Ambulance (mainly pregnancy and child transport)",
    "1033": "National highway helpline",
    "1070": "State disaster control room",
    "1077": "District disaster control room",
}

# type: (condition checkboxes, numbers to call, what to ask or tell the caller)
CASES = {
    "Road accident": (["Unconscious", "Bleeding", "Trapped in vehicle"], ["108", "100"],
                      "Is anyone trapped? Do not move the injured unless there is danger."),
    "Fight": (["Weapon seen", "Bleeding", "Large crowd"], ["100"],
              "Are there weapons? Stay at a safe distance."),
    "Building fire": (["People trapped", "Spreading"], ["101"],
                      "Is anyone inside? Leave the building and do not use the lift."),
    "Flood rescue": (["People trapped", "Water rising"], ["101", "1077", "1070"],
                     "How high is the water? Move to higher ground."),
    "Building collapse": (["People trapped", "Bleeding", "Unconscious"], ["101", "108", "1077"],
                          "How many are under the debris? Keep away from the damaged structure."),
    "Heart attack": (["Unconscious", "Not breathing"], ["108"],
                     "Is the person breathing? Keep the caller on the line."),
    "Minor fall": (["Bleeding", "Cannot stand"], ["108"],
                   "Is there a head or neck injury? Keep the person still."),
}


# Simple line doodles, one per emergency (viewBox 100 x 70)
DOODLES = {
    "Road accident": '<path d="M12 48V38l10-3 8-12h24l10 12 10 4v9z"/><circle cx="26" cy="50" r="7"/><circle cx="60" cy="50" r="7"/><path class="a" d="M80 30l12-6M82 40h13M76 20l7-10"/>',
    "Fight": '<circle cx="24" cy="18" r="7"/><path d="M24 25v22l-9 16M24 47l9 16M24 32l18 4"/><circle cx="76" cy="18" r="7"/><path d="M76 25v22l9 16M76 47l-9 16M76 32l-18 4"/><path class="a" d="M50 22v-9M43 26l-6-7M57 26l6-7"/>',
    "Building fire": '<path d="M18 64V22h40v42M10 64h80M28 32h7M42 32h7M28 46h7M42 46h7"/><path class="a" d="M74 62c-12-4-10-18-2-26 0 8 6 8 5-2 12 9 12 26-3 28z"/>',
    "Flood rescue": '<path d="M28 46V30l22-18 22 18v16M44 46V34h12v12"/><path class="a" d="M6 50q11-8 22 0t22 0 22 0 22 0M6 62q11-8 22 0t22 0 22 0 22 0"/>',
    "Building collapse": '<path d="M10 64h80M18 64V26l14 8 6-12 4 20-8 8 6 14M60 64l8-30 16 6-4 24"/><path class="a" d="M50 14l8 4-5 7zM66 8l6 6-8 3zM46 36l7 2-4 6z"/>',
    "Heart attack": '<path class="a" d="M50 62C10 38 22 8 40 12q8 2 10 10 2-8 10-10c18-4 30 26-10 50z"/><path d="M12 36h24l6-12 9 24 7-12h30"/>',
    "Minor fall": '<circle cx="20" cy="48" r="7"/><path d="M27 50l28 4 16-12 12 16M55 54l14 8M36 51l6-16M8 64h84"/><path class="a" d="M14 30l6 7M28 24l2 9M42 18l-3 9"/>',
}


def doodle(kind):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 70" fill="none" stroke="#1f1e1d" '
           'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
           '<style>.a{stroke:#c15f3c}</style>' + DOODLES[kind] + '</svg>')
    data = base64.b64encode(svg.encode()).decode()
    return f'<img src="data:image/svg+xml;base64,{data}" alt="{kind}" style="width:100%">'


def numbers_for(kind, flags, highway):
    nums = list(CASES[kind][1])
    if {"Bleeding", "Unconscious", "People trapped"} & set(flags) and "108" not in nums:
        nums.append("108")
    if "Weapon seen" in flags and "112" not in nums:
        nums.append("112")
    if highway:
        nums.append("1033")
    return nums


st.set_page_config(page_title="Control room: new call", layout="centered")
st.markdown("""<style>
.stApp {background:#faf9f5; color:#1f1e1d}
h1, h2, h3 {font-family:Georgia, serif !important; font-weight:500 !important; color:#1f1e1d}
.stApp p, .stApp label {color:#1f1e1d}
[data-testid="stBaseButton-primary"] {background:#c15f3c; border-color:#c15f3c}
[data-testid="stBaseButton-primary"] p {color:#fff}
[data-testid="stBaseButton-secondary"] {background:#f0eee6; border-color:#ddd9cc}
</style>""", unsafe_allow_html=True)

s = st.session_state
s.setdefault("call", 0)  # changing this number gives a blank form
s.setdefault("kind", None)
k = s.call
for key in list(s):  # keep typed values when the emergency type is changed
    if key.endswith(f"_{k}"):
        s[key] = s[key]

st.title("What is the emergency?")
st.caption("Control room: fill this in while speaking to the caller.")
if "saved" in s:
    st.success(s.pop("saved"))

kind = s.kind
if not kind:
    cols = st.columns(4)
    for i, case in enumerate(CASES):
        with cols[i % 4]:
            st.markdown(doodle(case), unsafe_allow_html=True)
            if st.button(case, key=f"pick{case}", use_container_width=True):
                s.kind = case
                st.rerun()
else:
    a, b = st.columns([1, 3], vertical_alignment="center")
    a.markdown(doodle(kind), unsafe_allow_html=True)
    b.subheader(kind)
    if b.button("Change emergency type"):
        s.kind = None
        st.rerun()

    st.info("Ask / tell the caller: " + CASES[kind][2])
    st.subheader("Where and who")
    a, b = st.columns(2)
    place = a.selectbox("Location", PLACES, index=None, placeholder="Ask: where are you?", key=f"place_{k}")
    landmark = b.text_input("Landmark", key=f"land_{k}")
    phone = a.text_input("Caller's mobile number", max_chars=10, key=f"phone_{k}")
    name = b.text_input("Caller's name (optional)", key=f"name_{k}")
    highway = st.checkbox("On a national highway", key=f"hw_{k}")

    st.subheader("Condition")
    flags = []
    cols = st.columns(3)
    for i, flag in enumerate(CASES[kind][0]):
        if cols[i % 3].checkbox(flag, key=f"{kind}{flag}_{k}"):
            flags.append(flag)
    people = st.number_input("People affected", 1, 100, key=f"people_{k}")
    details = st.text_area("Caller's description (optional)", key=f"desc_{k}")

    st.subheader("Call these numbers")
    called = []
    for n in numbers_for(kind, flags, highway):
        a, b = st.columns([1, 3], vertical_alignment="center")
        a.markdown(f"## [{n}](tel:{n})")
        if b.checkbox(f"Informed: {NUMBERS[n]}", key=f"called{n}_{k}"):
            called.append(n)

    recent = (datetime.now() - timedelta(minutes=30)).isoformat()
    same = [r for r in db.reports() if r.get("type") == kind and r.get("place") == place and r.get("time", "") > recent]
    if kind and place and same:
        st.warning(f"Possible duplicate: {kind} at {place} was already logged (ref {same[-1]['ref']}). "
                   "Check the landmark before saving.")

    if st.button("Save and send to dashboard", type="primary"):
        if not place:
            st.error("Choose the location.")
        elif not (len(phone) == 10 and phone.isascii() and phone.isdigit()):
            st.error("Enter the caller's 10-digit mobile number.")
        else:
            report = {
                "ref": uuid.uuid4().hex[:6].upper(),
                "time": datetime.now().isoformat(timespec="seconds"),
                "type": kind, "flags": flags, "people": int(people), "place": place,
                "landmark": landmark, "name": name or "Unknown", "phone": phone,
                "details": details, "informed": called,
                "lat": ai.PLACES[place.lower()][0], "lon": ai.PLACES[place.lower()][1],
            }
            db.add(report)
            s.saved = f"Saved. Reference {report['ref']}. The form is ready for the next call."
            s.call += 1
            s.kind = None
            st.rerun()

with st.expander("All emergency numbers (India)"):
    for n, label in NUMBERS.items():
        st.write(f"**{n}**: {label}")

st.divider()
st.subheader("Recent calls")
rows = db.reports()[-5:][::-1]
if rows:
    st.dataframe(
        [{"Ref": r.get("ref"), "Time": r.get("time", "")[11:16], "Type": r.get("type"),
          "Place": r.get("place"), "People": r.get("people"),
          "Informed": ", ".join(r.get("informed", []))} for r in rows],
        hide_index=True,
    )
else:
    st.caption("No calls yet.")
