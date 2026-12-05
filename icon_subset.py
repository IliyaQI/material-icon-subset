#!/usr/bin/env python3
"""
icon_subset.py
--------------
Build a tiny woff2 subset of the Material Symbols Outlined font that contains
only the icons your project actually uses - the same idea as Tailwind's
"scan the source, keep only what is used".

How it works
    1. Scans your source files (the `content` globs) for icon names, using a
       list of regular expressions (`patterns`) plus an explicit `safelist`.
    2. Subsets the source .ttf down to those icons (fontTools / pyftsubset).
    3. Repairs ligature ordering, writes a .woff2 and verifies every icon with
       HarfBuzz (if uharfbuzz is installed).

Nothing is hard-coded: all settings live in a config file, very much like
`tailwind.config.js`. The script looks for one of these names next to itself,
or one or two folders above it:

    icon-subset.config.json
    subsetter.config.json

or you can point to a config explicitly:

    python icon_subset.py --config path/to/my.config.json

If no config file exists, built-in defaults are used (see DEFAULTS below).

Path resolution (everything is relative - no absolute paths needed)
    root        relative to the config file; default "." (the config's folder)
    content     globs, relative to `root`
    output      relative to `root`
    cache       relative to the config file
    font        searched relative to the config file, then `root`, then the
    codepoints  script folder. If a file is not found there - or is not
                configured at all - the font and codepoints files are
                auto-detected in those folders and in their `extra/`, `src/`,
                `font/`, `fonts/` and `source/` subfolders.

    A leading "/" or "\\" is treated as "from the base folder", so
    "/src/Font.ttf" means "<base>/src/Font.ttf".

The config format is "JSON-lite": `//` and `/* */` comments and trailing
commas are allowed. See docs/parameters.md for every field.

One-time install:
    pip install -r requirements.txt

Source fonts:
    The Material Symbols font and codepoints files (Apache License 2.0, by
    Google) are bundled in ./extra/. To use a newer version, replace them with
    the files from
    https://github.com/google/material-design-icons/tree/master/variablefont
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.otTables import LigatureSubst, ExtensionSubst

try:
    import uharfbuzz as hb
    HB_AVAILABLE = True
except ImportError:
    HB_AVAILABLE = False


__version__ = "0.1.0"

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_CANDIDATES = ["icon-subset.config.json", "subsetter.config.json"]

# Sub-folders (relative to each lookup base) searched when auto-detecting the
# source font and codepoints files. "" means the base folder itself.
SOURCE_SUBDIRS = ["", "extra", "src", "font", "fonts", "source"]

# Used for every field the config file does not set.
DEFAULTS = {
    "root": ".",
    "content": ["app/**/*.php"],
    "safelist": [],
    "patterns": [
        r"material-symbols-outlined[^>]*>\s*([a-z][a-z0-9_]*)\s*<",
        r"""['"]icon['"]\s*=>\s*['"]([a-z][a-z0-9_]*)['"]""",
        r"""\$\w*[Ii]con\w*\s*=\s*['"]([a-z][a-z0-9_]*)['"]""",
    ],
    "font": None,        # None -> auto-detect
    "codepoints": None,  # None -> next to the font, else auto-detect
    "output": "public/assets/fonts/material-symbols/MaterialSymbolsOutlined.woff2",
    "cache": ".used-icons-cache.json",
}

LIST_FIELDS = ("content", "safelist", "patterns")


# --------------------------------------------------------------------------
# Config loading
# --------------------------------------------------------------------------

def strip_jsonc(text: str) -> str:
    """
    Remove // and /* */ comments and trailing commas before json.loads, which
    is why the config may contain comments even though it is a .json file.

    Walks the text character by character and ignores anything inside quoted
    strings. A naive regex would corrupt glob patterns: "app/**/*.php"
    contains "/**/", which looks like an (empty) block comment.
    """
    result = []
    in_string = False
    escape = False
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if in_string:
            result.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            result.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        result.append(ch)
        i += 1

    stripped = "".join(result)
    stripped = re.sub(r",(\s*[}\]])", r"\1", stripped)
    return stripped


