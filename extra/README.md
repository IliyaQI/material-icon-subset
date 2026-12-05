# Bundled source font files

This folder holds the two source files `icon_subset.py` reads. They are found
automatically - no configuration is needed.

| File | Purpose |
|---|---|
| `MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].ttf` | the full Material Symbols Outlined variable font |
| `MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].codepoints` | maps icon names to Unicode code points |

## Origin and license

Both files are part of **Material Symbols**, created by Google, and are
included here unmodified. They are licensed under the **Apache License 2.0**
(full text: [`LICENSE-Apache-2.0.txt`](LICENSE-Apache-2.0.txt)). Upstream:
<https://github.com/google/material-design-icons> (folder `variablefont`).

The MIT license of this repository covers the code and documentation only; it
does not apply to the files in this folder.

## Updating

To use a newer version, download the two files from the upstream folder above
and replace these ones (keep the same file names, or set `font` and
`codepoints` in your config). If you keep another font in a different folder as
well, set `font` explicitly so the choice is not ambiguous.
