#!/usr/bin/env python3
"""Read and author Makera Studio .mks project files.

A .mks is a ZIP holding makera.prj (plain JSON), makera.bin (binary geometry)
and prjImg.png. In Custom 3-Axis mode the operations live in
project.lstCoordinate.0.path[] — each with its own depths, tool block and an
explicit list of selected mesh UUIDs.

makera.bin is opaque: geometry MUST come from a Studio DXF import. The workflow
is therefore to build a "base" project in the GUI containing every vector layer
and no operations, then author job files from it here — which lets us select
objects BY LAYER NAME, exactly, instead of rubber-banding hundreds of objects
and hoping the selection survives the next click. It repeatedly did not.

Typical use:

    import mks
    base  = "03-cam/base.mks"
    tools = json.load(open("tools.json"))
    OPS = [                 # layer,  kind,     start, end,  position, tool key
        ("FACE",  "pocket",  0.0, 3.0,  None, "flat"),
        ("QUOTE", "contour", 3.0, 3.2,  2,    "eng60"),
    ]
    mks.build(base, "03-cam/front.mks", OPS, tools, "front")

See reference/mks-format.md for the schema and the traps.
"""
import json
import os
import re
import shutil
import uuid
import zipfile

UUID_RE = re.compile(rb"[0-9A-Za-z]{8}-[0-9A-Za-z]{4}-[0-9A-Za-z]{4}"
                     rb"-[0-9A-Za-z]{4}-[0-9A-Za-z]{12}")

POS = {0: "Outside", 1: "Inside", 2: "On Vector"}

# Engraving ops are hundreds of separate little contours and the tool retracts
# to safeZ between every one. At the stock default of 15 mm a 700-contour
# pattern spends tens of metres of Z rapid going up and down for nothing. Use
# the low clearance only when the surface is known flat with nothing proud.
SAFE = {"safeZ": 15, "startX": 10, "startY": 10, "startZ": 3}
SAFE_ENGRAVE = {"safeZ": 3, "startX": 10, "startY": 10, "startZ": 3}
RAMPING = {"angle": 1, "rampingType": 0, "rampingZ": 1,
           "rampingdistance": 10, "useRamping": False}


# ------------------------------------------------------------------ unpacking
def read_base(path):
    """-> (open ZipFile, parsed makera.prj dict)"""
    z = zipfile.ZipFile(path)
    prj = json.loads(z.read("makera.prj").decode("utf-8"))
    return z, prj


def layer_meshes(prj, blob):
    """layer name -> [mesh uuid], recovered from the order UUIDs appear in the
    geometry blob: a layer's group UUID is followed by that layer's meshes.

    The mapping is not stored explicitly anywhere. The discriminator is
    empirical but has held across every project tested: geometry meshes are
    referenced exactly twice in makera.bin, while layer-group ids and leftover
    toolpath-output ids appear once.
    """
    imgs = prj["project"]["lstCoordinate"]["0"]["images"]
    groups = {im["list_meshes_uuids"][0]: im["name"] for im in imgs
              if im["list_meshes_uuids"]}
    counts = {}
    for m in UUID_RE.findall(blob):
        counts[m] = counts.get(m, 0) + 1
    order, seen = [], set()
    for m in UUID_RE.findall(blob):
        if m in seen:
            continue
        seen.add(m)
        u = m.decode()
        if u in groups or counts[m] >= 2:
            order.append(u)
    out, cur = {}, None
    for u in order:
        if u in groups:
            cur = groups[u]
            out.setdefault(cur, [])
        elif cur is not None:
            out[cur].append(u)
    # "quote.dxf--QUOTE" -> "QUOTE"; keep the first import of a duplicated layer
    short = {}
    for name, meshes in out.items():
        key = name.split("--")[-1]
        if key.endswith(")"):                       # e.g. BORDER(1), a re-import
            continue
        short.setdefault(key, meshes)
    return short


def layer_of(prj, blob):
    """mesh uuid -> layer name. The inverse of layer_meshes, for verification."""
    owner = {}
    for name, meshes in layer_meshes(prj, blob).items():
        for u in meshes:
            owner[u] = name
    return owner


