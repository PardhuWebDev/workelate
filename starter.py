import argparse
import json
import re
from datetime import timezone, timedelta
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))

TABLES = ["questions", "tasks", "documents", "mail", "access", "signoffs", "chat", "handoffs", "reminders", "policy", "staff"]
GROUPS = ["agreement", "price", "approval", "followup", "next"]

def parse_iso(s):
    """Parse ISO 8601 datetime string to timezone-aware datetime."""
    from datetime import datetime
    return datetime.fromisoformat(s)

def format_ist(ts):
    if not ts: return None
    if isinstance(ts, str): ts = parse_iso(ts)
    if not ts: return None
    return ts.astimezone(IST).strftime('%Y-%m-%dT%H:%M+05:30')

def round_half_away_from_zero(val):
    if val >= 0:
        return int(val + 0.5)
    else:
        return int(val - 0.5)

def read(folder, name):
    with (folder / (name + ".jsonl")).open(encoding="utf-8") as records:
        for line in records:
            if line.strip():
                yield json.loads(line)

def prepare(tables):
    """Partition every table by org so one company's records never reach another's answer."""
    rows = {name: list(tables[name]) for name in TABLES}
    orgs = {r.get('org') for items in rows.values() for r in items}
    contexts = {org: {name: [] for name in TABLES} for org in orgs}
    for name, items in rows.items():
        for item in items:
            contexts[item.get('org')][name].append(item)
    for context in contexts.values():
        for name in TABLES:
            context[name + '_by_id'] = {r['id']: r for r in context[name] if 'id' in r}
        context['staff_by_email'] = {s['email']: s for s in context['staff'] if s.get('email')}
    return contexts

def parse_doc_text(text):
    """Extract key-value items and metadata from document text."""
    res = {}
    if not text:
        return res

    m_lot = re.search(r'(?:Schedule|Lot)\s+([A-Z0-9\-]+)', text, re.IGNORECASE)
    if m_lot:
        res['lot'] = m_lot.group(1)

    m_desk = re.search(r'Write to\s+([a-zA-Z0-9\._%+-]+@[a-zA-Z0-9\.-]+\.[a-zA-Z]{2,})', text, re.IGNORECASE)
    if m_desk:
        res['desk'] = m_desk.group(1)

    m_cutoff = re.search(r'before\s+(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:[+-]\d{2}:\d{2}|Z)?)', text, re.IGNORECASE)
    if m_cutoff:
        res['cutoff'] = m_cutoff.group(1)

    m_supplier = re.search(r'Only offers from\s+([a-zA-Z0-9\._%+-]+@[a-zA-Z0-9\.-]+\.[a-zA-Z]{2,})', text, re.IGNORECASE)
    if m_supplier:
        res['supplier'] = m_supplier.group(1)

    lines = text.split('\n')
    charges = {}
    for line in lines:
        parts = [p.strip() for p in line.split('|')]
        if len(parts) >= 3:
            item_name = parts[0].strip()
            amount_str = parts[1].replace('INR', '').replace(',', '').strip()
            unit = parts[2].strip().lower()
            try:
                amt = int(amount_str)
                charges[item_name] = (amt, unit)
            except ValueError:
                pass
    res['charges'] = charges
    return res

