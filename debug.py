import json
from pathlib import Path
from collections import Counter
base = Path("data/1000/renewal")
def load(name):
    return [json.loads(l) for l in (base/(name+".jsonl")).open(encoding="utf-8") if l.strip()]
staff = load("staff")
print("roles:", Counter(s.get("role") for s in staff))
sby = {s["id"]: s for s in staff}
# sample staff per role
seen=set()
for s in staff:
    r=s.get("role")
    if r not in seen:
        seen.add(r)
        print("sample", r, s)
tasks = {t["id"]: t for t in load("tasks")}
handoffs = load("handoffs")
print("handoff sample", handoffs[:2])
print("handoff keys", handoffs[0].keys() if handoffs else None)
print("handoff status", Counter(h.get("status") for h in handoffs))
# who are origins? check staff role of origin
print("origin roles", Counter(sby.get(t.get("origin"),{}).get("role") for t in tasks.values()))
print("owner roles", Counter(sby.get(t.get("owner"),{}).get("role") for t in tasks.values()))
# POLICIES
pol = load("policy")
print("policy sample", pol[0])
print("policy vp roles", Counter(sby.get(p.get("vp"),{}).get("role") for p in pol))
print("policy finance roles", Counter(sby.get(p.get("finance"),{}).get("role") for p in pol))
# CHAT writers vs policy
chats = load("chat")
print("chat writer roles", Counter(sby.get(c.get("writer"),{}).get("role") for c in chats))
print("chat sample", chats[0])
# MAIL HOLD senders: delivered, body startswith HOLD
mails = load("mail")
print("mail delivery", Counter(m.get("delivery") for m in mails))
print("mail sample", mails[0])
holds = [m for m in mails if (m.get("body") or "").startswith("HOLD ")]
print("holds count", len(holds), "delivered", sum(1 for m in holds if m.get("delivery")=="delivered"))
# map sender email? mail has sender/to as emails or ids?
print("hold sample full", holds[0] if holds else None)
# staff email map
semail = {s.get("email"): s for s in staff}
for m in holds[:15]:
    sender = m.get("sender")
    st = semail.get(sender) or sby.get(sender)
    print(m.get("id"), "| sender:", sender, "| staff:", st, "| to:", m.get("to"), "| del:", m.get("delivery"), "| at:", m.get("at"), "| body:", (m.get("body") or "")[:60])
