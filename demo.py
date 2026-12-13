"""Explain one answer in plain English.  Usage: python demo.py data/1000/renewal x29e267e6f08b"""
import argparse
from pathlib import Path

from starter import TABLES, answer, prepare, read

NEXT = {
    "closed": "The temporary reservation is complete. Price is still a separate matter.",
    "escalate": "The cut-off passed with no valid hold. Flag it internally; the buses are not secured.",
    "pause_contact": "The VP paused supplier contact. Ask the owner to resolve that internally.",
    "review_price": "Price has both approvals and needs human review. The buses are still not reserved.",
    "request_hold": "Ask for a capacity-only hold, leaving time to decide on price.",
}


def explain(folder, qid):
    question = next((q for q in read(folder, "questions") if q["id"] == qid), None)
    if question is None:
        return f"No question {qid} in {folder}"
    contexts = prepare({name: list(read(folder, name)) for name in TABLES})
    r = answer(question, contexts)
    if r["agreement"] is None:
        return "No current access. Nothing can be shown."
    a, p, v, f, n = (r[k] for k in ("agreement", "price", "approval", "followup", "next"))
    money = lambda x: f"INR {x:,}"
    lines = [
        f"Question {qid} at {question['at']}",
        "",
        f"Booked? {'A valid hold was sent' if f['receipt'] else 'No valid hold on record'} (receipt: {f['receipt']}).",
        f"Contract {a['source']}, riders {a['riders']}: lot {a['lot']}, cut-off {a['cutoff']}.",
        f"Current charge {money(a['current'])} a year (original {money(a['original'])}).",
    ]
    if p["quote"]:
        lines.append(f"Quote {p['quote']} in mail {p['letter']}: {money(p['annual'])} a year, "
                     f"change {money(p['increase'])} ({p['bps']} bps), year one {money(p['year_one'])}.")
    else:
        lines.append("No eligible quote.")
    lines += [
        f"Approval under policy {v['policy']}: VP {v['vp']}, Finance {v['finance']}, "
        f"over limit: {v['over_limit']}, cleared: {v['cleared']}. VP instruction: {v['instruction']}.",
        f"Owner {f['owner']} (handoff {f['handoff']}), due {f['due']}, state: {f['state']}.",
        "",
        f"Next: {n['action']}. {NEXT[n['action']]}",
        f"Internal reminder: {n['reminder']}, ring {n['ring']} (ledger {n['ledger']}).",
    ]
    if a["current"] != a["original"] and p["quote"]:
        lines += ["", f"Tempting mistake: comparing the quote with the original {money(a['original'])} "
                      f"instead of the amended {money(a['current'])} gives an increase of "
                      f"{money(p['annual'] - a['original'])}, not {money(p['increase'])}."]
    else:
        lines += ["", "Tempting mistake: treating a price approval as a booking. Only a delivered hold counts."]
    if n["action"] in ("request_hold", "review_price"):
        lines += ["", "Supplier draft (not sent):", f"  To: {a['desk']}",
                  f"  HOLD {a['lot']} / Please hold capacity for this schedule until price is decided."]
    return "\n".join(lines)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("question")
    args = cli.parse_args()
    print(explain(args.folder, args.question))
