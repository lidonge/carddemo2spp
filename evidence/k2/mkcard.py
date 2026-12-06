"""Write a SPEC v1 rule card (business prose only, no source text) for one calculate."""
import json, sys

def card(name, purpose, header, inputs, outputs, rules, errors=(), invariants=(), differences=()):
    return {
        "version": 1,
        "unit": {"name": name, "kind": "function", "language": "cobol", "file": "none"},
        "purpose": purpose,
        "inputs": [{"name": n, "type_or_field": t} for n, t in inputs],
        "outputs": [{"name": n, "type_or_field": t} for n, t in outputs],
        "rules": [{"when": w, "then": t} for w, t in rules],
        "branches": [], "errors": list(errors), "quantum": [], "persistence": [], "calls": [],
        "invariants": list(invariants), "differences": list(differences),
        "target": {"header": header},
    }

def write(path, c):
    with open(path, "w") as f:
        json.dump(c, f, indent=1)
        f.write("\n")