def find_config(explicit_path):
    if explicit_path:
        path = Path(explicit_path).expanduser().resolve()
        if not path.exists():
            sys.exit(f"Config file not found: {path}")
        return path
    for base in (SCRIPT_DIR, SCRIPT_DIR.parent, SCRIPT_DIR.parent.parent):
        for name in CONFIG_CANDIDATES:
            candidate = base / name
            if candidate.exists():
                return candidate
    return None


def load_config(explicit_path, root_override):
    """
    Returns (config, config_dir, root, config_path).

    config_dir  folder of the config file (or of this script if there is none)
    root        folder the `content` globs and `output` are resolved from:
                --root > config "root" (relative to config_dir) > config_dir
    """
    config_path = find_config(explicit_path)
    config_dir = config_path.parent if config_path else SCRIPT_DIR

    config = dict(DEFAULTS)
    if config_path:
        raw = strip_jsonc(config_path.read_text(encoding="utf-8"))
        try:
            user_config = json.loads(raw)
        except json.JSONDecodeError as e:
            sys.exit(f"Config file is not valid JSON ({config_path}): {e}")
        if not isinstance(user_config, dict):
            sys.exit(f"Config file must contain a JSON object: {config_path}")

        unknown = sorted(set(user_config) - set(DEFAULTS))
        if unknown:
            print("Warning: unknown config field(s) ignored: "
                  + ", ".join(unknown)
                  + f"  (valid: {', '.join(DEFAULTS)})")
        config.update({k: v for k, v in user_config.items() if k in DEFAULTS})

    # Allow a single string wherever a list is expected.
    for field in LIST_FIELDS:
        if isinstance(config[field], str):
            config[field] = [config[field]]

    if root_override:
        root = Path(root_override).expanduser().resolve()
    else:
        root = (config_dir / config["root"]).expanduser().resolve()

    return config, config_dir, root, config_path


# --------------------------------------------------------------------------
# Relative path resolution and source-file discovery
# --------------------------------------------------------------------------

def _unique_dirs(dirs):
    seen, out = set(), []
    for d in dirs:
        d = Path(d).resolve()
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def _real_absolute(value, for_output=False):
    """
    Return `value` as a Path if it is a genuine absolute path, else None.

    A path with a drive letter / UNC prefix is always absolute. A POSIX-style
    leading "/" is ambiguous ("/src/font.ttf" usually means "from the project"),
    so it only counts as absolute when it already exists - or, for outputs,
    when its parent folder exists and is not the filesystem root itself.
    """
    p = Path(value).expanduser()
    if p.drive:
        return p
    if not p.is_absolute():
        return None
    if for_output:
        if p.parent != Path(p.anchor) and p.parent.exists():
            return p
        return None
    return p if p.exists() else None


def _relative_part(value) -> Path:
    """'/src/a.ttf' or '\\src\\a.ttf' -> Path('src/a.ttf')"""
    return Path(str(value).lstrip("/\\"))


def resolve_existing(value, bases):
    """Find an existing file for `value`, trying each base folder in order."""
    absolute = _real_absolute(value)
    if absolute is not None:
        return absolute.resolve()
    relative = _relative_part(value)
    for base in bases:
        candidate = base / relative
        if candidate.exists():
            return candidate.resolve()
    return None


def resolve_target(value, base) -> Path:
    """Resolve an output/cache path (the file need not exist yet)."""
    absolute = _real_absolute(value, for_output=True)
    if absolute is not None:
        return absolute.resolve()
    return (base / _relative_part(value)).resolve()


def list_files(bases, suffix):
    """
    List files with the given suffix in each base folder and its SOURCE_SUBDIRS.
    (Deliberately not glob(): the font file name contains [ ] characters,
    which are glob wildcards.)
    """
    found, seen = [], set()
    for base in bases:
        for sub in SOURCE_SUBDIRS:
            folder = base / sub if sub else base
            if not folder.is_dir():
                continue
            for item in sorted(folder.iterdir()):
                if (item.is_file() and item.suffix.lower() == suffix
                        and item.resolve() not in seen):
                    seen.add(item.resolve())
                    found.append(item.resolve())
    return found


def _describe_search(bases) -> str:
    lines = []
    for base in bases:
        subs = ", ".join(s if s else "." for s in SOURCE_SUBDIRS)
        lines.append(f"  - {base}  (looked in: {subs})")
    return "\n".join(lines)


