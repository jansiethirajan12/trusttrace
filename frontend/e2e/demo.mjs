/**
 * Clicks through the five-minute demo of docs/demo/README.md, exactly as a presenter would, on the RUNNING system.
 * It stops if a screen no longer says what the script promises, and takes the pictures of the README.
 * Needs the same preparation as walkthrough.mjs:
 *
 *   $env:TT_USER="..."; $env:TT_PASSWORD="..."; node e2e/demo.mjs ../docs/demo/pictures
 */
import assert from "node:assert/strict";
import { mkdirSync } from "node:fs";

const { chromium } = await import(process.env.TT_PLAYWRIGHT ?? "playwright-core");
const folder = process.argv[2] ?? ".";
mkdirSync(folder, { recursive: true });
const browser = await chromium.launch({ channel: process.env.TT_BROWSER ?? "msedge" });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
page.setDefaultTimeout(20_000);

const button = (name) => page.getByRole("button", { name, exact: true });
const sees = async (...texts) => { for (const t of texts) await page.getByText(t).first().waitFor(); };
const toTop = (heading) => page.getByRole("heading", { name: heading }).evaluate((h) => h.scrollIntoView({ block: "start" }));
const main = () => page.getByRole("main").innerText();
const shot = async (name) => { await page.mouse.move(0, 0); await page.waitForTimeout(700); await page.screenshot({ path: `${folder}/${name}.png` }); };

try {
  await page.goto("http://127.0.0.1:3000/");
  await page.getByLabel("Username").fill(process.env.TT_USER);
  await page.getByLabel("Password").fill(process.env.TT_PASSWORD);
  await button("Log in").click();

  // 1. Discover
  await page.locator(".react-flow__node").first().waitFor();
  await shot("0-overview");
  await page.getByRole("searchbox").fill("ledger-sweeper");
  await page.locator(".react-flow__node", { hasText: "ledger-sweeper" }).first().click();
  await sees("Not in the registry. It is known only from the logs.", "nobody");
  await shot("1-discover");
  console.log("pass  1 Discover");

  // 2. Investigate
  await page.getByText("Trace its authority", { exact: true }).click();
  await sees("nobody is accountable", "100%", "approval ends here", "The logs never show this identity using it.");
  await toTop("Authority inflation");
  await shot("2-investigate");
  console.log("pass  2 Investigate");

  // 3. Rehearse
  await page.getByText("Rehearse a breach", { exact: true }).first().click();
  await page.waitForURL("**/rehearsal**");
  await button("Rehearse a breach").click();
  await sees("Simulation. A path means the permissions allow it, not that a vulnerability was confirmed.");
  assert.match(await main(), /20\s+exposure[\s\S]*4\s+routes[\s\S]*customer-ledger[\s\S]*payment-cards[\s\S]*customer-payments[\s\S]*daily-settlement/);
  await toTop("What could be reached");
  await shot("3-rehearse");
  console.log("pass  3 Rehearse");

  // 4. Contain
  await button("Find the smallest safe fix").click();
  await sees("Revoke app:payments-core#admin from agent:reconcile-assistant", "It breaks no work that is documented or visible in the logs.");
  assert.match(await main(), /20 → 5[\s\S]*4 → 1[\s\S]*0\s+pieces of legitimate work/);
  await page.getByRole("checkbox", { name: "Only fixes that help and break nothing" }).uncheck();
  const disable = await page.getByRole("row", { name: /Disable agent:ledger-sweeper/ }).innerText();
  assert.deepEqual(disable.match(/\d+/g), ["0", "2", "0"], `disabling the agent: ${disable}`); // exposure left, work stopped, work slowed
  await toTop("How to contain it");
  await shot("4-contain");
  console.log("pass  4 Contain");

  // 5. Prove
  await button("Record this finding").click();
  await page.getByRole("link", { name: "Open it in the Evidence Room" }).click();
  await sees("What the records and logs show", "Previous hash");
  await button("Download as JSON").waitFor();
  await shot("5-prove");
  console.log("pass  5 Prove");
} catch (e) {
  await page.screenshot({ path: `${folder}/FAILED-demo.png` });
  console.log(`FAIL  ${String(e.message).split("\n").slice(0, 6).join(" | ")}`);
  process.exitCode = 1;
}
await browser.close();
