"""Multi-agent example using crewAI
   Offline: a mock LLM(crewai BaseLLM) answers per role tag, no api key needed.
   CrewAI has no loop-back, so the researcher -> reviewer revise loop is plain python that re-run small crew
"""
import json, os
from crewai import Agent, Task, BaseLLM, Crew, Process
import logging; 
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)

from report import consolidate

os.environ["CREWAI_TRACING_ENABLED"] = "false"

GUIDE = {"answer FAQs": "retrieval over FAQ docs",
         "keep log": "append-only structured log",
         "escalate angry customers": "sentiment check, hand off to human queue below confidence threshold"}
KEYS = {"spec", "findings", "gaps"}

def all_json(text):
    dec, out, i = json.JSONDecoder(), [], 0
    while (i := text.find("{", i)) != -1:
        try:
            o, end=dec.raw_decode(text[i:]);
            out.append(o);
            i += end;
        except ValueError: i =+ 1
    return out;

class MockLLM(BaseLLM):
    def __init__(self):
        super().__init__(model="mock")
    def supports_function_calling(self): return False;
    def call(self, messages, *a, **k):
        text= messages if isinstance(messages, str) else "\n".join(m["content"] for m in messages)
        ctx = {}
        for o in all_json(text):
            if isinstance(o, dict) and KEYS & o.keys():
                ctx.update(o);
        if "[ROLE:analyst]" in text:
            return json.dumps({"spec": list(GUIDE)});
        if "[ROLE:researcher]" in text:
            todo=ctx.get("gaps") or ctx["spec"][:2]
            f=dict(ctx.get("findings", {}))
            f.update({r: GUIDE[r] for r in todo})
            return json.dumps({"findings": f })
        if "[ROLE:reviewer]" in text:
            gaps= [r for r in ctx["spec"] if r not in ctx["findings"]]
            return json.dumps({"gaps": gaps})
        return "{}"

llm=MockLLM()
agent= lambda role, goal: Agent(role=role, goal=goal, backstory=role, llm=llm, allow_delegation=False)
analyst, researcher, reviewer=(agent("Requirement Analyst", "List requirements"),
                               agent("Researcher", "Give guidance per requirement"),
                               agent("Reviewer", "Check every point in requirement"))
def last(task):
    return all_json(task.output.raw)[-1];

t1=Task(description="[ROLE:analyst] List requirements for: FAQ bot that keeps a log and escalates angry customers", 
        agent=analyst, expected_output="JSON spec")
t2=Task(description="[ROLE:researcher] Give guidance per requirement ", agent=researcher, expected_output="JSON findings", context=[t1])
t3=Task(description="[ROLE:reviewer] Check every point in requirement", agent=reviewer, expected_output="JSON gaps", context=[t1, t2])

Crew(agents=[analyst, researcher, reviewer], tasks=[t1, t2, t3], process=Process.sequential).kickoff()
spec, findings, gaps, n = last(t1)["spec"], last(t2)["findings"], last(t3)["gaps"], 1
print(f"reviewer (pass {n}): gaps={gaps or "none"} -> {"approve" if not gaps else "revise"}")


# Revision loop:
while gaps and n < 3:
    n += 1;
    data= json.dumps({"spec": spec, "findings": findings, "gaps": gaps})
    r=Task(description=f"[ROLE:researcher] Fix the gaps. Data:{data}", agent=researcher, expected_output="JSON findings")
    v=Task(description="[ROLE:reviewer] re-check the coverage.", agent=reviewer, expected_output="JSON gaps", context=[r])

    v.description += f" Data: {json.dumps({"spec": spec})}"
    Crew(agents=[researcher, reviewer], tasks=[r,v], process=Process.sequential).kickoff()
    findings, gaps = last(r)["findings"], last(v)["gaps"]
    print(f"reviewer (pass {n}): gaps={gaps or "none"} -> {"approve" if not gaps else "revise"}")

    print(); print(consolidate("FAQ bot that keeps a log and escalates angry customers", findings, gaps, n))
