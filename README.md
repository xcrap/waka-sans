# Waka Sans (v1.0.2)

Waka Sans is a compact, low-contrast geometric sans-serif family with a wide
weight range—**Thin (100) to Ultra (1000)**—an **optical size axis (9–40)**,
true italics, and Latin Extended coverage.

GitHub Pages serves the interactive specimen directly from the root
[`index.html`](index.html).

Waka Sans is a renamed derivative of
[DM Sans](https://github.com/googlefonts/dm-fonts) (Copyright 2014 The DM Sans
Project Authors). It is redistributed under the
[SIL Open Font License 1.1](OFL.txt). The upstream license declares no Reserved
Font Names, permits modified and renamed derivatives, and is preserved in the
repository, release archive, and font metadata. See [`FONTLOG.txt`](FONTLOG.txt)
for the modification history.

## Design changes

The build settings live at the top of [`sources/build.py`](sources/build.py):

- **Tighter default spacing:** every non-zero advance is reduced by 12/1000 em
  (approximately `letter-spacing: -0.012em`).
- **Condensed W/w:** the diagonal construction is condensed 20% while its
  strokes are re-inflated to match V/v across the weight and optical-size
  design space. The advance width follows the outer tips of each letter so
  neighbouring letters stay separate at large optical sizes.
- **Alternates promoted to defaults:** the alternate g and number forms become
  the defaults. The original stylistic sets are retired, leaving one default
  form per character.
- **Tabular figures:** a `tnum` OpenType feature provides equal-width digits.
- **Ultra instance:** a named weight-1000 instance and complete static TTF/OTF
  families are included.

## Files

| Path | Contents |
| --- | --- |
| `WakaSans-1.0.2.zip` | Complete downloadable family with README, license, and font log |
| `fonts/variable/` | `WakaSans[opsz,wght].ttf` and italic variable TTF |
| `fonts/webfonts/` | Roman and italic variable WOFF2 webfonts |
| `fonts/ttf/` | 20 static TTFs: 10 weights in roman and italic |
| `fonts/otf/` | The same 20 static styles with CFF outlines |
| `index.html` | GitHub Pages-ready interactive specimen |
| `compare.html` | Waka Sans and DM Sans visual comparison |
| `sources/build.py` | Reproducible build pipeline |
| `sources/spacing.py` | Kerning, accent placement and tabular digit metrics |
| `sources/original/` | Unmodified upstream DM Sans variable-font inputs |

## GitHub Pages

The root `index.html`, `.nojekyll`, and
[`pages.yml`](.github/workflows/pages.yml) workflow are ready to publish the
specimen as a static GitHub Pages site. After creating the repository, choose
**Settings → Pages → Source → GitHub Actions** once; pushes to `main` then
deploy automatically.

## Web use

```css
@font-face {
  font-family: "Waka Sans";
  src: url("fonts/webfonts/WakaSans%5Bopsz,wght%5D.woff2") format("woff2");
  font-weight: 100 1000;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: "Waka Sans";
  src: url("fonts/webfonts/WakaSans-Italic%5Bopsz,wght%5D.woff2") format("woff2");
  font-weight: 100 1000;
  font-style: italic;
  font-display: swap;
}

body {
  font-family: "Waka Sans", system-ui, sans-serif;
  font-optical-sizing: auto;
}
```

Any weight between 100 and 1000 works. Set the optical size manually with
`font-variation-settings: "opsz" 40`, or leave `font-optical-sizing: auto` on.

## Rebuild

From the repository root:

```sh
.venv/bin/python sources/build.py
.venv/bin/python -m unittest discover -s sources -p 'test_*.py'
```

The build requires Python 3.10+, `fonttools[woff,ufo]`, and `brotli`:

```sh
python3 -m venv .venv
.venv/bin/pip install "fonttools[woff,ufo]" brotli
```

The command regenerates every TTF, OTF, and WOFF2 file and creates
`WakaSans-1.0.2.zip`.

## License

The font software is licensed under the SIL Open Font License 1.1. It may be
used commercially, embedded, modified, and redistributed under the OFL's
conditions. The license does not allow selling the font software by itself.
See [`OFL.txt`](OFL.txt) for the complete terms. This summary is informational,
not legal advice.
