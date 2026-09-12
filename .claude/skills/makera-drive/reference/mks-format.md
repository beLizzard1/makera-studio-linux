# The .mks project format

A `.mks` is a ZIP holding three members:

| member       | what it is |
|--------------|------------|
| `makera.prj` | the whole project as plain JSON — stock, layers, operations, tools |
| `makera.bin` | binary geometry blob. **Opaque. Cannot be authored.** |
| `prjImg.png` | thumbnail |

Because `makera.bin` can't be written, geometry must come from a Studio DXF
import. That fixes the workflow: build a **base** project in the GUI holding
every vector layer and no operations, then author job files from it.

Rewrite with `zipfile`, copying every member through and replacing only
`makera.prj` (`json.dumps(prj, indent=4)`). Studio reads it back without
complaint.

## Operations

Custom 3-Axis mode keeps them in `project.lstCoordinate["0"]["path"]` — a list,
in run order, `pathOrder` matching the index.

```
type              0 = 2D Pocket, 1 = 2D Contour, 13 = 2D Chamfer
contourPosition   0 = Outside, 1 = Inside, 2 = On Vector   (contours only)
depth.startDepth  mm FROM THE ORIGINAL STOCK TOP
depth.endDepth    likewise
selectedmeshes    [mesh uuid, ...] — the objects this op cuts
nSelectObjCount   must equal len(selectedmeshes)
tools             [tool block] — a full copy, not a reference
safe.safeZ        retract height between contours
pathName          free text; "[T8]2D Contour" is the convention Studio writes
```

Two fields are **written by Studio, never by you**:

```
emPathState        0 authored, 1 = Generate Toolpath has been run
gcodemeshuuidmap   {} until generated; then mesh uuid -> produced G-code meshes
```

They are the whole basis of verification. `gcodemeshuuidmap` totalling fewer
entries than `nSelectObjCount` means Studio silently dropped objects.

## Layers → meshes

The mapping is **not stored explicitly**. Recover it from the order UUIDs appear
in `makera.bin`: a layer's group UUID is followed by that layer's meshes.

- group UUIDs come from `lstCoordinate.0.images[].list_meshes_uuids[0]`,
  with the display name in `.name` (`"quote.dxf--QUOTE"` → layer `QUOTE`)
- the discriminator between a real mesh and a marker is **frequency**: geometry
  meshes are referenced exactly twice in the blob; layer-group ids and leftover
  toolpath-output ids appear once

This is empirical, not documented, but has held across every project tested.
`mks.layer_meshes()` implements it; always sanity-check the object counts it
reports against the number of polylines in the source DXF before building.

## Visibility flags

- `images[].showState` is a **string** `"True"`/`"False"`. Studio rewrites it on
  every save, so it is presentation only — set it to hide the other setup's
  artwork, but never treat it as evidence of anything.
- **Never clear `activeState`.** Exactly one layer is meant to be active;
  clearing it makes Studio hide every layer on the next save.

## Tool blocks

A tool is embedded in the op as a complete ~28-field block (`toolNumber`,
`toolName`, `diameter`, `tipDiameter`, `angle`, `feedrate`, `plungeFeedrate`,
`spindleSpeed`, `stepDown`, `stepOver`, `coolant`, `materialPropertyId`,
`strGroupID`, …).

Get them by assigning each tool **once** in the GUI, saving, then
`mks.py tools saved.mks -o tools.json`. Hand-written blocks and blocks
reconstructed from the SQLite library do not work — **`makera_library.db` is a
different schema** (`t_CustomCutterList` uses `cutterDiameter` for the shank and
`cutterMaxDiameter` for the cutting diameter; the project block uses `diameter`
and `handleDiameter`). Harvest, don't translate.

`stepDown` in the harvested block is the value in force at save time, so check
it: a default of 0.2 mm on a 12 mm flat end is a 32-minute facing pass that 0.35
turns into 18.

## The DXF flavour that imports

Studio's importer is fussy. What works is minimal R12-style:

- `HEADER` with `$INSUNITS` = 4 (millimetres), nothing else
- `ENTITIES` containing **`LWPOLYLINE` only** — group codes 8 (layer), 90
  (vertex count), 70 (closed flag), 10/20 (coordinates)
- one file per layer, and **bake stock coordinates into the geometry** so the
  import lands in position and no Move step is needed

The importer creates **one object per polyline** and does not keep layers as
selectable groups — which is why 850 objects is normal and why selection by
layer name (i.e. authoring the JSON) is the only exact way to pick them.

Import one file at a time, verifying the filename field each time; batching
clicks races against the import of a large file.