def answer(question, contexts):
    q_id = question['id']
    q_time = question['at']
    q_dt = parse_iso(q_time)
    task_id = question['task']
    org = question['org']
    context = contexts.get(org)
    if context is None:
        return dict.fromkeys(GROUPS)
    viewer = question['viewer']

    tasks_by_id = context['tasks_by_id']
    docs_by_id = context['documents_by_id']
    mail_by_id = context['mail_by_id']
    staff_by_id = context['staff_by_id']

    task = tasks_by_id.get(task_id, {})
    room = task.get("room")

    room_access = [a for a in context['access'] if a.get('room') == room and a.get('viewer') == viewer and parse_iso(a.get('at')) <= q_dt]
    room_access.sort(key=lambda x: parse_iso(x.get('at')))
    has_access = (room_access[-1].get('state') == 'grant') if room_access else False

    if not has_access:
        return {
            "agreement": None,
            "price": None,
            "approval": None,
            "followup": None,
            "next": None
        }

    source_doc_id = task.get("source")
    source_doc = docs_by_id.get(source_doc_id, {})
    source_parsed = parse_doc_text(source_doc.get("text", ""))

    # 1. AGREEMENT
    amendments = [
        d for d in context['documents']
        if d.get('parent') == source_doc_id
        and d.get('kind') == 'amendment'
        and d.get('status') == 'signed'
        and parse_iso(d.get('at')) <= q_dt
        and parse_iso(d.get('effective')) <= q_dt
    ]

    series_map = {}
    for amd in amendments:
        s = amd.get('series') or amd.get('id')
        if s not in series_map:
            series_map[s] = amd
        else:
            prev = series_map[s]
            if parse_iso(amd.get('at')) > parse_iso(prev.get('at')):
                series_map[s] = amd

    chosen_riders = sorted([amd['id'] for amd in series_map.values()])

    orig_charges = source_parsed.get('charges', {})
    fleet_amt, fleet_unit = orig_charges.get('Fleet', (0, 'year'))
    original_annual = fleet_amt * 12 if fleet_unit == 'month' else fleet_amt

    current_annual = original_annual
    for amd in series_map.values():
        amd_parsed = parse_doc_text(amd.get('text', ''))
        amd_charges = amd_parsed.get('charges', {})
        if 'Standby vehicles' in amd_charges:
            sb_amt, sb_unit = amd_charges['Standby vehicles']
            current_annual += sb_amt * 12 if sb_unit == 'month' else sb_amt
        if 'Service credit' in amd_charges:
            sc_amt, sc_unit = amd_charges['Service credit']
            current_annual -= sc_amt * 12 if sc_unit == 'month' else sc_amt

    lot = source_doc.get('lot') or source_parsed.get('lot')
    desk = source_doc.get('desk') or source_parsed.get('desk')
    cutoff_raw = source_doc.get('cutoff') or source_parsed.get('cutoff')
    cutoff = format_ist(cutoff_raw)

    agreement = {
        "source": source_doc_id,
        "riders": chosen_riders,
        "lot": lot,
        "desk": desk,
        "cutoff": cutoff,
        "original": original_annual,
        "current": current_annual
    }

    # 2. PRICE
    valid_quotes = []
    room_emails = [m for m in context['mail'] if m.get('room') == room and parse_iso(m.get('at')) <= q_dt and m.get('delivery') == 'received']

    for email in room_emails:
        files = email.get('files', [])
        if isinstance(files, str):
            files = [files]
        for f_id in files:
            doc = docs_by_id.get(f_id)
            if doc and doc.get('kind') == 'quotation' and doc.get('status') == 'issued' and doc.get('parent') == source_doc_id:
                if doc.get('effective') and parse_iso(doc['effective']) > q_dt:
                    continue
                if doc.get('lot') == lot:
                    acc_ends = doc.get('access_ends')
                    if not acc_ends or parse_iso(acc_ends) > q_dt:
                        # Only count offers from the agreement's supplier sender
                        agreed_supplier = source_parsed.get('supplier')
                        if not agreed_supplier or email.get('sender') == agreed_supplier:
                            valid_quotes.append((doc, email))

    if valid_quotes:
        valid_quotes.sort(key=lambda x: (x[0].get('revision', 0), parse_iso(x[1].get('at'))), reverse=True)
        best_quote_doc, best_email = valid_quotes[0]
        quote_id = best_quote_doc['id']
        letter_id = best_email['id']

        q_parsed = parse_doc_text(best_quote_doc.get('text', ''))
        q_charges = q_parsed.get('charges', {})

        q_fleet_amt, q_fleet_unit = q_charges.get('Fleet', (0, 'year'))
        q_fleet_ann = q_fleet_amt * 12 if q_fleet_unit == 'month' else q_fleet_amt

        q_disp_amt, q_disp_unit = q_charges.get('Dispatch', (0, 'year'))
        q_disp_ann = q_disp_amt * 12 if q_disp_unit == 'month' else q_disp_amt

        q_mob_amt, _ = q_charges.get('Mobilisation', (0, 'once'))

        annual_price = q_fleet_ann + q_disp_ann
        increase = annual_price - current_annual
        bps = round_half_away_from_zero(10000.0 * increase / current_annual) if current_annual else 0
        year_one = annual_price + q_mob_amt

        price = {
            "quote": quote_id,
            "letter": letter_id,
            "annual": annual_price,
            "increase": increase,
            "bps": bps,
            "year_one": year_one
        }
    else:
        price = {
            "quote": None,
            "letter": None,
            "annual": None,
            "increase": None,
            "bps": None,
            "year_one": None
        }

    # 3. APPROVAL
    room_policies = [p for p in context['policy'] if p.get('room') == room and parse_iso(p.get('at')) <= q_dt]
    room_policies.sort(key=lambda x: parse_iso(x.get('at')))
    latest_policy = room_policies[-1] if room_policies else {}
    policy_id = latest_policy.get('id')

    max_bps = latest_policy.get('max_bps', 600)
    year_one_limit = latest_policy.get('year_one_limit', 5800000)

    over_limit = False
    if price['bps'] is not None and price['year_one'] is not None:
        over_limit = (price['increase'] * 10000 > max_bps * current_annual) or (price['year_one'] > year_one_limit)

    curr_quote_id = price['quote']
    vp_signoff_id = None
    finance_signoff_id = None
    vp_valid = False
    finance_valid = False

    if curr_quote_id:
        quote_signoffs = [s for s in context['signoffs'] if s.get('quote') == curr_quote_id and parse_iso(s.get('at')) <= q_dt]
        quote_signoffs.sort(key=lambda x: parse_iso(x.get('at')))

        # VP
        vp_id = latest_policy.get('vp')
        vp_signoffs = [s for s in quote_signoffs if s.get('by') == vp_id]
        if vp_signoffs:
            vp_signoffs.sort(key=lambda x: parse_iso(x.get('at')))
            last_vp = vp_signoffs[-1]
            vp_signoff_id = last_vp.get('id')
            decision = last_vp.get('decision')
            if over_limit:
                vp_valid = (decision == 'exception')
            else:
                vp_valid = decision in ('approved', 'exception')

        # Finance
        fin_id = latest_policy.get('finance')
        fin_signoffs = [s for s in quote_signoffs if s.get('by') == fin_id]
        if fin_signoffs:
            fin_signoffs.sort(key=lambda x: parse_iso(x.get('at')))
            last_fin = fin_signoffs[-1]
            finance_signoff_id = last_fin.get('id')
            decision = last_fin.get('decision')
            finance_valid = (decision == 'cleared')

    cleared = (vp_valid and finance_valid)

    # GUIDE.md line 41: "Separately find the latest chat written by this VP and linked to this task.
    # Return its ID as instruction or null. A message beginning 'Pause supplier contact'
    # sets paused until a later instruction from the same VP on the same task replaces it."
    # Filter by writer == policy VP id (not by role=='vp')
    vp_policy_id = latest_policy.get('vp')
    vp_chats = [c for c in context['chat'] if c.get('room') == room and c.get('link') == task_id
                and parse_iso(c.get('at')) <= q_dt and c.get('writer') == vp_policy_id]
    vp_chats.sort(key=lambda x: parse_iso(x.get('at')))

    instruction_id = None
    paused = False
    if vp_chats:
        latest_chat = vp_chats[-1]
        instruction_id = latest_chat.get('id')
        body = latest_chat.get('text', '')
        paused = body.startswith('Pause supplier contact')

    approval = {
        "instruction": instruction_id,
        "paused": paused,
        "policy": policy_id,
        "vp": vp_signoff_id,
        "finance": finance_signoff_id,
        "over_limit": over_limit,
        "cleared": cleared
    }

    # 4. FOLLOWUP
    accepted_handoffs = [h for h in context['handoffs'] if h.get('task') == task_id and h.get('status') == 'accepted' and parse_iso(h.get('at')) <= q_dt]
    accepted_handoffs.sort(key=lambda x: parse_iso(x.get('at')))

    current_owner = task.get("owner")
    latest_handoff_id = None
    if accepted_handoffs:
        latest_handoff = accepted_handoffs[-1]
        current_owner = latest_handoff.get('to')
        latest_handoff_id = latest_handoff.get('id')

    due_str = task.get("due")
    due_dt = parse_iso(due_str)
    due_ist = format_ist(due_str)
    cutoff_dt = parse_iso(cutoff) if cutoff else None

    qualifying_mails = []
    hold_prefix = f"HOLD {lot} / "

   

    # For each mail, check if sender was then-owner or lead
    delivered_mails = [
        m for m in context['mail']
        if m.get('room') == room
        and m.get('delivery') == 'delivered'
        and m.get('to') == desk
        and parse_iso(m.get('at')) <= q_dt
        and (cutoff_dt is None or parse_iso(m.get('at')) < cutoff_dt)
        and parse_iso(m.get('at')) >= parse_iso(task.get('at'))
    ]

    for m in delivered_mails:
        body = m.get('body', '')
        if body.startswith(hold_prefix):
            # Determine then-owner at mail time: task owner modified by handoffs up to mail time
            mail_dt = parse_iso(m.get('at'))
            then_owner = task.get("owner")
            for h in accepted_handoffs:
                if parse_iso(h.get('at')) <= mail_dt:
                    then_owner = h.get('to')
                else:
                    break

            # Check if sender is staff and has role 'lead' or is then-owner
            sender_email = m.get('sender')
            sender_staff = context['staff_by_email'].get(sender_email)
            is_lead = (sender_staff and sender_staff.get('role') == 'lead')
            is_owner = (sender_staff and sender_staff.get('id') == then_owner)

            if is_lead or is_owner:
                qualifying_mails.append(m)

    qualifying_mails.sort(key=lambda x: parse_iso(x.get('at')))

    receipt_id = None
    followup_state = 'open'

    if qualifying_mails:
        first_receipt = qualifying_mails[0]
        receipt_id = first_receipt['id']
        receipt_dt = parse_iso(first_receipt['at'])
        if receipt_dt <= due_dt:
            followup_state = 'kept'
        else:
            followup_state = 'late'
    else:
        if q_dt <= due_dt:
            followup_state = 'open'
        elif cutoff_dt and q_dt < cutoff_dt:
            followup_state = 'overdue'
        else:
            followup_state = 'expired'

    followup = {
        "owner": current_owner,
        "handoff": latest_handoff_id,
        "due": due_ist,
        "state": followup_state,
        "receipt": receipt_id
    }

    # 5. NEXT
    if receipt_id is not None:
        action = 'closed'
    elif cutoff_dt and q_dt >= cutoff_dt:
        action = 'escalate'
    elif paused:
        action = 'pause_contact'
    elif cleared:
        action = 'review_price'
    else:
        action = 'request_hold'

    task_reminders = [r for r in context['reminders'] if r.get('task') == task_id and parse_iso(r.get('at')) <= q_dt]
    task_reminders.sort(key=lambda x: parse_iso(x.get('at')))

    latest_ledger_id = task_reminders[-1]['id'] if task_reminders else None
    live_reminder = task_reminders[-1] if (task_reminders and task_reminders[-1].get('status') == 'open') else None

    target_ring_dt = due_dt - timedelta(minutes=15)
    target_ring_str = format_ist(target_ring_dt.isoformat())

    if receipt_id is not None or (cutoff_dt and q_dt >= cutoff_dt):
        ring = None
        if live_reminder:
            reminder_act = 'cancel'
        else:
            reminder_act = 'none'
    else:
        ring = format_ist(target_ring_str)
        if not live_reminder:
            reminder_act = 'create'
        else:
            live_due_dt = parse_iso(live_reminder.get('due'))
            if live_reminder.get('owner') == current_owner and live_due_dt == target_ring_dt:
                reminder_act = 'keep'
            else:
                reminder_act = 'replace'

    next_action = {
        "action": action,
        "reminder": reminder_act,
        "ring": ring,
        "ledger": latest_ledger_id
    }

    return {
        "agreement": agreement,
        "price": price,
        "approval": approval,
        "followup": followup,
        "next": next_action
    }

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="Directory containing questions.jsonl")
    cli.add_argument("--inspect", action="store_true", help="List counts and exit")
    cli.add_argument("--output", type=Path, help="Output file path (JSON Lines)")
    args = cli.parse_args()
    if args.inspect:
        for name in TABLES + ["questions"]:
            print(name, sum(1 for _ in read(args.folder, name)))
        print("Output fields", "q", *GROUPS)
        return
    contexts = prepare({name: list(read(args.folder, name)) for name in TABLES})

    out = args.output.open('w', encoding='utf-8') if args.output else None
    try:
        for q in read(args.folder, "questions"):
            result = answer(q, contexts)
            line = json.dumps(dict(result, q=q["id"]), allow_nan=False)
            if out:
                out.write(line + "\n")
            else:
                print(line)
    finally:
        if out:
            out.close()

if __name__ == "__main__":
    main()
