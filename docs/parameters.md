# Configuration reference

[English](parameters.md) | [فارسی](parameters.fa.md)

`icon_subset.py` is configured through a small JSON file, much like
`tailwind.config.js`. Every field is optional - if a field is missing, the
default below is used, and if there is no config file at all the built-in
defaults apply.

## Config file

**Where it is looked for.** Next to `icon_subset.py`, then one folder up, then
two folders up, using one of these names (first match wins):

1. `icon-subset.config.json`
2. `subsetter.config.json`

Or pass a file explicitly with `--config path/to/file.json`. A ready-to-edit
template is shipped as [`icon-subset.config.example.json`](../icon-subset.config.example.json).

**Format.** JSON with two conveniences: `//` and `/* */` comments, and trailing
commas, are allowed. Unknown fields are ignored with a warning (handy for
catching typos).

```jsonc
{
  "root": "../..",
  "content": ["app/**/*.php"],
  "safelist": ["settings"],
  "output": "public/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2",
}
```

## How paths are resolved

Everything is **relative** - you never need an absolute path.

| Field | Resolved relative to |
|---|---|
| `root` | the config file's folder (or the current directory, when given as `--root`) |
| `content` | `root` |
| `output` | `root` |
| `cache` | the config file's folder |
| `font`, `codepoints` | the config file's folder, then `root`, then the script's folder (see [Source file detection](#source-file-detection)) |

Rules that apply to all path fields:

- A leading `/` or `\` means "from the base folder", not "from the disk root":
  `"/src/Font.ttf"` is the same as `"src/Font.ttf"`.
- A path that really is absolute is used as-is: `C:/fonts/x.ttf` always works;
  on Linux/macOS an absolute path such as `/home/me/x.ttf` works when it
  exists (for `output`: when its parent folder exists).
- Use forward slashes (`/`) even on Windows. If you do use backslashes in
  JSON, double them (`"src\\fonts"`).

## Fields

### `root`

|  |  |
|---|---|
| Type | string (folder) |
| Default | `"."` (the config file's folder) |

The project folder that is scanned and that receives the output. If you keep
the tool inside your project at `tools/icons/`, set `"root": "../.."`. The
`--root` command-line option overrides this field.

### `content`

|  |  |
|---|---|
| Type | array of glob patterns (a single string is also accepted) |
| Default | `["app/**/*.php"]` |

Where to look for icon names, relative to `root`. `**` matches any number of
folders. Add as many patterns as you like:

```json
"content": [
  "app/**/*.php",
  "public/assets/js/**/*.js"
]
```

### `safelist`

|  |  |
|---|---|
| Type | array of icon names |
| Default | `[]` |

Icons that are **always** included, whether or not they are found in your code.
Use it for names that no regex can see - e.g. an icon chosen by a ternary or
built from a variable:

```json
"safelist": ["check_circle", "error"]
```

Names that are not real Material Symbols icons are reported and ignored.

### `patterns`

|  |  |
|---|---|
| Type | array of regular expressions |
| Default | the three patterns below |

Regexes used to pull icon names out of your files. **Each regex must have
exactly one capture group**, and that group is the icon name.

If you set `patterns`, the list **replaces** the defaults - it does not add to
them. Defaults (shown as they would be written in JSON):

```json
"patterns": [
  "material-symbols-outlined[^>]*>\\s*([a-z][a-z0-9_]*)\\s*<",
  "['\"]icon['\"]\\s*=>\\s*['\"]([a-z][a-z0-9_]*)['\"]",
  "\\$\\w*[Ii]con\\w*\\s*=\\s*['\"]([a-z][a-z0-9_]*)['\"]"
]
```

| # | Matches | Example |
|---|---|---|
| 1 | an element with the `material-symbols-outlined` class whose text is the icon name | `<span class="material-symbols-outlined">settings</span>` |
| 2 | a PHP array entry `'icon' => '...'` | `['icon' => 'settings']` |
| 3 | a PHP variable whose name contains `icon`/`Icon` | `$statusIcon = 'check_circle';` |

To **add** a pattern, copy all three defaults and append yours (remember that
backslashes must be doubled in JSON):

```json
"patterns": [
  "material-symbols-outlined[^>]*>\\s*([a-z][a-z0-9_]*)\\s*<",
  "['\"]icon['\"]\\s*=>\\s*['\"]([a-z][a-z0-9_]*)['\"]",
  "\\$\\w*[Ii]con\\w*\\s*=\\s*['\"]([a-z][a-z0-9_]*)['\"]",
  "icon\\s*:\\s*['\"]([a-z][a-z0-9_]*)['\"]"
]
```

The last line would also catch JavaScript such as `{ icon: 'settings' }`.

### `font`

|  |  |
|---|---|
| Type | string (file path) |
| Default | not set - the font is auto-detected |

The source `.ttf` font, e.g. `extra/MaterialSymbolsOutlined[FILL,GRAD,opsz,wght].ttf`.
Usually you can leave it out. If the path is set but the file does not exist,
a warning is printed and auto-detection takes over.

### `codepoints`

|  |  |
|---|---|
| Type | string (file path) |
| Default | not set - the `.codepoints` file next to the font is used |

The `.codepoints` file that maps icon names to Unicode code points. When it is
not set, the file with the same name as the font (but the `.codepoints`
extension) is used, or any `.codepoints` file found by auto-detection.

### `output`

|  |  |
|---|---|
| Type | string (file path) |
| Default | `"public/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2"` |

The `.woff2` file to generate, relative to `root`. Missing folders are created.

### `cache`

|  |  |
|---|---|
| Type | string (file path) |
| Default | `".used-icons-cache.json"` (in the config file's folder) |

Remembers the icons of the previous run. It is used only to print the
`+ New icons` / `- Removed icons` report; it never affects the output and you
never need to edit it.

## Source file detection

The two source files (`.ttf` and `.codepoints`) are searched in these folders,
in this order: the config file's folder, `root`, the script's folder. In each
of them the folder itself and its `extra/`, `src/`, `font/`, `fonts/` and `source/`
subfolders are checked.

1. If `font` is set and the file exists, it is used.
2. Otherwise the `.ttf` files found are collected. Files whose name starts with
   `MaterialSymbols` are preferred, then files that have a matching
   `.codepoints` file. If exactly one is left, it is used; if several are left
   the script stops and lists them - set `font` to pick one.
3. The codepoints file is, in order: the `codepoints` field, the file next to
   the font with the same name, or the only `.codepoints` file that can be
   found.

The paths that were chosen are printed at the start of every run (`Font:` and
`Codepoints:`).

## Command-line options

| Option | Description |
|---|---|
| `--config PATH` | Use this config file instead of searching for one. |
| `--root PATH` | Project folder to scan and write into. Overrides the `root` field. Relative paths are taken from the current directory. |
| `--version` | Print the version and exit. |

```bash
python icon_subset.py
python icon_subset.py --config other.config.json
python icon_subset.py --root ../my-project
```

## Recipes

**The tool lives inside the project (`<project>/tools/icons/`)**

```json
{ "root": "../..", "content": ["app/**/*.php"] }
```

**The tool lives in the project's top-level folder**

```json
{ "root": ".", "content": ["src/**/*.html", "src/**/*.js"] }
```

**Use another style (Rounded/Sharp) next to Outlined** - put both fonts in
`extra/` and choose one explicitly, otherwise auto-detection reports that it is
ambiguous:

```json
{
  "font": "extra/MaterialSymbolsRounded[FILL,GRAD,opsz,wght].ttf",
  "codepoints": "extra/MaterialSymbolsRounded[FILL,GRAD,opsz,wght].codepoints",
  "output": "public/fonts/MaterialSymbolsRounded.woff2"
}
```

Note that the default `patterns` look for the `material-symbols-outlined` class
name; for another style, set `patterns` accordingly.

## Troubleshooting

| Message | What to do |
|---|---|
| `no files matched the 'content' globs` | The globs are resolved from `root`. Check `content`, and set `root` (or pass `--root`) to your project folder. |
| `Source file(s) not found` | The bundled `.ttf` and `.codepoints` files in `extra/` are missing - restore them (see `extra/README.md`), or set `font` / `codepoints`. |
| `Found more than one font (.ttf) file` | Several candidate fonts exist - set `font` (and `codepoints`) explicitly. |
| `Writing .woff2 needs the 'brotli' package` | Run `pip install -r requirements.txt`. |
| `these names were not recognized as Material Symbols icons` | A typo, or a regex/safelist false positive. These names are skipped. |
| `uharfbuzz is not installed` | Not an error: only the automatic ligature check is skipped. Install `uharfbuzz` to enable it. |
| `ligatures did not substitute correctly` | A known fonttools / Material Symbols limitation. For the listed icons, write the code point in your HTML (`&#xE8B8;`) instead of the name. |
