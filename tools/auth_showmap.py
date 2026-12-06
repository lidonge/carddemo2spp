import json, sys
sys.path.insert(0, "tools")  # run from the repository root: python3 tools/auth_showmap.py COPAUS0C CASE...
from auth_maps import layout
prog = sys.argv[1]
r = json.load(open(f"evidence/auth-oracle-{prog}.json"))
byn = {x["case"]: x for x in r}
mem = {"COPAUS0C": "COPAU00", "COPAUS1C": "COPAU01"}[prog]
L = layout(mem)
for name in sys.argv[2:]:
    x = byn[name]
    print("==", name, x["facts"].get("commarea"), x["facts"]["steps"])
    print(" error", x["oracle"]["error"], "fraudCalls", x["oracle"]["fraudCalls"])
    for i, s in enumerate(x["oracle"]["steps"]):
        m = s["map"]
        print(" step", i, "resp", s["resp"], "xctl", s["xctl"] and s["xctl"][0]["program"], "ret", s["returned"], "events", s["events"], "dli", s["dli"])
        if m:
            for k, (o, n) in L.items():
                t = m[o:o+n]
                if t.strip("\x00") != "" or k.startswith("SEL"):
                    print("   ", k, repr(t), "attr", repr(m[o-5]))
        c = s.get("commarea")
        if c: print("   comm", {k: v for k, v in c.items() if k not in ("cdemoCpvsPaukeyPrevPg",)})
