# Installing Waka Sans

Extract the ZIP before installing. Each kit contains the files for its format.
The complete family also includes the other formats listed below.

## Desktop

Choose one desktop format. The options share font names, so installing several
formats together can leave your application using an unexpected version.
Deactivate older copies before updating, then restart any open design apps.

1. For applications with variable font support, install both TTF files in
   `fonts/variable/`. One is upright and the other is italic. Use the weight
   control from 100 to 1000 and the optical size control from 9 to 40.
   Grade (−100 to +100) adjusts stroke thickness without changing text
   width. The default grade is zero. Static fonts use this same grade.
   Named presets cover Thin through Black. For Ultra, move the weight
   control to 1000 or use the static Ultra and Ultra Italic files.
   The default optical size is 14. For documents that relied on the earlier
   default with automatic sizing disabled, set the optical size to 9.
2. If the application requires individual styles, choose either `fonts/ttf/`
   or `fonts/otf/`. Both contain ten weights with matching italics. These
   styles use optical size 14.
3. On macOS, open the selected files in Font Book and choose Install. On
   Windows, select the files in File Explorer and choose Install from the
   context menu. On Linux, copy the files to `~/.local/share/fonts/` and
   refresh the font cache with `fc-cache -f` if needed.

## Web

Starting with 1.0.8 the filenames include all three axes as
`[GRAD,opsz,wght]`. Replace both the stylesheet and the font files
when upgrading. If you wrote your own CSS, update the URLs there too.

Copy `WakaSans.css` and the `fonts/webfonts/` directory together, keeping
their relative paths. Link the stylesheet from your page, adjusting its
location as needed.

```html
<link rel="stylesheet" href="WakaSans.css">
```

```css
body {
  font-family: "Waka Sans", system-ui, sans-serif;
  font-optical-sizing: auto;
}
```

Use `font-weight` for any value from 100 to 1000 and `font-style: italic`
for the matching italic. The WOFF2 files are intended for web use.

### Using the npm package

Choose one command in your application directory.

```sh
bun add waka-sans@1.0.10
```

```sh
npm install waka-sans@1.0.10
```

You can also install the tarball from the tagged release.

```sh
npm install https://github.com/xcrap/waka-sans/releases/download/v1.0.10/waka-sans-1.0.10.tgz
```

Import the stylesheet once in your application entry point.

```js
import "waka-sans/WakaSans.css";
```

Use the same CSS family name and settings as above. The package includes
one complete WOFF2 per style. This keeps optional features available and
lets the browser kern pairs such as Tě even across different Latin ranges.
Remove other Waka Sans font imports when switching to this package.

### OpenType and variation settings

For reference codes and names, turn on stylistic set 1 (Distinct I and l)
in a compatible app or apply the following CSS.

```css
.active-label { font-variation-settings: "GRAD" 75; }
.reference { font-feature-settings: "ss01" 1, "zero" 1; }
.timer, .price { font-feature-settings: "ss02" 1; }
.uppercase-heading { font-feature-settings: "case" 1; }
```

The active label uses a positive grade for emphasis without moving nearby
labels. Use a negative grade to lighten text. Grade requires a variable file.

The reference style also adds a slash to zero. Use set 2 (Stable numbers)
on numeric fields to keep times, coordinates and prices aligned when their weight
changes. It covers digits, primes, common currency signs, separators
and spaces. Use figure space (U+2007) to leave one digit blank and narrow
no-break space (U+202F) to keep units attached to a value.
For a table set at one weight, `font-variant-numeric: tabular-nums` uses
the more compact tabular figures.

The `case` feature centers guillemets, brackets, hyphens and dashes on capital letters.
Time colons, prefix signs (+351, −5, ±2), thresholds (≥5, ≈25), price
changes (+€12,50) and binary operators align automatically
in apps with contextual positioning. To disable it, set
`font-feature-settings: "calt" 0`. The `ordn` feature accepts 1a, 2o, 1.A
and 2.O. Use the period with uppercase letters to distinguish ordinals
from seat or product codes. Lowercase English suffixes also work for
standalone numbers of up to 16 digits (1st, 2nd, 3rd, 11th and 21st).

## License and history

Keep `OFL.txt` with the fonts. See `FONTLOG.txt` for credits and changes.
