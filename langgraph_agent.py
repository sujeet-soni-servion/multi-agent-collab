"""Multi-agent example using langgraph
Request: FAQ bot that keeps log and escalate angry customers.
Shows: handoff via shared state + reviewer -> Researcher revise loop.
"""

from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from report import consolidate

class S(TypedDict):
    request: str;
    findings: dict;
    gaps: list;
    spec: list;
    passes: int;
    ok: bool;
    report: str;

GUIDE = {
    "answer FAQs": "retrival over FAQ docs",
    "keep log": "append-only structured log",
    "escalate angry customers": "sentiment check, hand off to human queue below confidence threshold"
}

def analyst(s):
    return {"spec": ["answer FAQs", "keep log", "escalate angry customers"], "passes": 0}

def researcher(s):
    todo= s["gaps"] if s.get("gaps") else s["spec"][:2]
    f=dict(s.get("findings", {}));
    f.update({r: GUIDE[r] for r in todo})
    return {"findings": f, "passes": s["passes"]+ 1}

def reviewer(s):
    gaps=[r for r in s["spec"] if r not in s["findings"]]
    print(f"reviewer (pass {s["passes"]}): gaps=[{gaps or "none"} -> {"approve" if not gaps else "revise"}]")
    return {"gaps": gaps, "ok": not gaps}

def report(s):
    return {"report": consolidate(s["request"], s["findings"], s["gaps"], s["passes"])}

g = StateGraph(S)

for n, f in [("analyst", analyst),("researcher", researcher),("reviewer", reviewer),("report", report)]: g.add_node(n,f)
g.add_edge(START, "analyst");g.add_edge("analyst", "researcher");g.add_edge("researcher", "reviewer");
g.add_conditional_edges("reviewer", lambda s: "report" if s["ok"] else "researcher")
g.add_edge("report", END)

if __name__ == "__main__":
    out=g.compile().invoke({"request": "append-only structured log"})
    print();
    print(out["report"])