def _ambiguous(kind, candidates, hint):
    listing = "\n".join(f"  - {c}" for c in candidates)
    sys.exit(f"Found more than one {kind} file:\n{listing}\n"
             f"Please choose one by setting {hint} in your config.")


def discover_font(bases):
    candidates = list_files(bases, ".ttf")
    # Prefer Material Symbols files if the folder holds other fonts too.
    material = [c for c in candidates if c.name.lower().startswith("materialsymbols")]
    if material:
        candidates = material
    # If several remain, prefer the ones that have a matching .codepoints file.
    if len(candidates) > 1:
        paired = [c for c in candidates if c.with_suffix(".codepoints").exists()]
        if paired:
            candidates = paired
    if len(candidates) > 1:
        _ambiguous("font (.ttf)", candidates, '"font"')
    return candidates[0] if candidates else None


def discover_codepoints(bases, font_path):
    # 1) the file sitting next to the font with the same name
    if font_path is not None:
        sibling = font_path.with_suffix(".codepoints")
        if sibling.exists():
            return sibling.resolve()
    # 2) any .codepoints file in the usual places
    candidates = list_files(bases, ".codepoints")
    material = [c for c in candidates if c.name.lower().startswith("materialsymbols")]
    if material:
        candidates = material
    if len(candidates) > 1:
        _ambiguous("codepoints (.codepoints)", candidates, '"codepoints"')
    return candidates[0] if candidates else None


def resolve_source_files(config, bases):
    """Return (font_path, codepoints_path); exits with a helpful message if missing."""
    font = None
    if config.get("font"):
        font = resolve_existing(config["font"], bases)
        if font is None:
            print(f"Warning: configured font not found: {config['font']} "
                  "- searching nearby instead.")
    if font is None:
        font = discover_font(bases)

    codepoints = None
    if config.get("codepoints"):
        codepoints = resolve_existing(config["codepoints"], bases)
        if codepoints is None:
            print(f"Warning: configured codepoints file not found: "
                  f"{config['codepoints']} - searching nearby instead.")
    if codepoints is None:
        codepoints = discover_codepoints(bases, font)

    if font is None or codepoints is None:
        missing = []
        if font is None:
            missing.append("font (.ttf)")
        if codepoints is None:
            missing.append("codepoints (.codepoints)")
        sys.exit(
            "Source file(s) not found: " + ", ".join(missing) + ".\n"
            "The bundled copies live in the 'extra' folder of this tool; if you\n"
            "removed them, download the .ttf and .codepoints files from\n"
            "  https://github.com/google/material-design-icons/tree/master/variablefont\n"
            "and put them in an 'extra' folder next to the config file (or set the\n"
            "'font' / 'codepoints' fields). Searched in:\n"
            + _describe_search(bases)
        )
    return font, codepoints


# --------------------------------------------------------------------------
# Scanning and font work
# --------------------------------------------------------------------------

def find_used_icons(content_patterns, patterns, root: Path):
    """Returns (set of icon names, number of files scanned)."""
    icons = set()
    seen_files = set()
    for glob_pattern in content_patterns:
        # Be forgiving: "\" separators and a leading "/" both mean "from root".
        normalized = str(glob_pattern).replace("\\", "/").lstrip("/")
        try:
            matches = list(root.glob(normalized))
        except (NotImplementedError, ValueError) as e:
            sys.exit(f"Invalid content pattern {glob_pattern!r}: {e}")
        for path in matches:
            if not path.is_file() or path in seen_files:
                continue
            seen_files.add(path)
            text = path.read_text(encoding="utf-8", errors="ignore")
            for regex in patterns:
                icons.update(regex.findall(text))
    return icons, len(seen_files)


def load_codepoints(codepoints_path: Path) -> dict:
    mapping = {}
    for line in codepoints_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        name, code = line.split()
        mapping[name] = code
    return mapping


