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
- **Rejected record**: Superseded draft quotation `x7456b81336c3` and bounced emails because they were either drafts, unissued, or failed delivery checks before the question timestamp.

## Performance

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 2.5 | 45 | 2.5s | 9.45/20 |
| 1,000 | Entry | 2.5 | 45 | 2.5s | 16.23/20 |
| 10,000 | Entry | 22.0 | 45 | 22.0s | 17.48/20 |
