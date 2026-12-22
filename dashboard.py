import json, os
from datetime import datetime
import numpy as np, pandas as pd, streamlit as st, folium
from scipy.optimize import linear_sum_assignment
from streamlit_folium import st_folium
import ai, db
FACILITIES = [  # made-up demo facilities around Visakhapatnam
    {"name": n, "kind": k, "lat": a, "lon": b} for n, k, a, b in [
    ("Hospital A (Maharanipeta)", "Hospital", 17.709, 83.305), ("Hospital B (Gajuwaka)", "Hospital", 17.688, 83.212),
    ("Police Station A (Dwaraka Nagar)", "Police station", 17.728, 83.303), ("Fire Station A (Suryabagh)", "Fire station", 17.714, 83.300),
    ("District Disaster Team", "Disaster team", 17.735, 83.315)]]

st.set_page_config(page_title="Emergency Control Room", page_icon="🚨", layout="wide")
NEEDS = {"Building fire": "fire", "Road accident": "ambulance", "Heart attack": "ambulance", "Minor fall": "ambulance",
         "Flood rescue": "rescue", "Building collapse": "rescue", "Fight": "police"}
TYPE_SCORE = {"Heart attack": 100, "Building collapse": 95, "Building fire": 90, "Road accident": 80,
              "Flood rescue": 70, "Fight": 60, "Minor fall": 30}
ICON = {"fire": "fire", "ambulance": "plus-sign", "rescue": "home", "police": "flag"}
s = st.session_state
for key, start in {"rejected": set(), "last": None, "changes": []}.items():
    s.setdefault(key, start)
s.approved, s.closed = db.dispatches(), db.closed()

with st.sidebar:
    st.header("Controls")
    if st.button("Reset demo data"):
        db.reset(); s.clear(); st.rerun()
    off = st.multiselect("Units out of service", pd.read_csv("resources.csv").id.tolist())
    max_km = st.slider("Maximum travel distance (km)", 1, 30, 20)
    st.subheader("Urgency weights")
    w = np.array([st.slider(n, 0, 100, d) for n, d in
                  [("Severity", 40), ("People affected", 30), ("Incident type", 20), ("Waiting time", 10)]], float)
    w = w / w.sum() if w.sum() else np.full(4, .25)
    st.caption("Used: " + ", ".join(f"{x:.0%}" for x in w))

def km(a, b):
    p1, p2 = np.radians(a["lat"]), np.radians(b["lat"])
    d = np.sin((p2-p1)/2)**2 + np.cos(p1)*np.cos(p2)*np.sin(np.radians(b["lon"]-a["lon"])/2)**2
    return 12742 * np.arcsin(np.sqrt(d))

def load():
    rows = [dict(r, source="Sample data", review=False) for r in pd.read_csv("incidents.csv").to_dict("records")]
    for m in db.reports():
        if m.get("lat") is None and m["place"].lower() not in ai.PLACES:
            continue  # call saved with an old location
        lat, lon = (m["lat"], m["lon"]) if m.get("lat") is not None else ai.PLACES[m["place"].lower()]
        if any(r["type"] == m["type"] and r["lat"] == lat and r["lon"] == lon and r["id"] not in s.closed for r in rows):
            continue  # duplicate report
        review = False
        if m["details"].strip():
            p = ai.model.predict_proba([m["details"].lower()])[0]
            review = ai.model.classes_[p.argmax()] != m["type"] or p.max() < 0.5
        wait = (datetime.now() - datetime.fromisoformat(m["time"])).total_seconds() / 60
        rows.append(dict(id=m["ref"], type=m["type"], need=NEEDS[m["type"]], people=m["people"], lat=lat, lon=lon,
                         severity=min(5, ai.BASE_SEVERITY[m["type"]] + bool(m["flags"])), waiting_min=wait,
                         source=f"{m['name']}, {m['phone']}, {m['place']}", review=review))
    return rows

@st.fragment(run_every=3)
def watch():
    count = len(db.reports())
    if s.setdefault("count", count) != count:
        s.count = count
        st.rerun()
watch()

inc = [r for r in load() if r["id"] not in s.closed]
for r in inc:
    f = [(r["severity"]-1)*25, min(r["people"]*10, 100), TYPE_SCORE[r["type"]], min(r["waiting_min"]/60*100, 100)]
    r["urgency"] = round(float(np.dot(f, w)))
inc.sort(key=lambda r: -r["urgency"])
by_id = {r["id"]: r for r in inc}
units = {u["id"]: u for u in pd.read_csv("resources.csv").to_dict("records")}

def fits(i, u):
    return (u["type"] == i["need"] and u["id"] not in off and u["capacity"] >= i["people"]
            and km(i, u) <= max_km and (i["id"], u["id"]) not in s.rejected)

