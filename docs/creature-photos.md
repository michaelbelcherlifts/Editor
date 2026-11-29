# Creatures behind him in photos: where they go and how they stand

Michael's notes (28 Nov 2026) on the first round of `summon`: "Some of these overlap with me and cut through
my body", and "repose some of the [creatures] or move them around so it makes sense with the location".
These are the staging rules `summon` now follows, from how compositors place a CG character next to a real
person, checked on 11 of his own posing photos from his Instagram carousels.

## Rules

1. **Real size.** Each creature is scaled from its real height (the open data's height) against his
   (`--my-height`, 1.8 m by default). Small ones sit on his shoulder (up to 0.55 m) or stand at his feet (up
   to 1 m); his size stands beside him (up to 1.5 m); bigger ones tower behind him; big fliers go in the sky.
   A real-size creature that would be tiny in the frame is grown to a minimum share of his height.
2. **Never through him.** It may not show on both sides of his body (left of his left edge and right of his
   right edge): that reads as a spear through his torso. Its head is never hidden behind him.
3. **Depth.** Behind him means a little of it is hidden by him (about an eighth) and its feet stand higher
   in the frame than his (further back). Beside him means the same ground line and no overlap.
4. **Head in the picture.** The frame may cut its feet (close shots) and the side away from its face,
   never its head.
5. **Close shots.** When the frame cuts him at the thighs, his feet and so its feet are out of the picture:
   it stands cut by the frame bottom with its head level with his shoulders or above, or further back on the
   floor behind him.
6. **Facing.** It leans toward him, or faces the camera. Mirroring is tried both ways.
7. **Poses.** Each creature has several official poses (artwork, 3D render, the game sprites of each era,
   and the sprite seen from behind). `summon` tries the artwork and the render and keeps the one that fits the
   space; `--pose back` puts it beside him looking the same way when he is shown from behind.
8. **One pixel grid.** Every creature is pixelated to the same pixel size on screen (photo width / 120),
   whatever its size, so a carousel reads as one set.
9. **Light to scale.** A small creature lights less of the room and less of his edge than a big one.

## How to use it

- `--options 3` writes three different takes (pose, side, mirror) to pick from.
- `--place behind|beside|sky|shoulder|ground`, `--side`, `--pose`, `--height` pin any choice.
- Full-body photos with open space on one side work best. A pose that fills the frame (arms out wide) leaves
  no room: the creature then goes small and further back, or say which side with `--side`.
