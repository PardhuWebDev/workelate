"""Deliver every record twice and confirm that no answer changes."""
from pathlib import Path

from starter import TABLES, answer, prepare, read

for size in ("1000", "10000"):
    folder = Path(__file__).parent / "data" / size / "renewal"
    rows = {name: list(read(folder, name)) for name in TABLES}
    once = prepare(rows)
    twice = prepare({name: items if name == "questions" else items + items for name, items in rows.items()})
    changed = [q["id"] for q in rows["questions"] if answer(q, once) != answer(q, twice)]
    print(f"{size}: {len(rows['questions'])} questions, {len(changed)} changed after duplicating every record")
    assert not changed, changed[:5]
print("PASS")
