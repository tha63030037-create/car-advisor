/*
 * End-to-end smoke test for KUI CAR (คุยคาร์).
 * Runs the main user flows in a real browser and exits non-zero on the first failure.
 *
 *   BASE_URL=http://localhost:3000 node e2e/smoke.cjs        (local: backend on :8000, frontend on :3000)
 *   BASE_URL=https://car-advisor-three.vercel.app node e2e/smoke.cjs
 *
 * Needs Playwright (npm i -D playwright && npx playwright install chromium).
 * Set SUBMIT_FEEDBACK=1 to also send one test feedback (it is stored, so leave it off against production).
 */
const { chromium, devices } = require("playwright");

const BASE = (process.env.BASE_URL || "http://localhost:3000").replace(/\/$/, "");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failures = 0;
function check(ok, label) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${label}`);
  if (!ok) failures++;
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const pageErrors = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));

  // 1. landing + static pages
  for (const path of ["/", "/cars", "/compare", "/chat", "/how-it-works", "/feedback"]) {
    const res = await page.goto(BASE + path);
    check(res && res.status() === 200, `GET ${path} -> 200`);
  }

  // 2. advisor: the 5-question card in chat. Budget is required: no "ไม่จำกัด / ข้าม" chip and both
  //    submit buttons stay disabled until a budget is chosen via input/slider/quick-fill; then ranked match cards arrive.
  await page.goto(BASE + "/advisor");
  await page.waitForSelector(".all5 .chip");
  const card = page.locator(".all5");
  check((await card.locator("text=ไม่จำกัด").count()) === 0, "budget question has no 'ไม่จำกัด / ข้าม' chip");
  check(await card.locator("input[aria-label='งบซื้อรถ (บาท)']").isVisible(), "direct budget input is visible");
  check(await card.locator("input[type='range']").isVisible(), "budget slider is visible");
  check(await card.locator(".chip", { hasText: "5 ล้าน" }).isVisible(), "'5 ล้าน' quick-fill chip is visible");
  const go = card.locator("button.go");
  const skip = card.locator("button.skip");
  check(await go.isDisabled() && await skip.isDisabled(), "submit + skip are disabled until a budget is picked");
  await card.locator(".chip", { hasText: "1 ล้าน" }).click();
  check(await go.isEnabled() && await skip.isEnabled(), "submit + skip enable after picking a budget");
  const [rec] = await Promise.all([
    page.waitForRequest((r) => r.url().includes("/api/v2/recommend") && r.method() === "POST", { timeout: 20000 }),
    skip.click(),
  ]);
  const body = JSON.parse(rec.postData() || "{}");
  check(body.budget === 1000000 && body.budget_min === null, `recommend sends the chosen budget (budget ${body.budget}, min ${body.budget_min})`);
  await page.waitForSelector(".rank-list", { timeout: 20000 });
  check(await page.locator(".rank-list").isVisible(), "ranked match cards show after submitting");
  await page.waitForSelector(".ai-explain", { timeout: 20000 });
  check(await page.locator(".ai-explain").isVisible(), "AI top-3 explanation card shows");

  // 3. car detail: ORA 5 EV price and photo
  await page.goto(BASE + "/car/148");
  await page.waitForSelector("text=GWM ORA 5 EV", { timeout: 20000 });
  check((await page.innerText("main")).includes("669,000"), "ORA 5 EV (#148) shows 669,000 บาท");
  const img = page.locator("main img").first();
  await img.scrollIntoViewIfNeeded();
  await sleep(1500);
  check(await img.evaluate((i) => i.complete && i.naturalWidth > 0), "car detail main photo loads");

  // 4. compare via share link, including a discontinued id
  await page.goto(BASE + "/compare?ids=82,83");
  await page.waitForSelector("text=BYD Atto 3", { timeout: 20000 });
  check((await page.innerText("main")).includes("BYD Dolphin"), "compare link loads both cars");

  // 5. feedback (opt-in)
  if (process.env.SUBMIT_FEEDBACK === "1") {
    await page.goto(BASE + "/feedback");
    await page.click("text=Bug");
    await page.fill("textarea", "e2e smoke test, safe to delete");
    await page.check("input[type=checkbox]");
    const [resp] = await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/feedback") && r.request().method() === "POST"),
      page.click("text=SUBMIT FEEDBACK"),
    ]);
    check(resp.status() === 200, "feedback submit -> 200");
  }

  // 6. mobile: no horizontal page scroll
  const phone = await browser.newContext({ ...devices["iPhone 13"] });
  const m = await phone.newPage();
  for (const path of ["/", "/advisor", "/chat", "/cars", "/car/148", "/compare"]) {
    await m.goto(BASE + path);
    await sleep(1500);
    const over = await m.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(over <= 1, `mobile ${path} has no horizontal scroll`);
  }

  check(pageErrors.length === 0, `no uncaught page errors${pageErrors.length ? ": " + pageErrors.join(" | ") : ""}`);
  await browser.close();
  console.log(failures ? `\n${failures} check(s) failed` : "\nAll checks passed");
  process.exit(failures ? 1 : 0);
})();
