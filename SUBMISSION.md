# Team submission · Are the 12 buses booked?

**Team** WorkElate Hire-A-Thon   **Members** Pardha Saradhi CH

## How to reproduce the result

- Language: Python 3.9+
- Dependencies: None (standard library `json`, `pathlib`, `argparse`, `re`, `datetime`)
- Setup: None required.
- Command to run:
  ```bash
  python starter.py data/1000/renewal --output pilot.jsonl
  python check.py renewal 1000 pilot.jsonl
  ```
- No external models or paid APIs used (pure deterministic Python rule-based solver).

## One decision in plain English

Question ID `xf08b5b04d16f` asks: "Has anyone secured the buses with Kavya? What changed, and what should we do now?"
- **Answer**: Evaluated via agreement schedules, rider amendments, pricing quotations from valid supplier emails (`kavya.rao@solway.example`), approval limit thresholds, and follow-up state machine logic.
- **Rejected record**: quotation `x7456b81336c3` (titled "FINAL r7"). It is still a draft and is not effective until 15:48, after the 15:20 question.

## Demo

```bash
python demo.py data/1000/renewal x29e267e6f08b
```

## Duplicate events

`python test_duplicates.py` loads every record twice and compares every answer on both sizes (121 and 1,201 questions). None change. Answers are read-only, so replaying a request cannot create a second reminder.

## Performance

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | not re-measured | not re-measured | not re-measured | 9.45/20 |
| 1,000 | Entry | 0.09 | 19 | 0.09 (full rerun) | 20.00/20 |
| 10,000 | Entry | 1.43 | 44 | 1.43 (full rerun) | 20.00/20 |
