"""Multi-agent example using langgraph
Request: FAQ bot that keeps log and escalate angry customers.
Shows: handoff via shared state + reviewer -> Researcher revise loop.
"""

import time, json
from typing import TypedDict
from langchain_ollama import ChatOllama
from langgraph.graph import StateGraph, START, END

from report import consolidate

llm=ChatOllama(model="llama3.2", temperature=0, format="json", num_predict=400)
MAX_PASSES=3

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

def ask(prompt, key, tries=3):
    for _ in range(tries):
        t=time.time();
        out=json.loads(llm.invoke(prompt).content);
        print(f"[llm call : {time.time()-t:.0f}s ]")
        if isinstance(out, dict) and key in out:
            return out;
        print(f"  model reply lacked '{key}', retrying")
    raise SystemExit(f"model never returned '{key}': {out}")

def norm(items):
    return [i if isinstance(i, str) else next((v for v in i.values() if isinstance(v, str)), str(i)) for i in items]


def analyst(s):
    r=ask(f"Request: '{s["request"]}'. List 3 short requirements. Reply JSON: {{'spec':['...']}}", "spec")
    return {"spec": norm(r["spec"]), "passes": 0}

def researcher(s):
    todo= s.get("gaps") or s["spec"]
    r=ask(f'For each requirement give one short technical tip. Requirements: {json.dumps(todo)}'
          'Reply JSON: {"findings": {"<requirement text exactly as given>": "<tip>"}}', "findings")
    f=dict(s.get("findings", {}));
    f.update(r["findings"])
    return {"findings": f, "passes": s["passes"]+ 1}

def reviewer(s):
    r=ask(f'Requirements: {json.dumps(s["spec"])}. Requirements that already have a tip: {json.dumps(list(s["findings"]))}'
          'List the requirement that have NO tip. Reply JSON: {"gaps": []}', "gaps")
    gaps= norm(r["gaps"]); 
    truth = [x for x in s["spec"] if x not in s["findings"]]
    print(f"reviewer (pass {s["passes"]}): gaps={gaps or "none"} | script's exact-match check: {truth or 'none'}")
    return {"gaps": gaps }

def report(s):
    return {"report": consolidate(s["request"], s["findings"], s["gaps"], s["passes"])}

g = StateGraph(S)

for n, f in [("analyst", analyst),("researcher", researcher),("reviewer", reviewer),("report", report)]: g.add_node(n,f)
g.add_edge(START, "analyst");g.add_edge("analyst", "researcher");g.add_edge("researcher", "reviewer");
g.add_conditional_edges("reviewer", lambda s: "report" if not s["gaps"] or s["passes"] >= MAX_PASSES else "researcher")
g.add_edge("report", END)

if __name__ == "__main__":
    out=g.compile().invoke({"request": "FAQ bot that keeps a log and escalates angry customers"})
    print();
    print(out["report"])