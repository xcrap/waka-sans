/* Run with Node and Playwright against the tarball produced by npm pack. */
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const { createRequire } = require("node:module");
const { tmpdir } = require("node:os");
const path = require("node:path");
const { chromium, webkit } = require("playwright");

function install(dir, archive) {
  const consumer = path.join(dir, "package.json");
  fs.writeFileSync(consumer, JSON.stringify({ private: true }));
  execFileSync("npm", ["install", "--offline", "--ignore-scripts", "--no-audit",
    "--no-fund", "--cache", path.join(dir, "cache"), archive], { cwd: dir });
  const dependencies = Object.keys(JSON.parse(fs.readFileSync(consumer, "utf8")).dependencies);
  assert.equal(dependencies.length, 1);
  const [name] = dependencies;
  const resolve = createRequire(consumer).resolve;
  const manifest = resolve(name + "/package.json");
  const root = path.dirname(manifest);
  assert.equal(root, fs.realpathSync(path.join(dir, "node_modules", name)));
  const metadata = JSON.parse(fs.readFileSync(manifest, "utf8"));
  const css = resolve(name);
  assert.equal(css, resolve(name + "/WakaSans.css"));
  assert.equal(css, path.resolve(root, metadata.main));
  assert.equal(css, path.resolve(root, metadata.style));
  // esbuild resolves CSS URLs as literal paths. Encoded brackets work in browsers
  // but fail to bundle when the actual filenames have [GRAD,opsz,wght].
  const urls = fs.readFileSync(css, "utf8").matchAll(/url\(\s*["']?([^"')\s]+)["']?\s*\)/g);
  for (const [, file] of urls) {
    assert.ok(fs.existsSync(path.resolve(path.dirname(css), file)), "Missing literal CSS asset " + file);
  }
  return css;
}

async function exercise(engine, css) {
  const browser = await engine.launch();
  try {
    const page = await browser.newPage();
    const fonts = new Set();
    // Serve only the installed files. A broken URL must not fall back to the checkout.
    const origin = "https://consumer.invalid";
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      const key = decodeURIComponent(url.pathname);
      if (url.origin !== origin) return route.abort();
      if (key === "/") return route.fulfill({ contentType: "text/html", body: `
        <!doctype html><meta charset="utf-8">
        <link rel="stylesheet" href="/assets/WakaSans.css">
        <span style="display:inline-block;white-space:pre;font:1000px 'Waka Sans';
          font-synthesis:none;font-kerning:normal;font-optical-sizing:none;
          font-variation-settings:'opsz' 14,'GRAD' 0">Waka Sans</span>` });
      if (key === "/assets/WakaSans.css") return route.fulfill({ path: css });
      if (!/^\/assets\/fonts\/webfonts\/[^/]+\.woff2$/.test(key)) return route.abort();
      const file = path.join(path.dirname(css), key.slice("/assets/".length));
      if (!fs.existsSync(file)) return route.abort();
      fonts.add(key);
      return route.fulfill({ path: file, contentType: "font/woff2" });
    });
    await page.goto(origin);
    for (const style of ["normal", "italic"]) {
      const sample = await page.evaluate(async style => {
        const el = document.querySelector("span");
        el.style.fontStyle = style;
        el.style.fontKerning = "normal";
        const faces = await document.fonts.load(style + ' 400 1000px "Waka Sans"');
        function measure(text, tag, weight = 400) {
          el.textContent = text;
          el.style.fontWeight = weight;
          el.style.fontFeatureSettings = tag ? '"' + tag + '"' : "normal";
          return el.getBoundingClientRect().width;
        }
        const clock = [400, 700].map(w => measure("12:34:56", "ss02", w));
        const plain = measure("12:34:56");
        const alternate = measure("Il", "ss01") > measure("Il");
        const shortcut = measure("arrow_down", "dlig") < measure("arrow_down");
        // These pairs straddle the Latin and extra ranges in split webfonts.
        const offsets = ["Wī", "Tě"].map(pair => {
          el.style.fontKerning = "normal";
          const kerned = measure(pair);
          el.style.fontKerning = "none";
          return kerned - measure(pair);
        });
        return { styles: faces.map(f => f.style), clock, plain, alternate, shortcut, offsets };
      }, style);
      const label = engine.name() + " " + style;
      assert.deepEqual(sample.styles, [style], label + " face");
      assert.notEqual(sample.clock[0], sample.plain, label + " ss02");
      assert.equal(sample.clock[0], sample.clock[1], label + " stable numbers");
      assert.ok(sample.alternate && sample.shortcut, label + " ss01 and dlig");
      assert.ok(sample.offsets[0] > 0 && sample.offsets[1] < 0, label + " mixed Latin kerning");
    }
    assert.deepEqual([...fonts].map(file => file.includes("Italic")), [false, true],
      engine.name() + " loads one upright file followed by one italic file");
    console.log(engine.name(), "installed npm package passed");
  } finally {
    await browser.close();
  }
}

(async () => {
  assert.equal(process.argv.length, 3, "Usage: node sources/test_npm.cjs <package.tgz>");
  const dir = fs.mkdtempSync(path.join(tmpdir(), "waka-consumer-"));
  try {
    const css = install(dir, path.resolve(process.argv[2]));
    for (const engine of [chromium, webkit]) await exercise(engine, css);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
})().catch(err => { console.error(err); process.exitCode = 1; });
