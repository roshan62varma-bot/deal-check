"""Asks version 3 about each practice wording once and saves the readings. Practice half only; never `final`."""
import json, sys, time
from pathlib import Path
from dealcheck.generate import make, wordings, build_claims
from dealcheck.numbers import write
from dealcheck.slots import FormThenCode, CellsThenCode
from dealcheck.solvers import Ollama
turns, out = int(sys.argv[1]), Path(sys.argv[2])
done = {r["key"] for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
d = make(0, 2, "practice2", clean=True)
info = {"segments": [d.model.sheets["Segments"][f"A{r}"] for r in (4, 5, 6)], "one_offs": 1}
s = FormThenCode(Ollama("qwen2.5-coder:7b"))
for w in range(6):
    for c in build_claims(info, 2):
        for turn in range(turns):
            text = wordings(c, "practice2", info["segments"])[w]
            if f"{turn}|{text}" in done: continue
            d.memo = ["title", text.format(*(write(x.true(d.model.value), x.kind) for x in c.slots))]
            t = time.time(); f = s.read_line(d, 2, turn)
            r = "unchecked" if f is None else CellsThenCode.check(d, 2, f)
            row = {"key": f"{turn}|{text}", "claim": c.name, "turn": turn, "text": text, "formula": f, "right": f not in (None, "NONE") and r is None,
                   "form": s.known[s.request(d, 2, turn)], "seconds": round(time.time() - t, 1)}
            with out.open("a", encoding="utf-8", newline="\n") as o: o.write(json.dumps(row) + "\n")
            if row["right"]: done |= {f"{t}|{text}" for t in range(turns)}
            print("ok " if row["right"] else "BAD", row["seconds"], text, "->", f, flush=True)
print("ALL FINISHED")
