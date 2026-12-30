/* Local browser checks. Run against the static server described in README.md. */
const assert = require("node:assert/strict");
const { chromium, webkit } = require("playwright");
const base = process.env.SPECIMEN_URL || "http://127.0.0.1:8000/";

async function exercise(browserType) {
  const browser = await browserType.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: {width: 1280, height: 720}, reducedMotion: "reduce" });
    const errors = [], fonts = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("response", r => {
      if (r.status() >= 400) errors.push(r.url());
      if (r.request().resourceType() === "font") fonts.push(r.url());
    });
    const at = selector => page.locator(selector);
    const frame = () => page.evaluate(() => new Promise(resolve =>
      requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
    async function setGrade(value) {
      await at("#i-grad").evaluate((input, grade) => {
        input.value = grade;
        input.dispatchEvent(new Event("input", { bubbles: true }));
      }, value);
      await frame();
      assert.equal(Number(await at("#o-grad").textContent()), value);
    }
    async function checkGrid(id) {
      assert.equal(await at(id + " button").count(), 491);
      assert.equal(await at(id + ' [aria-label="Spaces & controls"] button').count(), 9);
      assert.equal(await at(id + ' [aria-label="Keyboard & interface"] button').count(), 14);
      const current = at(id + " button[tabindex='0']");
      assert.match(await current.getAttribute("aria-label"), /U\+0067/);
      await current.press("ArrowRight");
      assert.match(await current.getAttribute("aria-label"), /U\+0068/);
      await current.press("Tab");
      assert.equal(await at(id + " button:focus").count(), 0);
    }
    const checkWidths = async () => {
      for (const width of [320, 390, 768, 1280]) {
        await page.setViewportSize({width, height: 844});
        await frame();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      }
    };
    await page.goto(new URL("compare.html", base).href);
    await page.waitForFunction(() => document.querySelector("#m-waka").textContent.includes("/em"));
    assert.deepEqual(fonts.map(name => name.includes("Italic")), [false, false]);
    for (const italic of [false, true]) {
      if (italic) {
        await at("#t-italic").click();
        await page.waitForFunction(() => document.querySelector("#m-waka").textContent.includes("/em"));
      }
      for (const [size, upright, slanted] of [[40, [573,557], [572,568]],
          [9, [628,582], [625,569]], [14, [636,570], [637,557]]]) {
        await at("#i-opsz").evaluate((input, value) => {
          input.value = value;
          input.dispatchEvent(new Event("input", { bubbles: true }));
        }, size);
        await frame();
        const expected = italic ? slanted : upright;
        const actual = await Promise.all(["waka","dm"].map(async k => parseInt(await at("#m-" + k).textContent())));
        assert.deepEqual(actual, expected);
        for (const k of ["w", "d"]) {
          const lines = await at("#para-" + k).evaluate(p => Math.round(p.getBoundingClientRect().height / parseFloat(getComputedStyle(p).lineHeight)));
          assert.equal(parseInt(await at("#count-" + k).textContent()), lines);
        }
      }
    }
    assert.equal(fonts.length, 4);
    const measured = await at("#m-waka").textContent();
    await setGrade(100);
    assert.equal(await at("#m-waka").textContent(), measured);
    assert.match(await at("#advance-w").evaluate(e => getComputedStyle(e).fontVariationSettings), /GRAD. 100/);
    await setGrade(0);
    await checkGrid("#gsets");
    for (const [code, label] of [["2028", "LS"], ["2029", "PS"]]) {
      const button = at('#gsets button[aria-label^="U+' + code + '"]');
      assert.ok((await button.textContent()).includes(label));
      await button.click();
      await frame();
      assert.equal(await at("#m-waka").textContent(), "Control");
      assert.equal(await at("#m-dm").textContent(), "Unavailable");
    }
    await at('#gsets button[aria-label^="U+2079"]').click();
    await frame();
    assert.equal(await at("#m-dm").textContent(), "Unavailable");
    for (const code of ["2007", "2008", "2009", "202F"]) {
      await at('#gsets button[aria-label^="U+' + code + '"]').click();
      await frame();
      assert.equal(await at("#m-dm").textContent(), "Unavailable");
      const units = parseInt(await at("#m-waka").textContent());
      const shown = await at("#insp-pair .fw .space-mark").evaluate(el =>
        1000 * el.getBoundingClientRect().width / parseFloat(getComputedStyle(el).fontSize));
      assert.ok(Math.abs(units - shown) < 2, code);
    }
    await at('#gsets button[aria-label^="U+0328"]').click();
    await frame();
    assert.equal(await at("#m-waka").textContent(), "0 /em");
    await checkWidths();

    await page.goto(base);
    await page.evaluate(() => document.fonts.ready);
    const install = [
      "bun add waka-sans", "npm install waka-sans",
      'import "waka-sans/WakaSans.css";', 'font-family: "Waka Sans", sans-serif;',
    ];
    assert.deepEqual(await at(".install-steps code").allTextContents(), install);
    assert.equal(await at(".install-head a").getAttribute("href"), "https://www.npmjs.com/package/waka-sans");
    assert.equal(await at("#toast").evaluate(el => el.getBoundingClientRect().top >= innerHeight), true);
    assert.ok((await at("header a[download]").boundingBox()).y < 150);
    await at('header a[href="#download"]').focus();
    // macOS WebKit uses Option + Tab to include links in focus traversal.
    const tabLinks = browserType === webkit && process.platform === "darwin" ? "Alt+Tab" : "Tab";
    await page.keyboard.press(tabLinks);
    assert.equal(await at("header a[download]:focus").count(), 1);
    const family = page.waitForEvent("download");
    await page.keyboard.press("Enter");
    assert.equal((await family).suggestedFilename(), "WakaSans-1.0.10.zip");
    assert.ok(await at("#poster-canvas").evaluate(c => c.width < 1100));
    await checkWidths();
    await at("#wave-word").scrollIntoViewIfNeeded();
    await frame();
    const wave = () => at("#wave-word").evaluate(el => el.firstElementChild.style.fontVariationSettings);
    const resting = await wave();
    assert.ok(await at("#wave-pause").isDisabled());
    await frame();
    assert.equal(await wave(), resting);
    await page.emulateMedia({reducedMotion:"no-preference"});
    await page.waitForFunction(value =>
      document.querySelector("#wave-word span").style.fontVariationSettings !== value, resting);
    await at("#wave-pause").click();
    const frozen = await wave();
    await frame();
    assert.equal(await wave(), frozen);
    await page.emulateMedia({reducedMotion:"reduce"});
    for (const [label, feature] of [["Legibility", "ss01"], ["Subscripts", "subs"],
        ["Stable", "ss02"], ["Codes", "zero"], ["Caps", "case"]]) {
      await at("#lab-presets").getByText(label).click();
      assert.ok((await at("#lab-css").textContent()).includes('"' + feature + '" 1'));
      await at("#t-" + feature).click();
      assert.equal(await at("#t-" + feature).getAttribute("aria-pressed"), "false");
      const toggle = at('[data-feat="' + feature + '"]');
      await toggle.press("Space");
      assert.match(await toggle.evaluate(el => el.closest(".ft").querySelector(".demo").style.fontFeatureSettings), new RegExp(feature));
    }
    await at("#lab-presets").getByText("Shortcuts").click();
    assert.equal(await at("#coverage").textContent(), "All characters supported");
    await at("#lab-presets").getByText("Grade").click();
    await at("#lab-stage").fill("Projetos");
    const textWidth = () => at("#lab-stage").evaluate(el => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return range.getBoundingClientRect().width;
    });
    const dark = await textWidth();
    assert.match(await at("#lab-css").textContent(), /"GRAD" 100/);
    const darkImage = await at("#lab-stage").screenshot({caret: "hide"});
    await setGrade(-100);
    assert.equal(await textWidth(), dark);
    assert.ok(!darkImage.equals(await at("#lab-stage").screenshot({caret: "hide"})));
    await at("#t-auto").click();
    assert.match(await at("#lab-css").textContent(), /"GRAD" -100/);
    assert.doesNotMatch(await at("#lab-css").textContent(), /"opsz"/);
    await at("#lab-presets").getByText("Alignment").click();
    assert.equal(await at("#i-grad").inputValue(), "0");
    assert.equal(await at("#t-calt").getAttribute("aria-pressed"), "true");
    await at("#t-calt").click();
    assert.match(await at("#lab-css").textContent(), /"calt" 0/);
    const alignment = at('[data-feat="calt"]');
    assert.ok(await alignment.isChecked());
    await alignment.press("Space");
    assert.match(await alignment.evaluate(el => el.closest(".ft").querySelector(".demo").style.fontFeatureSettings), /"calt" 0/);
    await at("#lab-presets").getByText("Coordinates").click();
    assert.equal(await at("#t-calt").getAttribute("aria-pressed"), "true");
    assert.equal(await at("#coverage").textContent(), "All characters supported");
    await page.goto(base + "#playground?sups=1&subs=1&text=CO2");
    await page.waitForFunction(() => document.getElementById("lab-stage").textContent === "CO2");
    for (const [selected, other] of [["sups", "subs"], ["subs", "sups"], ["sups", "subs"]]) {
      if (await at("#t-" + selected).getAttribute("aria-pressed") !== "true") {
        await at("#t-" + selected).click();
      }
      assert.equal(await at("#t-" + selected).getAttribute("aria-pressed"), "true");
      assert.equal(await at("#t-" + other).getAttribute("aria-pressed"), "false");
      assert.ok((await at("#lab-css").textContent()).includes('font-feature-settings: "' + selected + '" 1;'));
    }
    await at("#lab-presets").getByText("Fine print").click();
    await at("#t-center").click();
    assert.match(await at("#lab-css").textContent(), /font-size: 12px;[\s\S]*text-align: center;/);
    await at("#lab-stage").fill("Açores Ω O\u0328 ⁹");
    assert.equal(await at("#coverage").textContent(), "All characters supported");
    await at("#lab-stage").fill("⅓⅔⅛⅜⅝⅞ Ω");
    assert.equal(await at("#coverage").textContent(), "All characters supported");
    await at("#lab-stage").fill("Ж");
    assert.match(await at("#coverage").textContent(), /U\+0416/);
    await at("#lab-stage").fill("Ω");
    for (const tag of ["ss02", "zero", "case", "calt"]) await at("#t-" + tag).click();
    // Keep clipboard writes local to the test page.
    await page.evaluate(() => Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async value => { window.copied = value; } },
    }));
    await at("#lab-share").click();
    assert.doesNotMatch(await page.evaluate(() => window.copied), /[?&]text=/);
    await setGrade(-45);
    await at("#lab-include-text").check();
    await at("#lab-share").click();
    const shared = await page.evaluate(() => window.copied);
    await at("#lab-presets").getByText("Word", {exact:true}).click();
    await page.goto(shared);
    await page.waitForFunction(() => document.getElementById("lab-stage").textContent === "Ω");
    assert.equal(await at("#lab-include-text").isChecked(), false);
    assert.equal(await at("#i-grad").inputValue(), "-45");
    assert.match(await at("#lab-css").textContent(), /font-size: 12px;[\s\S]*text-align: center;/);
    for (const tag of ["ss02", "zero", "case", "calt"]) {
      const expected = tag === "calt" ? "0" : "1";
      assert.equal(new URLSearchParams(new URL(shared).hash.split("?")[1]).get(tag), expected);
      assert.ok((await at("#lab-css").textContent()).includes('"' + tag + '" ' + expected));
    }
    await at("#lab-presets").getByText("Arrows").click();
    assert.match(await at("#lab-css").textContent(), /"dlig" 1/);
    await checkGrid("#gmap");
    await at('#gmap button[aria-label^="U+202F"]').click();
    await at("#gi-copy").click();
    assert.equal(await page.evaluate(() => window.copied), "\u202f");
    await at("#dep-pt").click();
    assert.equal(await at("#dep-table").getAttribute("lang"), "pt");
    await at("#dep-tnum").click();
    assert.equal(await at("#dep-table").evaluate(t => t.style.fontVariantNumeric), "proportional-nums");
    const table = await at("#dep-table").textContent();
    await at("#dep-next").click();
    assert.notEqual(await at("#dep-table").textContent(), table);
    assert.equal(await at("#mx button").count(), 50);
    assert.equal(await at("#famline button").count(), 10);
    await at('[data-feat="sups"]').press("Space");
    assert.ok(await at('[data-feat="sups"]').isChecked());
    await at("#poster-canvas").scrollIntoViewIfNeeded();
    await page.waitForFunction(() => document.getElementById("poster-canvas").width > 1);
    const download = page.waitForEvent("download");
    await at("#pm-save").click();
    const png = await require("node:fs/promises").readFile(await (await download).path());
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [2200, 2932]);
    assert.ok(png.length > 50000);
    assert.equal(await at("input[type=range]").evaluateAll(els =>
      els.every(el => el.labels.length || el.hasAttribute("aria-label"))), true);
    assert.deepEqual(errors, []);
    const plain = await browser.newPage({ javaScriptEnabled: false });
    await plain.goto(base);
    assert.deepEqual(await plain.locator(".install-steps code:visible").allTextContents(), install);
    assert.equal(await plain.locator(".install-steps button:visible").count(), 0);
    assert.equal(await plain.locator("#download a[download]:visible").count(), 5);
    assert.equal(await plain.locator("#download .download-row").first().evaluate(el => getComputedStyle(el).opacity), "1");
    console.log(browserType.name(), "passed");
  } finally {
    await browser.close();
  }
}

(async () => {
  for (const engine of [chromium, webkit]) await exercise(engine);
})().catch(err => { console.error(err); process.exitCode = 1; });
