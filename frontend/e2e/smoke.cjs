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
  for (const path of ["/", "/cars", "/compare", "/how-it-works", "/feedback"]) {
    const res = await page.goto(BASE + path);
    check(res && res.status() === 200, `GET ${path} -> 200`);
  }

  // 2. chat-first matching: 3 main questions inside the chat (one skipped) -> match cards with track-back
  await page.goto(BASE + "/advisor");
  await page.click("text=ตอบเร็ว 3 ข้อหลัก");
  await page.click(".qcard >> text=8 แสน – 1.2 ล้าน");
  await page.click(".qcard >> text=ต่อไป →");
  await page.click(".qcard >> text=ขับในเมือง");
  await page.click(".qcard >> text=ต่อไป →");
  await page.click(".qcard >> text=ข้าม ⏭");
  await page.waitForSelector(".mcard", { timeout: 20000 });
  check(await page.locator(".mcard .track tr").count() >= 5, "match card shows the user's answers next to the car");
  check(/\d+%/.test(await page.innerText(".mcard .mscore")), "match card shows a match score");
  await page.click(".sw.like");
  await sleep(800);
  check((await page.innerText(".side")).includes("คันที่ถูกใจ"), "❤️ adds the car to the liked list");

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
  for (const path of ["/", "/advisor", "/cars", "/car/148", "/compare"]) {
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
