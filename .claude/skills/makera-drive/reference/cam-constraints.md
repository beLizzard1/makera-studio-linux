# What Studio's 2D CAM will and won't cut

Each of these cost real time to find. None produce an error message.

## There is no engrave operation

The complete 2D set is **Pocket, Contour, Drilling, Thread, Chamfer, Laser
Vector, Laser Image**. Nothing follows a path. To make the spindle trace a line
you have exactly one option: hand it a **closed shape** and cut it On Vector.

2D Contour **rejects open geometry outright** — it won't offset a path that
doesn't close.

Consequence: engraved text and line art must be emitted as closed polygons, and
the tool traces every stroke out and back, doubling the cutting time. Budget for
it (a 3 m single-stroke pattern at 250 mm/min is ~12 min one way, ~25 min real).

## Zero-area shapes are dropped silently

A stroke emitted as path-out-then-path-back is geometrically closed but has zero
area; a two-point stroke is a degenerate triangle. Studio's contour engine
**discards these with a green tick, no error, and no G-code** — and one bad
object takes the whole operation with it.

Fix: offset the return leg to make a real sliver polygon with an interior.
**0.02 mm** works and is ~⅛ the width of the groove a 0.1 mm engraver actually
cuts, so nothing moves that you could measure.

This is the single highest-value check in the whole workflow. Always run
`verify_mks.py` after generating — a green tick means the operation ran, not
that it produced anything.

## Depths are measured from the original stock top

Not from the current surface. After a facing pocket takes 3 mm off, every
subsequent operation starts at **3.00**, not 0.

Setting them from the faced surface is what your eyes tell you to do, and every
engraving pass then cuts 3 mm of air.

## safeZ dominates multi-contour runtime

The tool retracts to `safeZ` between every contour. At the default 15 mm, a
700-contour pattern spends tens of metres of Z rapid going up and down for
nothing. Drop it to 3 mm when the surface is known flat and nothing stands
proud — 15 mm stays correct for profile and facing work.

## The time estimate lies for multi-object operations

It reports **0.1 min** for a 729-contour pattern. For single-object operations
it is excellent: it put a facing pocket at 32.2 min against hand arithmetic of
32.4. Trust it for one object, ignore it for many, and compute path length ÷
feedrate yourself.

## Chamfers: use a Contour, not the Chamfer op

2D Chamfer offsets the tool outward from the contour, which assumes the edge
already exists. Run it before the profile cut and it grooves material that's
about to be thrown away; run it after and the part is hanging on an onion skin.

Instead, cut a **2D Contour On Vector on the profile line with a 90° V-bit**. A
90° cone at depth *d* opens to radius *d* at the surface, so a V-groove centred
on the line becomes exactly a 45° chamfer of leg *d* once the profile removes
the outer half. The part stays rigid throughout.

**Chamfers therefore run before the profile, not after.**

## Selection

Rubber-band does register in the CAM viewport, and it uses **strict containment,
not intersection** — so nested geometry can in principle be banded layer by
layer, innermost outward. But the selection silently empties on the next depth
edit or tool-library open. Do not build a workflow on it; author the JSON
instead (see `mks-format.md`).

For Move/transform of a whole layer, the reliable route is
**Object → Layers → right-click the row → Select**.

## Machine setup

- **Origin with Auto Z Probe enabled** — not Set Origin from the jogged
  position. Without it the work Z is out by exactly one tool length offset
  (measured 0.757 mm against a TLO of 0.759) and the job cuts air while looking
  entirely correct.
- **Auto Leveling 3×3, probe height 2 mm** before shallow engraving. At 0.12 mm
  deep, 0.05 mm of flatness error across 90 mm is 40 % of the depth.
- Facing passes deliberately run off both ends of the stock so no sliver wall is
  left where the cutter turns around. **Check which axis the vise jaws are on**
  before laying the part out — rotating the design 90° is ten lines of
  coordinate transform; discovering it at the spindle is not.
