# Colour grades, node by node

Michael, 7 Dec 2026: "color grades, with all the steps for all the color grades". Every grade in
`src/stylebrain/data/grades.json` is a list of nodes in the order a colourist builds them, each with its
numbers and why it is there. His default look stays `neon` (`docs/signature-look.md`); these are options a
video can pick. No node raises saturation (saturation nodes stop at 1.0; density darkens strong colours).

## Commands

- `stylebrain grade-list`: every grade and how many nodes it has. `arsenal --kind look` shows them with the rest.
- `stylebrain grade-preview PHOTO --out sheet.png [--names a,b,c]`: one still through the grades, to pick from.
- `stylebrain grade-steps NAME`: the node table for building it by hand in Resolve.
- `stylebrain grade-export NAME|all`: `library/looks/NAME.cube` (for `look-use NAME`, baked on build and
  export), plus `library/grades/NAME/` with the whole LUT, one LUT per node and the step sheet.
- `stylebrain grade-clip CLIP NAME --out OUT`: a copy of a clip with the grade baked in.
- `stylebrain grade-apply NAME`: in the running Resolve, on the open timeline's V1 clips. A CDL node
  (cdl, saturation) is set with `SetCDL`; every other node gets its own LUT with `SetLUT`.

## Getting every step as its own node in Resolve

Resolve's scripting can set a LUT or a CDL on a node but cannot add nodes. So `grade-apply` needs the clips
to have the nodes already. Make an empty template once:

1. On any clip in the Color page, add serial nodes (Alt+S) until there are 8, and label them 1 to 8.
2. Right-click the viewer, Grab Still. In the Gallery, right-click the still, Export, and save it as
   `library/looks/nodes8.drx` (keep it; it is the template).
3. Before `grade-apply`, select the clips, right-click the still and Apply Grade (or let the script do it
   with `ApplyGradeFromDRX` once the template exists).

A clip with fewer nodes than the grade gets the whole grade as one LUT on node 1, and the report says so.
Untested on a real Resolve from the cloud: the calls are Resolve's documented `SetLUT`, `SetCDL` and
`GetNumNodes`, and the tests run them against `tests/fake_resolve.py`.

## Ops

exposure (stops, linear), balance (temp, tint as linear gains, luminance kept), cdl (slope, offset, power per
channel), contrast (luminance only, pivot), scurve (toe and shoulder), saturation (up to 1.0), density
(print-film darkening of strong colours), split (shadow and highlight tints, greys protected), hue (hue vs hue
and vs sat in a band), rolloff (colour fades towards white and black), fade (matte blacks), bleach (bleach
bypass overlay), mono (black and white, optional tint), night (day for night).