s.approved = {i: u for i, u in s.approved.items() if i in by_id and u not in off}
plan = dict(s.approved)
open_i = [r for r in inc if r["id"] not in plan]
free = [u for u in units.values() if u["id"] not in plan.values()]
val = np.array([[1000 + i["urgency"]*10 - km(i, u) if fits(i, u) else 0 for u in free] for i in open_i])
if val.size:
    for a, b in zip(*linear_sum_assignment(val, maximize=True)):
        if val[a, b] > 0:
            plan[open_i[a]["id"]] = free[b]["id"]
s.approved.update(plan)
db.save_dispatches(s.approved)
now = {i: plan.get(i, "waiting") for i in by_id}
if s.last is not None and now != s.last:
    s.changes = [f"{i}: {s.last.get(i, 'new')} to {u}" for i, u in now.items() if s.last.get(i) != u]
s.last = now

st.title("🚨 Emergency control room")
a, b, c, d = st.columns(4)
a.metric("Active incidents", len(inc), border=True)
b.metric("Critical (70+)", sum(r["urgency"] >= 70 for r in inc), border=True)
c.metric("Units free", len(units) - len(set(s.approved.values()) | set(off)), border=True)
d.metric("Waiting for a unit", sum(v == "waiting" for v in now.values()), border=True)
if s.changes:
    st.warning("**Plan changed:** " + " | ".join(s.changes))

left, right = st.columns([5, 6])
with right:
    m = folium.Map(location=[17.735, 83.29], zoom_start=12, tiles="CartoDB positron")
    for r in inc:
        color = "red" if r["urgency"] >= 70 else "orange" if r["urgency"] >= 45 else "green"
        folium.CircleMarker([r["lat"], r["lon"]], radius=12, color=color, fill=True,
                            tooltip=f"{r['id']} {r['type']}").add_to(m)
    for u in units.values():
        folium.Marker([u["lat"], u["lon"]], tooltip=f"{u['id']} {u['type']}", icon=folium.Icon(
            color="gray" if u["id"] in off else "blue", icon=ICON[u["type"]])).add_to(m)
    for i, u in plan.items():
        folium.PolyLine([[by_id[i]["lat"], by_id[i]["lon"]], [units[u]["lat"], units[u]["lon"]]],
                        color="#3b9dff", dash_array=None if i in s.approved else "6").add_to(m)
    st_folium(m, height=520, use_container_width=True, returned_objects=[])
    st.subheader("Units")
    st.dataframe(pd.DataFrame([{"Unit": k, "Type": u["type"], "Capacity": u["capacity"],
        "Status": "Out of service" if k in off else "Dispatched" if k in s.approved.values() else "Available"}
        for k, u in units.items()]), hide_index=True, use_container_width=True)

with left:
    st.subheader("Incident queue")
    with st.container(height=760):
        for r in inc:
            i, u = r["id"], plan.get(r["id"])
            with st.container(border=True):
                level, color = ("Critical", "red") if r["urgency"] >= 70 else ("High", "orange") if r["urgency"] >= 45 else ("Low", "green")
                st.badge(f"{level} {r['urgency']}", color=color)
                st.markdown(f"**{r['type']}** ({i}), {r['people']} affected")
                st.caption(f"{r['source']}. Waiting {r['waiting_min']:.0f} min")
                if r["review"]:
                    st.warning("Description does not match the type. Call back to verify.")
                if not u:
                    st.error(f"No {r['need']} unit free within limits")
                    kinds = {"ambulance": ["Hospital"], "police": ["Police station"], "fire": ["Fire station"], "rescue": ["Disaster team"]}
                    near = sorted((f for f in FACILITIES if f["kind"] in kinds[r["need"]]), key=lambda f: km(r, f))
                    tried, state = db.alert(i)
                    if tried >= len(near):
                        st.warning("All backup services declined. Escalate by phone.")
                        continue
                    f = near[tried]
                    db.set_alert(i, tried, state)
                    st.info(f"Backup (simulated): **{f['name']}**, {km(r, f):.1f} km. {state}")
                    x, y = st.columns(2)
                    if x.button("They accepted", key="y"+i):
                        db.set_alert(i, tried, "Accepted"); st.rerun()
                    if y.button("They declined", key="n"+i):
                        db.set_alert(i, tried+1, "Alert sent"); st.rerun()
                    continue
                dist = km(r, units[u])
                st.write(f"Dispatched: **{u}**, {dist:.1f} km, about {max(1, round(dist*2))} min")
                x, y = st.columns(2)
                if x.button("Mark resolved", key="d"+i):
                    db.close(i); st.rerun()
                if y.button("Change unit", key="r"+i):
                    s.approved.pop(i, None); s.rejected.add((i, u))
                    db.save_dispatches(s.approved); st.rerun()
