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

For reference codes and names, turn on stylistic set 1 (Distinct I and l)
in a compatible app or apply the following CSS.

```css
.reference { font-feature-settings: "ss01" 1; }
```

## License and history

Keep `OFL.txt` with the fonts. See `FONTLOG.txt` for credits and changes.
