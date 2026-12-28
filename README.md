# Waka Sans 1.0.8

Waka Sans is a compact geometric sans serif with true italics, weights from
100 to 1000, optical sizes from 9 to 40, a grade axis from −100 to +100
and 476 mapped characters. Version 1.0.8 adds Latin letters including
Ŧ, Ǥ, Ʒ and their lowercase forms, the Hawaiian ʻokina, a dotted circle
for displaying isolated marks, and line and paragraph separators.

[Try Waka Sans](https://xcrap.github.io/waka-sans/) ·
[Compare with DM Sans](https://xcrap.github.io/waka-sans/compare.html) ·
[Installation guide](INSTALL.md) · [Change history](FONTLOG.txt)

![Waka Sans upright and italic with Portuguese and English samples](docs/waka-sans.png)

## Downloads

Choose one desktop format. The formats share font names, so installing
several sets can make applications select a different copy than intended.

| Kit | Contents |
| --- | --- |
| [Variable](WakaSans-1.0.8-Variable.zip) | Two TTFs with continuous weight, optical size and grade controls |
| [Static TTF](WakaSans-1.0.8-TTF.zip) | Ten upright and ten italic styles at optical size 14 |
| [Static OTF](WakaSans-1.0.8-OTF.zip) | The same 20 styles with CFF outlines |
| [Web](WakaSans-1.0.8-Web.zip) | Two variable WOFF2 files and a stylesheet |
| [Complete family](WakaSans-1.0.8.zip) | All four formats and the stylesheet |

Each kit includes the license, font log and installation guide.
[SHA256SUMS](SHA256SUMS) lists the checksums for all five downloads.

## Design

Waka Sans adapts [DM Sans](https://github.com/googlefonts/dm-fonts).
The build tightens nonzero advances by 12 units per 1,000 and corrects
local collisions between letters, accents, punctuation and figures. The
W and w have a 20% narrower skeleton with stroke weights matched to V and v.
The double-storey **a** has a rising bowl, the **k** joins lower on the stem
and the **t** has a straight upper stem. A short hook finishes the **y**.
The **R** shares its bowl with **P**. These five shapes are the defaults
across the full weight range in upright and italic. The alternate **g**
and numerals remain the defaults.

| OpenType setting | Result |
| --- | --- |
| `tnum` | Equal advances with centered figures for tables and schedules |
| `ss01` | Optional barred capital I and curved lowercase l, including accented forms |
| `ss02` | Stable numbers for timers, coordinates and prices across weights and optical sizes |
| `zero` | A slashed zero for codes, including tabular and stable forms |
| `calt` | Center colons between digits and align prefix signs and binary operators in numeric expressions by default |
| `case` | Align guillemets, brackets, hyphens and dashes with capital letters |
| `subs` or `sinf` | Lowered digits from 0 to 9, also available as ₀₁₂₃₄₅₆₇₈₉ |
| `sups` | Superior digits from 0 to 9, also available as ⁰¹²³⁴⁵⁶⁷⁸⁹ |
| `frac` | Typesets fractions like 1/20 and 17/32 while leaving dates like 1/2/2026 alone |
| `ordn` | Ordinals such as 1a, 2.O, 1st, 2nd, 3rd and 11th, preserving seat codes like 12A |
| `dlig` | Optional symbol shortcuts such as `arrow_down` and `arrow_right_roundel`. Ordinary text stays literal by default. |

The family includes prime and double prime (37°44′26″N), hyphen, nonbreaking
hyphen, Greek mu (μ) and the micro sign (µ). It also covers ⅓, ⅔, ⅛, ⅜,
⅝ and ⅞ directly. Both Ω and Ω use the same drawing. With fractions enabled, a short
date such as 1/2 is indistinguishable from a fraction. Apply `frac` only to
numbers meant as fractions, or type the fraction slash directly (17⁄32).

Keyboard and interface symbols are drawn in the font (⌘ ⌥ ⇧ ⌃ ↵ ⏎ ⇥ ⌫ ⌦ ⎋ ✓ ✕ ★ ☆).
At matching weight and optical size, upright and italic tabular digits
share the same advance. This also applies to the slashed tabular zero.
The figure space (U+2007) matches a tabular digit and the punctuation space
(U+2008) matches a period. Thin space (U+2009) and narrow no-break space
(U+202F) are each about one sixth of an em.

Use `ss02` on numeric fields. It also fixes the widths of spaces, common
separators, primes and currency signs, and takes precedence over `tnum`. Applications
with an OpenType alternate picker can access individual letter and digit
variants through `aalt`.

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
Use `font-variation-settings: "GRAD" 75` to darken an active navigation
label without shifting its neighbors. Negative values lighten the strokes.
The effect tapers near Thin and Ultra to protect hairlines and counters.
Grade defaults to zero in both variable styles and is fixed at zero in
static files. The variable filenames now list all three axes as `[GRAD,opsz,wght]`.
When upgrading a self-hosted site, replace the stylesheet and font files
together. The variable fonts have named weights from Thin to Black.
For Ultra, use weight 1000 or install the static Ultra styles.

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
format conversion and packages. [letterforms.py](sources/letterforms.py)
draws the default a, k, t, y and R across the three axes. [features.py](sources/features.py) handles
superscripts and optional shortcuts. [characters.py](sources/characters.py)
draws the new marks and letterforms. [numbers_ot.py](sources/numbers_ot.py)
handles fractions, subscripts and ordinals. [desktop.py](sources/desktop.py)
aligns the variable defaults with the static styles. [optical.py](sources/optical.py)
refines openings, joins and accents. [symbols.py](sources/symbols.py)
draws keyboard and interface signs. [grade.py](sources/grade.py)
builds the width-preserving Grade axis. [figures.py](sources/figures.py)
builds the stable numbers and slashed zero. [alignment.py](sources/alignment.py)
positions punctuation for capitals and numbers. [spacing.py](sources/spacing.py)
builds kerning and anchor adjustments. [inventory.py](sources/inventory.py)
generates the character list for both pages. [gf_coverage.py](sources/gf_coverage.py)
builds extended Latin characters and the dotted circle.
[gf_outlines.py](sources/gf_outlines.py) handles component translations,
contour direction, vertical alignment and overlap flags.
[gf_names.py](sources/gf_names.py) finalizes names, axis records and
supported scripts. The original source fonts are
in [sources/original/](sources/original/). Only the comparison page needs
the two reference webfonts in `fonts/reference/`.

## Google Fonts checks

After building, run the Google Fonts profile on the two variable TTFs
together so the family checks can compare them. Version 1.0.8 was tested
with [Fontspector](https://github.com/fonttools/fontspector) 1.9.3.

```sh
fontspector -p googlefonts --full-lists fonts/variable/*.ttf
```

Review the alignment results against the actual contours. Some points
near the baseline and cap height are joins within curves or the sides
of braces. The subsetting results concern Google’s inferred Latin delivery
ranges. The self-hosted webfonts include the full character set.
[Google Fonts onboarding](https://googlefonts.github.io/gf-guide/onboarding.html)
also requires a separate design and source review.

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
