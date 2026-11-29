# Saved looks

One `.cube` LUT per look, made with `uv run stylebrain look-make NAME --reference REF --footage MINE`.

Or from a measured style, without a reference video: `uv run stylebrain look-from-style NAME --style STYLE`
(a saved style name or a profile `.json`). Add `--footage MINE` to measure his clip first, which is more accurate.

The `creator-*` looks were made this way from the creator study (browser samples, approximate),
assuming a typical phone clip, at strength 0.8. They match overall tone, brightness, saturation
and balance only. Check each on his own footage with `look-preview` before using it.

The `house-pixel-*` looks are an alternative pixel-palette grade, not the default (his colour look is the signature look, `docs/signature-look.md`) (`uv run stylebrain look-pixel NAME --palette fire|leaf|sea|...`): richer colour,
soft tone steps and a light pull toward the pixel palette, strength 0.6. Made on test pictures; check skin on his footage first.