# ------------------------------------------------------------------ authoring
def guid():
    return "{%s}" % uuid.uuid4()


def make_path(kind, name, tool, meshes, start, end, position, order):
    """One entry for lstCoordinate.0.path[].

    kind      "pocket" (type 0) or "contour" (type 1)
    start/end depth in mm FROM THE ORIGINAL STOCK TOP, not the current surface
    position  contourPosition: 0 Outside, 1 Inside, 2 On Vector (ignored for pockets)
    """
    depth = {"enablelastlayer": False, "endDepth": round(end, 4),
             "finishStepDown": 0, "startDepth": round(start, 4)}
    common = {
        "dPathAngle": 0, "depth": depth, "emPathState": 0,
        "gcodemeshuuidmap": {}, "id": guid(),
        "nSelectObjCount": len(meshes),
        "pathName": "[T%d]%s" % (tool["toolNumber"], name),
        "pathOrder": order, "processingTime": 0,
        "safe": dict(SAFE_ENGRAVE if len(meshes) > 1 else SAFE),
        "selectedmeshes": list(meshes), "showstate": True,
        "stepmesh_face_selection_map": {}, "tools": [tool],
    }
    if kind == "pocket":
        common.update({
            "Ramping_clear": dict(RAMPING), "direction": 0,
            "enablestartposition": False, "parallel_angle": 0,
            "path_direction": 1, "pocket_strategy": 0, "position_offset": 0,
            "spiral": False, "type": 0,
        })
    else:
        common.update({
            "contourPosition": position, "enablestartposition": False,
            "groupid": -1, "helixStartOffset": 0, "offset": 0,
            "ramping": dict(RAMPING), "retractLayerDepth": 0,
            "support_tab_list": [], "supportmeshesuuid": [],
            "tab": {"supportTabs": 0, "tabsAutoNums": 0, "tabsDistance": 30,
                    "tabsHeight": 1, "tabsLayout": 0, "tabsShape": 0,
                    "tabsWidth": 3},
            "type": 1, "useHelix": False, "useHelixRetract": False,
            "workDirection": 1,
        })
    return common


def build(base_path, out_path, ops, tools, project_name, verbose=True):
    """Write a job file from a geometry base.

    ops is a list of (layer, kind, start, end, position, tool_key) and tools is
    a dict of tool_key -> tool block harvested from a saved project.
    """
    z, prj = read_base(base_path)
    blob = z.read("makera.bin")
    meshes = layer_meshes(prj, blob)

    paths = []
    for i, (layer, kind, start, end, position, tool_key) in enumerate(ops):
        sel = meshes.get(layer)
        if not sel:
            raise SystemExit("layer %r not found; have %s"
                             % (layer, sorted(meshes)))
        label = {"pocket": "2D Pocket", "contour": "2D Contour"}[kind]
        paths.append(make_path(kind, label, dict(tools[tool_key]), sel,
                               start, end, position, i))

    p = prj["project"]
    p["lstCoordinate"]["0"]["path"] = paths

    # Show only the geometry this job actually machines. A job file has no
    # business displaying the other face's artwork, and hiding it also means a
    # stray select-all can never pick it up.
    # Leave activeState alone: exactly one layer is meant to be active, and
    # clearing it makes Studio hide every layer on the next save.
    used = {op[0] for op in ops}
    for im in p["lstCoordinate"]["0"]["images"]:
        im["showState"] = str(im["name"].split("--")[-1] in used)
    p["nToolPathesMaxNum"] = len(paths)
    p["strProjectName"] = project_name
    p["SchemeInfo"]["SchemeInfo2DCNC"] = {}

    tmp = out_path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as w:
        for item in z.infolist():
            if item.filename == "makera.prj":
                w.writestr(item, json.dumps(prj, indent=4))
            else:
                w.writestr(item, z.read(item.filename))
    shutil.move(tmp, out_path)

    if verbose:
        print("%s" % os.path.basename(out_path))
        for op, path in zip(ops, paths):
            print("   %-9s %-10s %5.2f -> %5.2f mm  pos=%-4s %3d obj  %s"
                  % (op[0], path["pathName"], path["depth"]["startDepth"],
                     path["depth"]["endDepth"], path.get("contourPosition", "-"),
                     path["nSelectObjCount"], path["tools"][0]["toolName"]))
        print()
    return paths