def merge_ligature_subtables(font: TTFont) -> None:
    """
    When it rebuilds the GSUB table, pyftsubset may spread the ligatures that
    start with the same letter (e.g. 'r') across several subtables. Shaping
    engines (browsers) check subtables in order, so when two icon names
    overlap (e.g. remove / remove_circle) and land in different subtables,
    which one matches first depends on how the subtables happened to be
    rebuilt - not on the real sequence length. This is a known limitation of
    fonttools / Material Symbols (even Google's own subsetting service hits it:
    issue #1839 in google/material-design-icons, closed as "not planned").

    When fontTools compiles a single Ligature subtable it guarantees that the
    longest sequence always comes first (_getLigatureSortKey). So merging all
    subtables of a lookup into one makes that guarantee hold deterministically
    across the whole icon set.
    """
    if "GSUB" not in font:
        return
    gsub = font["GSUB"].table
    if gsub.LookupList is None:
        return

    for lookup in gsub.LookupList.Lookup:
        if lookup.LookupType == 7:  # Extension Substitution
            real_subtables = [st.ExtSubTable for st in lookup.SubTable]
            is_extension = True
        else:
            real_subtables = list(lookup.SubTable)
            is_extension = False

        if not real_subtables or not isinstance(real_subtables[0], LigatureSubst):
            continue  # only Ligature lookups (not Single Substitution etc.)

        merged = {}
        for st in real_subtables:
            for first, entries in st.ligatures.items():
                merged.setdefault(first, []).extend(entries)

        new_lig = LigatureSubst()
        new_lig.ligatures = merged

        if is_extension:
            ext = ExtensionSubst()
            ext.Format = 1
            ext.ExtensionLookupType = 4
            ext.ExtSubTable = new_lig
            lookup.SubTable = [ext]
        else:
            lookup.SubTable = [new_lig]
        lookup.SubTableCount = 1


def verify_ligatures(woff2_path: Path, icon_names: set) -> list:
    """
    Subsetting by ligature is known to lose the substitution rule for some
    icons in unpredictable ways (the glyph exists, but its name text no longer
    turns into it) - see merge_ligature_subtables(). So after every build each
    icon is actually shaped with HarfBuzz (the engine behind Chrome/Firefox),
    and any that fail are reported here instead of on the deployed page.

    HarfBuzz does not always decode raw woff2 correctly on every system, so a
    temporary uncompressed sfnt copy is made for the test.
    """
    if not HB_AVAILABLE:
        print("Note: uharfbuzz is not installed; automatic ligature verification "
              "was skipped (run: pip install uharfbuzz to enable it).")
        return []

    tmp_sfnt = woff2_path.with_suffix(".verify.ttf")
    try:
        font = TTFont(str(woff2_path))
        font.flavor = None
        font.save(str(tmp_sfnt))

        blob = hb.Blob.from_file_path(str(tmp_sfnt))
        face = hb.Face(blob)
        hb_font = hb.Font(face)

        broken = []
        for name in sorted(icon_names):
            buf = hb.Buffer()
            buf.add_str(name)
            buf.guess_segment_properties()
            hb.shape(hb_font, buf, {})
            if len(buf.glyph_infos) != 1 or buf.glyph_infos[0].codepoint == 0:
                broken.append(name)
    finally:
        tmp_sfnt.unlink(missing_ok=True)
    return broken


def ensure_woff2_support() -> None:
    try:
        import brotli  # noqa: F401
    except ImportError:
        try:
            import brotlicffi  # noqa: F401
        except ImportError:
            sys.exit("Writing .woff2 needs the 'brotli' package.\n"
                     "Install the requirements first: pip install -r requirements.txt")


