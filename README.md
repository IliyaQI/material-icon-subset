# icon-subset

Build a tiny `.woff2` file containing **only the Material Symbols icons your project actually uses**.

The full Material Symbols Outlined variable font is about 10 MB. `icon-subset` scans your
source code for icon names, keeps just those glyphs, and writes a web-ready `woff2` - the same
idea as Tailwind's "scan the code, keep only what is used".

- **Scans your code** with configurable globs and regexes, plus an explicit `safelist`.
- **Keeps the variable axes** (`FILL`, `GRAD`, `opsz`, `wght`) of the font.
- **Fixes ligature ordering** after subsetting and (optionally) **verifies every icon with
  HarfBuzz**, so a broken icon shows up in your terminal and not on your live page.
- **Works out of the box** - the Material Symbols font and codepoints files are bundled in
  [`extra/`](extra/) and found automatically; no absolute paths needed.
- **Reports changes** between runs (`+ New icons` / `- Removed icons`).
- One small Python file, configured by a Tailwind-style JSON file (comments allowed).

> Status: **v0.1.0** - first public release.

## Requirements

- Python 3.8 or newer
- `fonttools`, `brotli` (for woff2) and, optionally, `uharfbuzz` (icon verification)

```bash
pip install -r requirements.txt
```

## Quick start

1. **Put the tool in your project**, e.g. `your-project/tools/icons/` (`icon_subset.py`, the
   `extra/` folder and your config). The font files it needs are already in `extra/`.

2. **Create a config** by copying the example and editing it:

   ```bash
   cp icon-subset.config.example.json icon-subset.config.json
   ```

   ```jsonc
   {
     "root": "../..",              // your project folder, relative to this file
     "content": ["app/**/*.php"],  // where to look for icon names
     "safelist": ["settings"],     // icons to always include
     "output": "public/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2"
   }
   ```

3. **Run it:**

   ```bash
   python icon_subset.py
   ```

   ```
   Using config: .../tools/icons/icon-subset.config.json
   Project root: .../your-project
   Font:         .../tools/icons/extra/MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].ttf
   Codepoints:   .../tools/icons/extra/MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].codepoints
   Scanned 42 file(s).
   + New icons: home, search, settings

   [OK] 3 icons subsetted -> .../public/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2
   [OK] All icons were tested with HarfBuzz and substitute correctly.
   ```

   Run it again whenever you start (or stop) using an icon.

The output above is illustrative; the numbers, paths and icon names will be your own.

## Using the generated font

```css
@font-face {
  font-family: 'Material Symbols Outlined';
  font-style: normal;
  font-weight: 100 700;
  src: url('/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2') format('woff2');
}

.material-symbols-outlined {
  font-family: 'Material Symbols Outlined';
  font-weight: normal;
  font-style: normal;
  font-size: 24px;
  line-height: 1;
  letter-spacing: normal;
  text-transform: none;
  display: inline-block;
  white-space: nowrap;
  word-wrap: normal;
  direction: ltr;
  -webkit-font-feature-settings: 'liga';
  -webkit-font-smoothing: antialiased;
  font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
}
```

```html
<span class="material-symbols-outlined">settings</span>
```

## How icon names are found

By default three patterns are used:

| Matches | Example |
|---|---|
| an element with the `material-symbols-outlined` class | `<span class="material-symbols-outlined">settings</span>` |
| a PHP array entry `'icon' => '...'` | `['icon' => 'settings']` |
| a PHP variable containing `icon` | `$statusIcon = 'check_circle';` |

Anything else - a JavaScript file, another template language, icons built dynamically - is
handled by adding your own `patterns` and/or the `safelist`. See the
[configuration reference](docs/parameters.md).

## Command line

```
python icon_subset.py [--config PATH] [--root PATH] [--version]
```

| Option | Description |
|---|---|
| `--config PATH` | Use this config file instead of searching for one |
| `--root PATH` | Project folder to scan and write into (overrides `root`) |
| `--version` | Print the version |

## Documentation

- [Configuration reference](docs/parameters.md) (English)
- [راهنمای پارامترها](docs/parameters.fa.md) (فارسی)

## Repository layout

```
icon-subset/
├── icon_subset.py                      # the tool
├── icon-subset.config.example.json     # config template
├── requirements.txt
├── docs/
│   ├── parameters.md                   # configuration reference (English)
│   └── parameters.fa.md                # configuration reference (Persian)
├── extra/                              # bundled source font (Apache-2.0, by Google)
│   ├── MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].ttf
│   ├── MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].codepoints
│   ├── LICENSE-Apache-2.0.txt
│   └── README.md
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## Known limitation

Subsetting a ligature font can, for some icons, lose the rule that turns the icon *name* into
its glyph (a known fonttools / Material Symbols issue, also reported against Google's own
subsetting service). `icon-subset` merges the ligature subtables to make the result
deterministic and, when `uharfbuzz` is installed, tests every icon after each build. For any
icon that is still reported, use its code point in your markup instead of the name
(`&#xE8B8;`); the tool prints the exact value.

## License and credits

The code and documentation in this repository are released under the [MIT License](LICENSE).

The files in [`extra/`](extra/) (the Material Symbols font and its codepoints file) are created
by Google, are included unmodified, and remain under the
[Apache License 2.0](extra/LICENSE-Apache-2.0.txt). The generated subset is derived from them.
To use a newer version, replace the two files (see [`extra/README.md`](extra/README.md)).
