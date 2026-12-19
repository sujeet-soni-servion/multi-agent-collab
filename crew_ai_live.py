"""Multi-agent example using crewAI
   Offline: a mock LLM(crewai BaseLLM) answers per role tag, no api key needed.
   CrewAI has no loop-back, so the researcher -> reviewer revise loop is plain python that re-run small crew
"""
import json, os, time
from crewai import Agent, Task, BaseLLM, Crew, Process, LLM
import logging; 
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)

from report import consolidate

MAX_PASSES=3
REQUEST="FAQ bot that keeps a log and escalates angry customers"
os.environ["CREWAI_TRACING_ENABLED"] = "false"
llm=LLM(model="ollama/llama3.2", base_url="http://localhost:11434", temperature=0, max_tokens=400, context_window_size=4096)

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


def all_json(text):
    dec, out, i = json.JSONDecoder(), [], 0
    while (i := text.find("{", i)) != -1:
        try:
            o, end=dec.raw_decode(text[i:]);
            out.append(o);
            i += end;
        except ValueError: i =+ 1
    return out;

def researcher_task(todo, **kw):
    return Task(description=f"For each requirement give one short technical tip. Requirements: {json.dumps(todo)}. "
        'Final answer ONLY JSON: {"findings": {"<requirement text exactly as given>": "<tip>"}}',
        expected_output="JSON findings", agent=researcher, **kw)

def reviewer_task(spec, **kw):
    return Task(description=f"Requirements: {json.dumps(spec)}. The tips given so far are in the context. "
        'List the requirements that have NO tip. Final answer ONLY JSON: {"gaps": []}',
        agent=reviewer, expected_output="JSON gaps", **kw)


agent= lambda role, goal: Agent(role=role, goal=goal, backstory=role, llm=llm, allow_delegation=False)
analyst, researcher, reviewer=(agent("Requirement Analyst", "List requirements"),
                               agent("Researcher", "Give one short technical tip per requirement"),
                               agent("Reviewer", "Find requirements with no tip"))
def last(task, key):
    hits=[o for o in all_json(task.output.raw) if isinstance(o, dict) and key in o]
    if not hits: raise SystemExit(f"model gave no json with '{key}':\n{task.output.raw}")
    return hits[-1][key]

t0 = time.time()
t1=Task(description=f'Request: "{REQUEST}". List 3 short requirements. Final answer ONLY JSON: {{"spec": ["..."]}}', 
        agent=analyst, expected_output="JSON spec")
t2=researcher_task(["<the requirements from the context>"], context=[t1])
t2.description = ("For each requirement in the context give one short technical tip. "
    'Final answer ONLY JSON: {"findings": {"<requirement text exactly as given>": "<tip>"}}')
t3=reviewer_task(["<the requirements from the context>"], context=[t1, t2])
t3.description = ("Compare the requirements (task 1) with the tips (task 2). List requirements that have NO tip. "
    'Final answer ONLY JSON: {"gaps": []}')

Crew(agents=[analyst, researcher, reviewer], tasks=[t1, t2, t3], process=Process.sequential).kickoff()
spec, findings, gaps, n = norm(last(t1, "spec")), last(t2,"findings"), norm(last(t3, "gaps")), 1
print(f"reviewer (pass {n}): gaps={gaps or "none"} -> {"approve" if not gaps else "revise"}")


# Revision loop:
while gaps and n < MAX_PASSES:
    n += 1;
    r=researcher_task(gaps)
    v=reviewer_task(spec, context=[r])
   
    v.description += f" Tips given so far for: {json.dumps(list({**findings}))}"
    Crew(agents=[researcher, reviewer], tasks=[r,v], process=Process.sequential).kickoff()
    findings, gaps = last(r,"findings"), norm(last(v, "gaps"))
    print(f"reviewer (pass {n}): gaps={gaps or "none"} -> {"approve" if not gaps else "revise"}")

print(); print(consolidate(REQUEST, findings, gaps, n))
print(f"total {time.time()-t0:.0f}s, passes={n}")