def run_subset(font_path: Path, out_ttf: Path, names, codepoints: dict) -> None:
    """
    Run pyftsubset through the current interpreter (so it works even when the
    `pyftsubset` script is not on PATH). The unicode list and text go through
    temp files, which avoids the Windows command-line length limit when a
    project uses hundreds of icons.
    """
    with tempfile.TemporaryDirectory() as tmp:
        unicodes_file = Path(tmp) / "unicodes.txt"
        text_file = Path(tmp) / "text.txt"
        unicodes_file.write_text(
            "\n".join("U+" + codepoints[n] for n in names), encoding="utf-8")
        text_file.write_text(" ".join(names), encoding="utf-8")

        cmd = [
            sys.executable, "-m", "fontTools.subset",
            str(font_path),
            f"--output-file={out_ttf}",
            "--layout-features=*",
            "--no-layout-closure",
            f"--unicodes-file={unicodes_file}",
            f"--text-file={text_file}",
        ]
        subprocess.run(cmd, check=True)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Build a subset of Material Symbols Outlined containing "
                    "only the icons actually used in the project."
    )
    parser.add_argument(
        "--config",
        help="Path to the config file. Default: look for "
             "icon-subset.config.json or subsetter.config.json next to this "
             "script (or one/two levels up).",
    )
    parser.add_argument(
        "--root",
        help="Project folder to scan and to write the output into. Overrides "
             "the 'root' field of the config. Relative paths are taken from "
             "the current directory.",
    )
    parser.add_argument(
        "--version", action="version", version=f"icon_subset {__version__}"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    config, config_dir, root, config_path = load_config(args.config, args.root)

    if config_path:
        print(f"Using config: {config_path}")
    else:
        print("No config file found - using built-in defaults "
              "(see icon-subset.config.example.json to create one).")
    print(f"Project root: {root}")

    ensure_woff2_support()

    lookup_bases = _unique_dirs([config_dir, root, SCRIPT_DIR])
    font_path, codepoints_path = resolve_source_files(config, lookup_bases)
    print(f"Font:       {font_path}")
    print(f"Codepoints: {codepoints_path}")

    output_path = resolve_target(config["output"], root)
    cache_path = resolve_target(config["cache"], config_dir)
    patterns = [re.compile(p) for p in config["patterns"]]

    used_icons, files_scanned = find_used_icons(config["content"], patterns, root)
    if files_scanned == 0:
        print("Warning: no files matched the 'content' globs "
              f"{config['content']} under {root}.\n"
              "         Check 'content', or set 'root' / pass --root so that the "
              "globs start from your project folder.")
    else:
        print(f"Scanned {files_scanned} file(s).")

    used_icons |= set(config.get("safelist", []))
    codepoints = load_codepoints(codepoints_path)

    missing = [name for name in sorted(used_icons) if name not in codepoints]
    if missing:
        print("Warning: these names were not recognized as Material Symbols "
              "icons (typo, or a regex/safelist false-positive - ignored):")
        for name in missing:
            print(f"   - {name}")

    if not used_icons:
        sys.exit("No icons found; nothing to subset.")

    # --- compare with the previous run (change report) ---
    previous = set()
    if cache_path.exists():
        try:
            previous = set(json.loads(cache_path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, TypeError):
            print(f"Note: could not read the cache file, ignoring it: {cache_path}")
    current = used_icons & set(codepoints)
    if not current:
        sys.exit("None of the detected names are valid Material Symbols icons; "
                 "nothing to subset.")
    added = current - previous
    removed = previous - current
    if added:
        print(f"+ New icons: {', '.join(sorted(added))}")
    if removed:
        print(f"- Removed icons: {', '.join(sorted(removed))}")
    if not added and not removed and cache_path.exists():
        print("Everything is clean, no changes were found...")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_ttf = output_path.with_suffix(".build.ttf")
    try:
        run_subset(font_path, tmp_ttf, sorted(current), codepoints)

        font = TTFont(str(tmp_ttf))
        merge_ligature_subtables(font)
        font.flavor = "woff2"
        font.save(str(output_path))
    finally:
        tmp_ttf.unlink(missing_ok=True)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(sorted(current), ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n[OK] {len(current)} icon{'' if len(current) == 1 else 's'} subsetted -> {output_path}")
    print(f"     File size: {output_path.stat().st_size / 1024:.1f} KB")

    broken = verify_ligatures(output_path, current)
    if broken:
        print(
            "\n[!] These icons' ligatures did not substitute correctly after "
            "subsetting (a known fonttools / Material Symbols limitation; the "
            "glyph exists but doesn't form from its name text). In your HTML, "
            "write these with their direct codepoint instead of the text name "
            "(&#xXXXX;):"
        )
        for name in broken:
            code = codepoints.get(name, "?")
            print(f"   - {name}  ->  &#x{code};")
    elif HB_AVAILABLE:
        print("[OK] All icons were tested with HarfBuzz and substitute correctly.")


if __name__ == "__main__":
    main()