def harvest_tools(path):
    """tool blocks out of a saved project, keyed by toolName.

    Assign each tool once in the GUI, save, then pull the blocks out with this.
    The SQLite tool library is a DIFFERENT schema — do not try to build a tool
    block from a t_CustomCutterList row.
    """
    z, prj = read_base(path)
    out = {}
    for q in prj["project"]["lstCoordinate"]["0"]["path"]:
        for t in q["tools"]:
            out[t["toolName"]] = t
    return out


# ------------------------------------------------------------------------ CLI
USAGE = """usage:
  mks.py layers BASE.mks                    what layers/objects the base holds
  mks.py tools  PROJECT.mks [-o tools.json] harvest tool blocks from a saved project
  mks.py build  SPEC.json                   author job files from a spec

SPEC.json:
{
  "base":  "03-cam/base.mks",           # paths are relative to the spec file
  "tools": "tools.json",
  "expect": {"QUOTE": 118, "SEIGAIHA": 729},        # optional object-count guard
  "jobs": [
    {"out": "03-cam/back.mks", "name": "back", "ops": [
      ["SEIGAIHA", "contour", 0.0, 0.12, 2, "eng30"]
    ]},
    {"out": "03-cam/front.mks", "name": "front", "ops": [
      ["FACE",  "pocket",  0.0, 3.0,  null, "flat"],
      ["QUOTE", "contour", 3.0, 3.2,  2,    "eng60"]
    ]}
  ]
}

op = [layer, "pocket"|"contour", startDepth, endDepth, contourPosition, toolKey]
Depths are FROM THE ORIGINAL STOCK TOP. contourPosition 0 Outside 1 Inside
2 On Vector, null for a pocket. toolKey indexes the tools file.

Authoring does not generate G-code. Open each job in Studio, Generate Toolpath,
Ctrl+S, then run verify_mks.py on it."""


def _cli(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    cmd, rest = argv[0], argv[1:]

    if cmd == "layers":
        z, prj = read_base(rest[0])
        for k, v in sorted(layer_meshes(prj, z.read("makera.bin")).items()):
            print("  %-12s %5d objects" % (k, len(v)))
        return 0

    if cmd == "tools":
        found = harvest_tools(rest[0])
        blob = json.dumps(found, indent=2)
        if "-o" in rest:
            dest = rest[rest.index("-o") + 1]
            open(dest, "w").write(blob)
            print("%d tool block(s) -> %s" % (len(found), dest))
            print("  keys: %s" % ", ".join(sorted(found)))
        else:
            print(blob)
        return 0

    if cmd == "build":
        spec_path = rest[0]
        spec = json.load(open(spec_path))
        root = os.path.dirname(os.path.abspath(spec_path))
        rel = lambda p: p if os.path.isabs(p) else os.path.join(root, p)

        base = rel(spec["base"])
        tools = json.load(open(rel(spec["tools"])))

        z, prj = read_base(base)
        have = layer_meshes(prj, z.read("makera.bin"))
        print("layers in base:")
        bad = False
        for k in sorted(have):
            want = (spec.get("expect") or {}).get(k)
            note = "" if want in (None, len(have[k])) else \
                   "  <-- expected %d" % want
            bad |= bool(note)
            print("   %-12s %5d objects%s" % (k, len(have[k]), note))
        print()
        if bad:
            raise SystemExit("object counts do not match the vectors; stopping.")

        for job in spec["jobs"]:
            build(base, rel(job["out"]), [tuple(o) for o in job["ops"]],
                  tools, job.get("name") or
                  os.path.splitext(os.path.basename(job["out"]))[0])
        print("Now: open each in Studio -> Generate Toolpath -> Ctrl+S -> "
              "verify_mks.py")
        return 0

    print(USAGE)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv[1:]))
