# Waka Sans 1.0.4

Waka Sans is a compact geometric sans serif with true italics, weights from
100 to 1000, optical sizes from 9 to 40 and 424 mapped characters.

[Try Waka Sans](https://xcrap.github.io/waka-sans/) ·
[Compare with DM Sans](https://xcrap.github.io/waka-sans/compare.html) ·
[Installation guide](INSTALL.md) · [Change history](FONTLOG.txt)

## Downloads

Choose one desktop format. The formats share font names, so installing
several sets can make applications select a different copy than intended.

| Kit | Contents |
| --- | --- |
| [Variable](WakaSans-1.0.4-Variable.zip) | Two TTFs with continuous weight and optical size controls |
| [Static TTF](WakaSans-1.0.4-TTF.zip) | Ten upright and ten italic styles at optical size 14 |
| [Static OTF](WakaSans-1.0.4-OTF.zip) | The same 20 styles with CFF outlines |
| [Web](WakaSans-1.0.4-Web.zip) | Two variable WOFF2 files and a stylesheet |
| [Complete family](WakaSans-1.0.4.zip) | All four formats and the stylesheet |

Each kit includes the license, font log and installation guide.
[SHA256SUMS](SHA256SUMS) lists the checksums for all five downloads.

## Design

Waka Sans adapts [DM Sans](https://github.com/googlefonts/dm-fonts).
The build tightens nonzero advances by 12 units per 1,000 and corrects
local collisions between letters, accents, punctuation and figures. The
W and w have a 20% narrower skeleton with stroke weights matched to V and v.
The original a stays in place. The alternate g and numerals become defaults.

| OpenType setting | Result |
| --- | --- |
| `tnum` | Equal advances with centered figures for tables and schedules |
| `ss01` | Optional barred capital I and curved lowercase l, including accented forms |
| `subs` or `sinf` | Lowered digits from 0 to 9, also available as ₀₁₂₃₄₅₆₇₈₉ |
| `sups` | Superior digits from 0 to 9, also available as ⁰¹²³⁴⁵⁶⁷⁸⁹ |
| `frac` | Typesets fractions like 1/20 and 17/32 while leaving dates like 1/2/2026 alone |
| `ordn` | Ordinals such as 1a and 2o |
| `dlig` | Optional symbol shortcuts such as `arrow_down` and `arrow_right_roundel`. Ordinary text stays literal by default. |

The family includes prime and double prime (37°44′26″N), hyphen, nonbreaking
hyphen, Greek mu (μ) and the micro sign (µ). With fractions enabled, a short
date such as 1/2 is indistinguishable from a fraction. Apply `frac` only to
numbers meant as fractions, or type the fraction slash directly (17⁄32).

## Web use

Keep [WakaSans.css](WakaSans.css) and `fonts/webfonts/` together. Link the
stylesheet from your page and apply the family with CSS.

```html
<link rel="stylesheet" href="WakaSans.css">
```

```css
body {
  font-family: "Waka Sans", system-ui, sans-serif;
  font-optical-sizing: auto;
}
```

Set `font-weight` to any value from 100 to 1000. Use
`font-variation-settings: "opsz" 40` for a fixed display setting.
The playground can copy the full style or share it in a link. Text stays out
of the link unless you enable “Include my text in the link”.

## Build and verify

Use Python 3.10 or later. The reference build uses Python 3.12 and the
versions in [requirements.txt](requirements.txt).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python sources/build.py
```

The build checks both original fonts, generates all formats in a temporary
directory, runs the test suite and validates the packages before replacing
managed outputs. Each release has a fixed timestamp. To verify existing
files without rebuilding, run both commands below.

```sh
.venv/bin/python sources/build.py --check
.venv/bin/python -m unittest discover -s sources -p 'test_*.py'
```

The tests use HarfBuzz to shape text in the compiled fonts and Skia PathOps
to check punctuation, accents, file names and codes for overlapping ink.
They cover both variable styles at ten weights, five optical sizes and
intermediate settings, plus all 40 static fonts.

[sources/build.py](sources/build.py) handles the family, W construction,
format conversion and packages. [features.py](sources/features.py) handles
superscripts and optional shortcuts. [characters.py](sources/characters.py)
draws the new marks and letterforms. [numbers_ot.py](sources/numbers_ot.py)
handles fractions, subscripts and ordinals. [desktop.py](sources/desktop.py)
aligns the variable defaults with the static styles. [spacing.py](sources/spacing.py)
builds kerning and anchor adjustments. [inventory.py](sources/inventory.py)
generates the character list for both pages. The original source fonts are
in [sources/original/](sources/original/). Only the comparison page needs
the two reference webfonts in `fonts/reference/`.

## Check the specimen locally

Serve the repository with `python3 -m http.server 8000 --bind 127.0.0.1`.
Open [the specimen](http://127.0.0.1:8000/) or
[the comparison](http://127.0.0.1:8000/compare.html).
Optional browser tests use Node.js and Playwright. Install in a temporary
directory to keep the static site free of dependencies.

```sh
tools=$(mktemp -d)
npm install --prefix "$tools" playwright@1.61.1
"$tools/node_modules/.bin/playwright" install chromium webkit
NODE_PATH="$tools/node_modules" node sources/test_specimen.cjs
```

Pushes to `main` run the existing [Pages workflow](.github/workflows/pages.yml).
It verifies the download checksums, archives and links before upload.
GitHub Releases are separate from Pages deployments.

## License

Copyright 2014 The DM Sans Project Authors. Waka Sans modifications
copyright 2026 The Waka Sans Project Authors. Both families are distributed
under the [SIL Open Font License 1.1](OFL.txt). The upstream copyright and
license are preserved in the fonts and download kits.
