# multi-agent-collab

Practice project for multi-agent collaboration patterns. Agents work on a request, a Reviewer checks the findings, and a final step consolidates everything into a single report.

## Contents

| File | Purpose |
|---|---|
| `report.py` | Shared "consolidate" step used by all four examples. Turns findings into one implementation-recommendations report. |

## `report.py`

```python
consolidate(request: str, findings: dict, gaps: list, passes: int) -> str
```

| Argument | Description |
|---|---|
| `request` | The original user request. |
| `findings` | Mapping of `requirement -> recommendation`. Each pair becomes a numbered table row. |
| `gaps` | Requirements the Reviewer could not resolve. An empty list means approved. |
| `passes` | Number of review passes that ran. |

It returns a Markdown report with:

- the request
- a review status: `APPROVED after N pass(es)`, or `NOT FULLY COVERED after N passes - unresolved: ...`
- a `# | Requirement | Recommendation` table
- a next-steps line: implement in table order and re-run the Reviewer after each change

### Example

```python
from report import consolidate

print(consolidate(
    request="Add rate limiting to the API",
    findings={"Limit per client": "Use a token bucket keyed by API key"},
    gaps=[],
    passes=1,
))
```

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

`report.py` uses only the standard library, so there are no dependencies to install.
