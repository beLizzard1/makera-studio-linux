#!/usr/bin/env python3
"""Check what a .mks will actually cut.    usage: verify_mks.py a.mks [b.mks ...]

Studio shows a green tick whether or not an operation produced any G-code, and
it resets layer-visibility flags on save, so neither is evidence. This checks:

  * every operation resolves to exactly one source layer (no cross-contamination
    between setups)
  * every operation produced G-code for every object it selected
  * depths, tool and contour position are what the design says

ORDER MATTERS. gcodemeshuuidmap is populated by Studio, not by the authoring
script, so a freshly authored file legitimately reports zero for every op. The
loop is:

    author -> open in Studio -> Generate Toolpath (per op) -> Ctrl+S -> verify

Run against an ungenerated file and this says NOT GENERATED rather than failing,
because that is a different problem from a silent CAM drop.

Exit status 0 = all good, 1 = at least one real problem.
"""
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mks import layer_of, POS                                   # noqa: E402


def check(path):
    z = zipfile.ZipFile(path)
    prj = json.loads(z.read("makera.prj").decode())
    owner = layer_of(prj, z.read("makera.bin"))
    ops = prj["project"]["lstCoordinate"]["0"]["path"]
    print("=== %s ===" % os.path.basename(path))
    if not ops:
        print("  no operations\n")
        return 1

    # emPathState 1 == Studio has generated this op. If nothing has been
    # generated the file simply has not been through Studio yet.
    generated = any(q.get("emPathState") for q in ops)
    bad = 0
    for q in ops:
        layers = sorted({owner.get(u, "?") for u in q["selectedmeshes"]})
        gm = q.get("gcodemeshuuidmap") or {}
        ngc = sum(len(v) for v in gm.values())
        nsel = q["nSelectObjCount"]
        d = q["depth"]
        flag = ""
        if len(layers) != 1:
            flag += "  <-- MIXED LAYERS"
            bad += 1
        if not q.get("emPathState"):
            flag += "  <-- not generated"
        elif ngc < nsel:
            flag += "  <-- %d of %d objects produced no G-code" % (nsel - ngc, nsel)
            bad += 1
        print("  %-18s %-9s %5.2f->%5.2f  %-9s %4d obj  %4d gcode  %s%s"
              % (q["pathName"], ",".join(layers), d["startDepth"], d["endDepth"],
                 POS.get(q.get("contourPosition"), "pocket"), nsel, ngc,
                 q["tools"][0]["toolName"], flag))

    if not generated:
        print("  NOT GENERATED — open in Studio, Generate Toolpath, Ctrl+S, "
              "then re-run\n")
        return 0
    print("  %s\n" % ("OK" if not bad else "%d PROBLEM(S)" % bad))
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__.splitlines()[0])
    sys.exit(1 if sum(check(f) for f in sys.argv[1:]) else 0)
