/**
 * Walks through complete investigations on the RUNNING system, as a person would, and takes the screenshots of the audit.
 * It checks what the screens say, that no script fails, and basic accessibility rules (axe-core).
 *
 *   docker compose up -d --build --wait, plus an analyst account and an earlier state (see README)
 *   npm install --no-save playwright-core axe-core        (in the frontend folder; not part of the website)
 *   $env:TT_USER="..."; $env:TT_PASSWORD="..."; node e2e/walkthrough.mjs FOLDER-FOR-SCREENSHOTS
 *
 * It uses Microsoft Edge. For Google Chrome, also set $env:TT_BROWSER="chrome".
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const { chromium } = await import(process.env.TT_PLAYWRIGHT ?? "playwright-core");
const axe = readFileSync(process.env.TT_AXE ?? createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8");
const HOME = "http://127.0.0.1:3000";
const folder = process.argv[2] ?? ".";
const browser = await chromium.launch({ channel: process.env.TT_BROWSER ?? "msedge" });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
const page = await context.newPage();
const problems = [];
page.on("pageerror", (e) => problems.push(`script error on ${page.url()}: ${e.message}`));
page.on("console", (m) => m.type() === "error" && !m.text().includes("status of 4") && problems.push(`console on ${page.url()}: ${m.text()}`));
page.setDefaultTimeout(15_000);

let failed = 0;
async function step(name, action) {
  const started = Date.now();
  try {
    await action();
    console.log(`pass  ${name}  (${Date.now() - started} ms)`);
  } catch (e) {
    failed++;
    console.log(`FAIL  ${name}: ${String(e.message).split("\n")[0]}`);
    await page.screenshot({ path: `${folder}/FAILED-${failed}.png` });
  }
}
const shot = async (name) => { await page.waitForTimeout(500); await page.screenshot({ path: `${folder}/${name}.png` }); };
const rows = (label) => page.getByRole("complementary", { name: label }).getByRole("listitem");

await step("log in, and a wrong password is explained", async () => {
  await page.goto(`${HOME}/investigations`);
  await page.getByLabel("Username").fill(process.env.TT_USER);
  await page.getByLabel("Password").fill("certainly wrong");
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByText("wrong username or password").waitFor();
  await page.getByLabel("Password").fill(process.env.TT_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.waitForURL("**/investigations");
});
await step("the login token cannot be read by scripts", async () => assert.equal(await page.evaluate(() => document.cookie), ""));

await step("Trust Universe: graph, search, inspect a node", async () => {
  await page.goto(HOME);
  await page.locator(".react-flow__node").first().waitFor();
  assert.ok((await page.locator(".react-flow__node").count()) > 80);
  await page.waitForTimeout(1500);
  const [left, right] = await page.evaluate(() => {
    const area = document.querySelector(".react-flow").getBoundingClientRect();
    const items = [...document.querySelectorAll(".react-flow__node")].map((n) => n.getBoundingClientRect());
    return [Math.min(...items.map((r) => r.left)) - area.left, area.right - Math.max(...items.map((r) => r.right))];
  });
  assert.ok(left > 8 && right > 8, `P1-032: the map is cut off, margins ${left} and ${right}`);
  await shot("01-trust-universe");
  await page.getByRole("searchbox").fill("ledger-sweeper");
  await page.locator(".react-flow__node", { hasText: "ledger-sweeper" }).first().click();
  await page.getByText("Not in the registry. It is known only from the logs.").waitFor();
  await shot("02-inspect-a-node");
});
await step("Trust Universe: filter relationships", async () => {
  await page.goto(HOME);
  await page.locator(".react-flow__edge").first().waitFor({ state: "attached" });
  const all = await page.locator(".react-flow__edge").count();
  await page.getByText("Relationships", { exact: true }).click();
  await page.getByRole("checkbox", { name: "has access" }).uncheck();
  await page.waitForTimeout(400);
  const fewer = await page.locator(".react-flow__edge").count();
  assert.ok(fewer > 0 && fewer < all, `${all} then ${fewer}`);
  await shot("03-filter-relationships");
});
await step("Trust Universe: hypothetical connections only on request", async () => {
  await page.goto(HOME);
  await page.locator(".react-flow__edge").first().waitFor({ state: "attached" });
  const all = await page.locator(".react-flow__edge").count();
  await page.getByRole("checkbox", { name: "planned" }).check();
  await page.waitForFunction((n) => document.querySelectorAll(".react-flow__edge").length > n, all);
});
await step("Trust Universe: an earlier date and what is new since", async () => {
  await page.goto(HOME);
  await page.getByLabel("Mark what is new since").fill("2026-09-01");
  await page.getByText(/^Changes from 1 Sept? 2026/).waitFor();
  await shot("04-history");
});
await step("Investigations: filter, open, evidence", async () => {
  await page.goto(`${HOME}/investigations`);
  await page.getByText("31 problems").waitFor();
  await page.getByLabel("Rule").selectOption("circular-trust");
  assert.equal(await rows("Problems").count(), 1);
  await rows("Problems").first().getByRole("button").click();
  await page.getByRole("heading", { name: "Evidence, oldest first" }).waitFor();
  await shot("05-investigation-circular-trust");
  await page.goto(`${HOME}/investigations?identity=agent%3Aquery-runner`);
  await page.getByLabel("Rule").selectOption("credential-misuse");
  await rows("Problems").first().getByRole("button").click();
  await page.getByRole("button", { name: /^Open evidence/ }).nth(1).click();
  await page.getByRole("dialog").waitFor();
  await shot("06-evidence-record");
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "detached" });
});
await step("Authority DNA: route, origin, inflation, attenuation, copies", async () => {
  await page.goto(`${HOME}/authority?identity=agent%3Aledger-sweeper`);
  await page.getByText("approval ends here").waitFor();
  await page.getByText("excessive", { exact: true }).waitFor();
  await shot("07-authority-dna");
  await page.getByRole("heading", { name: /^Where / }).evaluate((h) => h.scrollIntoView({ block: "start" }));
  await shot("08-authority-lineage");
  await page.goto(`${HOME}/authority?identity=agent%3Aconcierge`);
  await page.getByText("not in the inventory").waitFor();
  await page.getByRole("heading", { name: "Running copies" }).scrollIntoViewIfNeeded();
  await shot("09-running-copies");
});
await step("record a finding and export it as PDF and JSON", async () => {
  await page.goto(`${HOME}/investigations?identity=agent%3Aledger-sweeper`);
  await rows("Problems").first().getByRole("button").click();
  await page.getByRole("button", { name: "Record this finding" }).click();
  await page.getByRole("link", { name: "Open it in the Evidence Room" }).click();
  for (const kind of ["PDF", "JSON"]) {
    const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: `Download as ${kind}` }).click()]);
    await file.saveAs(`${process.env.TT_DOWNLOADS ?? folder}/package.${kind.toLowerCase()}`);
  }
  await shot("10-recorded-finding");
});
await step("Evidence Room: ledger and source records are checked", async () => {
  await page.goto(`${HOME}/evidence`);
  await page.getByText(/Intact:/).waitFor();
  await page.getByText("matches its hash").first().waitFor();
  await shot("11-integrity");
});
await step("Snapshot Comparison", async () => {
  await page.goto(`${HOME}/snapshots`);
  await page.getByRole("heading", { name: "The company as a whole" }).waitFor();
  await shot("12-snapshot-comparison");
});
await step("Trust Drift: a problem that was solved stays in the history", async () => {
  await page.goto(`${HOME}/drift?identity=ci%3Aweb-release`);
  await page.getByText(/solved on 17 Sept? 2026/).waitFor();
  await shot("14-drift-solved");
});
await step("Trust Debt: history, first steps, combinations, solved ones", async () => {
  await page.goto(`${HOME}/debt`);
  await page.getByRole("img", { name: /^Weekly trust debt/ }).waitFor();
  await page.getByRole("heading", { name: "Harmless one by one, serious together" }).waitFor();
  await shot("15-trust-debt");
  await page.getByRole("heading", { name: "Already solved" }).scrollIntoViewIfNeeded();
  await shot("16-trust-debt-solved");
});
await step("Breach Rehearsal: reach, routes, points to close, smallest fix", async () => {
  await page.goto(`${HOME}/rehearsal?identity=agent%3Aledger-sweeper`);
  await page.getByRole("button", { name: "Rehearse a breach" }).click();
  await page.getByText("Simulation. A path means").waitFor();
  await shot("17-rehearsal");
  await page.getByRole("heading", { name: "Where every route must pass" }).evaluate((h) => h.scrollIntoView({ block: "start" }));
  await shot("18-points-to-close");
  await page.getByRole("button", { name: "Find the smallest safe fix" }).click();
  await page.getByText("Recommended", { exact: true }).waitFor();
  await page.getByText("It breaks no work that is documented or visible in the logs.").waitFor();
  await page.getByRole("heading", { name: "How to contain it" }).evaluate((h) => h.scrollIntoView({ block: "start" }));
  await shot("19-containment");
});
await step("Breach Rehearsal: only a stolen credential, and fewer tricks", async () => {
  await page.goto(`${HOME}/rehearsal?identity=agent%3Aledger-sweeper`);
  await page.getByLabel("What does the attacker have?").selectOption("cred:ledger-sweeper");
  await page.getByRole("button", { name: "Rehearse a breach" }).click();
  await page.getByText("was stolen.").waitFor();
  await page.getByRole("button", { name: "Find the smallest safe fix" }).click();
  await page.getByText("Recommended", { exact: true }).waitFor();
  assert.equal(await page.getByText("Rotate cred:ledger-sweeper").first().isVisible(), true);
  await page.getByText("What can the attacker do?").click();
  await page.getByRole("checkbox", { name: /^runtime takeover/ }).uncheck();
  await page.getByText("still shows the earlier assumptions").waitFor();
  await shot("20-stolen-credential");
  await page.getByRole("button", { name: "Rehearse again" }).click();
  await page.getByText("the attacker cannot use: runtime takeover").waitFor();
});
await step("Change Lab: harmless alone, dangerous together", async () => {
  await page.goto(`${HOME}/changes?project=together`);
  await page.getByRole("button", { name: "Assess them together" }).click();
  await page.getByText("could newly reach").waitFor();
  await page.getByText(/^It takes .* and .*\. Leaving out any one of them avoids it/).waitFor();
  await shot("21-projects-together");
  await page.getByRole("checkbox", { name: /Pay slip messages|pay/i }).first().uncheck();
  await page.getByText("still shows your earlier choice").waitFor();
  await page.getByRole("button", { name: "Assess them together" }).click();
  await page.getByText("Nothing. Together these projects").waitFor();
});
await step("Change Lab: a stored project, its gates and a safer version", async () => {
  await page.goto(`${HOME}/changes?project=prj-refund-agent`);
  await page.getByRole("heading", { name: /safer/i }).first().waitFor();
  await shot("22-project-gates");
});
await step("Evidence Room: business impact", async () => {
  await page.goto(`${HOME}/evidence?entry=1`);
  await page.getByText("Services it could disrupt").waitFor();
  await page.getByRole("heading", { name: "What the rehearsal showed" }).evaluate((h) => h.scrollIntoView({ block: "start" }));
  await shot("23-business-impact");
});
await step("Research Assistant: weigh the fixes", async () => {
  await page.goto(`${HOME}/assistant?identity=agent%3Aledger-sweeper`);
  await page.getByLabel("What do you need?").selectOption({ label: "Weigh the fixes against each other" });
  await page.getByRole("button", { name: "Write it" }).click();
  await page.getByText(/exposure/i).first().waitFor();
  await shot("24-trade-offs");
});
await step("Research Lab: run an experiment and download its report", async () => {
  await page.goto(`${HOME}/research`);
  await page.getByRole("heading", { name: "Run your own experiment" }).waitFor();
  await page.getByLabel(/How many companies/).fill("1");
  for (const [name, percent] of [[/Missing log lines/, "15"], [/Missing trace ids/, "30"], [/Missing approvals/, "5"]]) await page.getByLabel(name).fill(percent);
  const before = await page.getByRole("button", { name: /^\d+\. / }).count();
  await page.getByRole("button", { name: "Run it" }).click();
  await page.getByText(/^Measuring: /).waitFor();
  await page.waitForFunction((n) => [...document.querySelectorAll("button")].filter((b) => /^\d+\. /.test(b.textContent)).length > n, before, { timeout: 90_000 });
  await page.getByRole("button", { name: /^\d+\. / }).first().click();
  await page.getByText("Every value equals the published one").waitFor();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download the report" }).click()]);
  await file.saveAs(`${process.env.TT_DOWNLOADS ?? folder}/experiment.md`);
  await page.getByRole("heading", { name: "Run your own experiment" }).evaluate((h) => h.scrollIntoView({ block: "start" }));
  await shot("25-own-experiment");
});
await step("Enterprise Register: open questions, and a route to a business service", async () => {
  await page.goto(`${HOME}/register`);
  await page.getByRole("heading", { name: /^\d+ open questions$/ }).waitFor();
  await page.getByText("Halden Bank (fictional)").waitFor();
  await shot("26-register");
  await page.getByRole("button", { name: "Direct database access for administrators" }).last().click();
  await page.getByText("The permission ended after 2026-11-15").first().waitFor();
  await page.goto(`${HOME}/register?record=agent%3Acustomer-assist`);
  await page.getByRole("main").locator("button[aria-expanded]", { hasText: /^Customer payments$/ }).click();
  const route = page.getByRole("region", { name: "Route to Customer payments" });
  await route.getByText("Payments Hub supports Customer payments").waitFor();
  await route.evaluate((r) => r.scrollIntoView({ block: "center" }));
  await shot("27-register-route");
});
await step("Enterprise Register: register, connect, name an owner, change", async () => {
  const id = `risk:walk-${Date.now()}`;
  await page.goto(`${HOME}/register`);
  await page.getByRole("combobox", { name: "Kind", exact: true }).selectOption("risk");
  await page.getByLabel(/^Id, starting with/).fill(id);
  await page.getByLabel("Name", { exact: true }).fill("Walkthrough risk");
  const form = page.locator("form");
  for (const field of await form.locator("select:required").all()) await field.selectOption({ index: 1 });
  for (const field of await form.locator("input:required").all()) if (!(await field.inputValue())) await field.fill("Written by the walkthrough");
  await page.getByRole("button", { name: "Register risk" }).click();
  await page.getByRole("heading", { level: 1, name: "Walkthrough risk" }).waitFor();
  await page.getByRole("heading", { name: "3 open questions" }).waitFor();
  await page.getByRole("button", { name: "Connect it" }).click();
  await page.getByLabel("Connection").selectOption({ label: "Walkthrough risk would affect … (application)" });
  await page.getByLabel("Which application?").selectOption({ label: "Core Ledger" });
  await page.getByLabel(/^Why\?/).fill("to see whether it works");
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  await page.getByText("Walkthrough risk would affect Core Ledger").first().waitFor();
  await page.getByRole("button", { name: "Name an owner" }).click();
  await page.getByLabel("New owner").selectOption({ label: "Elin Sandvik" });
  await page.getByLabel(/^Why\?/).fill("responsible for risks");
  await page.getByRole("button", { name: "Name this owner" }).click();
  await page.getByText(/^Elin Sandvik, since .*No approval on record/).waitFor();
  await page.getByRole("heading", { name: "1 open question", exact: true }).waitFor(); // it still has no control
  await page.getByRole("button", { name: "Edit the text" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Walkthrough risk, renamed");
  await page.getByLabel(/^Why\?/).fill("clearer");
  await page.getByRole("button", { name: "Save the change" }).click();
  await page.getByRole("heading", { level: 1, name: "Walkthrough risk, renamed" }).waitFor();
  await page.getByText("name: Walkthrough risk → Walkthrough risk, renamed").waitFor();
  await shot("28-register-history");
});
await step("Access Governance: two approvals, and nobody decides for themselves", async () => {
  await page.goto(`${HOME}/access`);
  await page.getByRole("heading", { name: "10 things do not fit" }).waitFor();
  await shot("29-access");
  const decide = async (person, answer) => {
    await page.getByLabel("You act as").selectOption({ label: person });
    await page.getByRole("button", { name: "Approve: Administer the Payments Hub for Henrik Solberg" }).click();
    await page.getByLabel(/^Why\?/).fill("needed for the go-live");
    await page.getByRole("button", { name: "Approve this step" }).click();
    await page.getByText(answer).first().waitFor();
  };
  await decide("Henrik Solberg, Technology Operations", "nobody decides on their own access or their own request");
  await page.getByRole("button", { name: "Approve: Administer the Payments Hub for Henrik Solberg" }).click(); // closes the form again
  await decide("Katya Moreno, Payments", "Katya Moreno approved on 1 Dec 2026");
  await page.getByRole("heading", { name: "Requests waiting for a decision" }).waitFor();
  await page.getByLabel("You act as").selectOption({ label: "Jonas Feld, Information Security" });
  await page.getByRole("button", { name: "Approve: Administer the Payments Hub for Henrik Solberg" }).click();
  await page.getByLabel(/^Why\?/).fill("limited until 14 December");
  await page.getByRole("button", { name: "Approve this step" }).click();
  await page.getByRole("button", { name: "Approve: Administer the Payments Hub for Henrik Solberg" }).waitFor({ state: "detached" });
});
await step("Access Governance: an agent that received both halves of a payment", async () => {
  await page.goto(`${HOME}/access?who=agent%3Acustomer-assist`);
  await page.getByRole("group", { name: "Route of: Release a payment" }).getByText("Katya Moreno").waitFor();
  await page.getByText("Create a payment and Release a payment are in one hand").waitFor();
  await shot("30-access-agent");
});
await step("Technology Risk: the list, a finding that a risk covers, and why a risk got its rating", async () => {
  await page.goto(`${HOME}/risk`); // the register step above added a risk, and nobody has rated it
  await page.getByRole("heading", { name: "9 things do not fit" }).waitFor();
  await page.locator("li", { hasText: "Customer Assist agent:" }).getByRole("button", { name: "AI agent can do more than it needs" }).waitFor();
  await shot("32-risk");
  await page.getByRole("region", { name: "All risks" }).getByRole("button", { name: "Privileged access is misused" }).click();
  await page.getByText("Two people release a payment change works as intended. It is preventive, so it lowers the likelihood by 2.").waitFor();
  await page.getByRole("heading", { name: "How big it is" }).evaluate((h) => h.scrollIntoView());
  await shot("33-risk-rating");
  await page.goto(`${HOME}/risk?risk=risk%3Amessaging-outage`);
  await page.getByText("Nobody accepts it any more, and it is as big as before.").waitFor();
});
await step("Access Governance: moving from Payments to Technology Operations", async () => {
  await page.goto(`${HOME}/access?who=human%3Apriya-nair`);
  await page.getByLabel("What changes for Priya Nair?").selectOption({ label: "New job: Platform operations, Technology Operations" });
  await page.getByRole("heading", { name: "Ends at once" }).waitFor();
  await page.getByText("Customer Assist agent can create a payment only through Priya Nair").waitFor();
  await page.getByLabel("You act as").selectOption({ label: "Katya Moreno, Payments" });
  await page.getByRole("heading", { name: "What it means" }).evaluate((h) => h.scrollIntoView());
  await shot("31-access-move");
  const form = page.locator("form", { has: page.getByRole("button", { name: "Carry out this plan" }) });
  await form.getByLabel(/^Why\?/).fill("new job from today");
  await form.getByRole("button").click();
  await page.getByText("Nothing.", { exact: true }).waitFor(); // no access until the new role is approved
  await page.getByLabel("You act as").selectOption({ label: "Henrik Solberg, Technology Operations" });
  await page.getByRole("button", { name: "Approve: Platform operations for Priya Nair" }).click();
  const approval = page.locator("form", { has: page.getByRole("button", { name: "Approve this step" }) });
  await approval.getByLabel(/^Why\?/).fill("belongs to the team now");
  await approval.getByRole("button").click();
  await page.getByText("Check out a password for approved work").first().waitFor();
  await page.goto(`${HOME}/access?who=agent%3Acustomer-assist`);
  await page.getByRole("group", { name: "Route of: Release a payment" }).waitFor();
  assert.equal(await page.getByRole("group", { name: "Route of: Create a payment" }).count(), 0); // gone together with Priya's access
});
await step("Technology Risk: from a plan to a risk that is shown to be smaller", async () => {
  const AGENT = `${HOME}/risk?risk=risk%3Aagent-excess-access`;
  const as = (person) => page.getByLabel("You act as").selectOption({ label: person });
  const send = async (button, why) => {
    const form = page.locator("form", { has: page.getByRole("button", { name: button, exact: true }) });
    if (why) await form.getByLabel(/^Why\?/).fill(why);
    await form.getByRole("button", { name: button, exact: true }).click();
  };
  await page.goto(AGENT);
  await as("Tobias Renner, Change Delivery");
  await page.getByRole("button", { name: "Propose what to do" }).click();
  await page.getByLabel("What is the idea, and why should it help?").fill("The agent needs no right to release payments");
  await page.getByLabel("What", { exact: true }).fill("Take back the right to release payments");
  await page.locator("label", { hasText: /^Who/ }).locator("select").selectOption({ label: "Sofia Lind" });
  await page.getByLabel("Until", { exact: true }).fill("2026-12-10");
  await send("Propose this");
  await page.getByRole("button", { name: "Agree to: the proposal" }).click();
  await send("Agree to it", "my own idea"); // refused: nobody agrees to their own proposal
  await page.getByText("Tobias Renner may not decide to reduce").waitFor();
  await as("Sofia Lind, Customer Service");
  await send("Agree to it", "it is not needed for the test");
  await page.getByText("It will be reduced").waitFor();
  await page.goto(`${HOME}/access?who=agent%3Acustomer-assist`);
  await as("Sofia Lind, Customer Service");
  await page.getByRole("button", { name: "Take back: Release a payment" }).click();
  await send("Take this back today", "not needed for the test");
  await page.getByRole("group", { name: "Route of: Release a payment" }).waitFor({ state: "detached" });
  await page.goto(AGENT);
  await as("Sofia Lind, Customer Service");
  await page.getByRole("button", { name: "Done: Take back the right to release payments" }).click();
  await send("Say that it is done", "taken back today");
  await page.getByText("All actions are done, and it has not been rated again since.").waitFor(); // the work alone proves nothing
  assert.ok(await page.getByRole("button", { name: "Close it" }).isDisabled());
  await as("Jonas Feld, Information Security");
  await page.getByRole("button", { name: "Assess it again" }).click();
  await page.locator("label", { hasText: /^Likelihood/ }).locator("select").selectOption("2");
  await page.getByLabel("Why this likelihood?").fill("It can no longer pay out anything");
  await page.getByLabel("Why this impact?").fill("Contact data is still within its reach");
  await page.getByText("So it stays moderate.").waitFor(); // calculated by the server before anything is stored
  await page.getByText("What the method makes of it").evaluate((h) => h.scrollIntoView({ block: "center" }));
  await shot("34-risk-assess");
  await send("Hand in this assessment");
  await page.getByRole("button", { name: "Confirm: the new rating" }).click();
  await as("Amara Diallo, Technology Risk");
  await send("Confirm it", "the right is gone, as the access records show");
  await page.getByRole("button", { name: "Confirm: the new rating" }).waitFor({ state: "detached" });
  await page.getByRole("button", { name: "Close it" }).click();
  await send("Close this risk", "shown to be within the limit");
  await page.getByText("risk closed").waitFor();
  await shot("35-risk-closed");
});
await step("Technology Risk: a finding becomes a new risk", async () => {
  await page.goto(`${HOME}/risk`);
  await page.getByLabel("You act as").selectOption({ label: "Jonas Feld, Information Security" });
  await page.getByRole("button", { name: /^Register a risk from: Nora Aziz/ }).first().click();
  await page.getByLabel("Name", { exact: true }).fill("Access of people who left");
  await page.getByLabel(/^Id, starting with risk:/).fill("risk:access-after-leaving");
  await page.getByLabel("This could happen").fill("Somebody uses the old access");
  await page.getByLabel("Which would mean").fill("Reports leave the bank");
  await page.getByLabel("Who answers for it?").selectOption({ label: "Henrik Solberg" });
  await page.getByLabel(/^Why\?/).fill("found in Access Governance");
  await page.getByRole("button", { name: "Register this risk" }).click();
  await page.getByRole("heading", { level: 1, name: "Access of people who left" }).waitFor();
  await page.getByText("It has no rating.").waitFor();
});
await step("Control Assurance: two separate answers, and incomplete evidence is not a failure", async () => {
  await page.goto(`${HOME}/controls`);
  await page.getByRole("heading", { name: "9 things do not fit" }).waitFor();
  await shot("36-controls");
  await page.getByRole("region", { name: "All controls" }).getByRole("button", { name: "Privileged access review" }).click();
  await page.getByRole("group", { name: "Operation" }).getByText("Not concluded: the evidence is incomplete").waitFor();
  await page.getByText("That does not mean that it fails").waitFor();
  await shot("37-control-incomplete");
});
await step("Control Assurance: from the missing part to a control that may lower a risk", async () => {
  const as = (person) => page.getByLabel("You act as").selectOption({ label: person });
  const choose = (label, value) => page.locator("label", { hasText: label }).locator("select").selectOption(value);
  const send = async (button, why) => {
    const form = page.locator("form", { has: page.getByRole("button", { name: button, exact: true }) });
    if (why) await form.getByLabel(/^Why\?/).fill(why);
    await form.getByRole("button", { name: button, exact: true }).click();
  };
  await page.goto(`${HOME}/controls?control=control%3Aprivileged-access-review`);
  await as("Jonas Feld, Information Security");
  await page.getByRole("button", { name: "Hand in: Access review Q3 2026" }).click();
  await page.getByLabel("What does it contain?").fill("All 22 accounts, with a decision for each");
  const sheet = { name: "review.csv", mimeType: "text/csv", buffer: Buffer.from("account;decision\n".repeat(20_000)) }; // 340 kB, so the whole way is tried
  await page.getByLabel(/^A file/).setInputFiles({ ...sheet, buffer: Buffer.from("MZ\0") });
  await send("Hand it in");
  await page.getByText("a csv file must be plain text").waitFor(); // the name says csv, the content does not
  await page.getByLabel(/^A file/).setInputFiles(sheet);
  await send("Hand it in");
  await page.getByText("Can be reviewed by Amara Diallo.").waitFor();
  const [saved] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "review.csv" }).click()]);
  assert.equal(saved.suggestedFilename(), "review.csv");
  await page.getByRole("button", { name: "Decide: Access review Q3 2026" }).click();
  await choose("What do you decide?", "accepted");
  await page.getByLabel("It counts until").fill("2027-03-31");
  await send("Decide this", "my own work"); // refused: Jonas handed it in
  await page.getByText("may not decide on this evidence").waitFor();
  await as("Amara Diallo, Technology Risk");
  await send("Decide this", "complete");
  await page.getByText("Counts until 31 Mar 2027").waitFor();
  await page.getByRole("group", { name: "Operation" }).getByText("Not concluded: the evidence is incomplete").waitFor(); // the old test still says so
  await as("Tobias Renner, Change Delivery");
  await page.getByRole("button", { name: "Test the operation" }).click();
  await choose("How did you test it?", "inspection");
  await page.getByLabel("What exactly did you do?").fill("Compared the account list with the review");
  await page.getByLabel("What did you find?").fill("Every account has a signed decision");
  for (const [label, value] of [["Period from", "2026-07-01"], ["Period to", "2026-09-30"], ["How many cases were there?", "22"], ["Looked at, as intended", "22"]])
    await page.getByLabel(label).fill(value);
  await page.getByLabel(/^Access review Q3 2026/).check();
  await page.locator("[aria-live=polite]").getByText("Works as intended").waitFor(); // calculated by the server before anything is stored
  await page.getByText("What this test would say").evaluate((h) => h.scrollIntoView({ block: "center" }));
  await shot("38-control-test");
  await send("Hand in this test");
  await page.getByRole("button", { name: "Confirm: the test of the operation" }).click();
  await as("Amara Diallo, Technology Risk");
  await send("Confirm it", "counted again");
  await page.getByText("Both are shown, so a risk may be rated lower because of it.").waitFor();
  await shot("39-control-shown");
});
await step("Control Assurance: a shown failure becomes an issue that saying so does not close", async () => {
  const send = async (button, why) => {
    const form = page.locator("form", { has: page.getByRole("button", { name: button, exact: true }) });
    await form.getByLabel(/^Why\?/).fill(why);
    await form.getByRole("button", { name: button, exact: true }).click();
  };
  await page.goto(`${HOME}/controls?control=control%3Astatement-proofreading`);
  await page.getByLabel("You act as").selectOption({ label: "Amara Diallo, Technology Risk" });
  await page.getByRole("button", { name: /^Raise an issue/ }).click();
  await page.getByLabel("Short name").fill("Statements sent before the check");
  await page.locator("label", { hasText: "How serious is it?" }).locator("select").selectOption("medium");
  await page.locator("label", { hasText: "Who puts it right?" }).locator("select").selectOption({ label: "Sofia Lind" });
  await page.getByLabel("Until when?").fill("2026-12-20");
  await send("Raise this issue", "found by the test");
  await page.getByRole("button", { name: "Say that it was put right: Statements sent before the check" }).click();
  await page.getByLabel("You act as").selectOption({ label: "Sofia Lind, Customer Service" });
  await send("Put right", "Printing now waits for the signature");
  await page.getByText("has not been tested since it was put right").first().waitFor();
  assert.equal(await page.getByRole("button", { name: /^Close it/ }).count(), 0);
  await shot("40-control-issue");
});
await step("every screen opens, and unknown names are explained", async () => {
  for (const path of ["drift", "debt", "rehearsal", "assistant", "changes", "research"]) {
    await page.goto(`${HOME}/${path}?identity=agent%3Aledger-sweeper`);
    await page.getByRole("heading", { level: 1 }).waitFor();
  }
  await page.goto(`${HOME}/authority?identity=agent%3Anobody`);
  await page.getByRole("alert").filter({ hasText: "no identity called" }).first().waitFor();
  await page.goto(`${HOME}/register?record=app%3Anothing`);
  await page.getByRole("alert").first().waitFor();
  await page.goto(`${HOME}/investigations?problem=D-nothing`);
  await page.getByRole("alert").filter({ hasText: "no problem with the id" }).waitFor();
});
await step("a phone-sized window has no sideways scrolling", async () => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of ["", "investigations", "authority?identity=agent%3Aledger-sweeper", "evidence", "debt",
    "drift?identity=ci%3Aweb-release", "rehearsal?identity=agent%3Aledger-sweeper", "changes?project=together", "changes?project=prj-refund-agent",
    "evidence?entry=1", "assistant", "research", "register", "register?record=app%3Acore-ledger",
    "access", "access?who=human%3Ahenrik-solberg", "risk", "risk?risk=risk%3Aprivileged-misuse", "controls", "controls?control=control%3Aprivileged-access-review"]) {
    await page.goto(`${HOME}/${path}`);
    await page.getByRole("heading", { level: 1 }).waitFor({ state: "attached" });
    await page.waitForTimeout(600);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(extra <= 1, `/${path} is ${extra} px too wide`);
  }
  await page.goto(`${HOME}/investigations`);
  await page.getByText("31 problems").waitFor();
  await shot("13-phone");
  await page.setViewportSize({ width: 1440, height: 900 });
});
await step("accessibility rules (axe-core, WCAG 2 A and AA)", async () => {
  const found = [];
  for (const path of ["", "investigations", "investigations?identity=agent%3Aledger-sweeper", "authority?identity=agent%3Aledger-sweeper", "evidence", "snapshots", "debt",
    "drift?identity=ci%3Aweb-release", "rehearsal?identity=agent%3Aledger-sweeper", "changes?project=prj-refund-agent", "changes?project=own",
    "changes?project=together", "evidence?entry=1", "assistant", "research", "register", "register?record=agent%3Acustomer-assist",
    "access", "access?who=agent%3Acustomer-assist", "access?who=human%3Akatya-moreno",
    "risk", "risk?risk=risk%3Aprivileged-misuse", "risk?risk=risk%3Acustomer-data-disclosure",
    "controls", "controls?control=control%3Afour-eyes-release", "controls?control=control%3Aagent-tool-limits", "controls?control=control%3Aconversation-sampling"]) {
    await page.goto(`${HOME}/${path}`);
    await page.getByRole("heading", { level: 1 }).waitFor({ state: "attached" });
    await page.waitForTimeout(1200);
    if (path.endsWith("together")) {
      await page.getByRole("button", { name: "Assess them together" }).click();
      await page.getByText("could newly reach").waitFor();
    }
    if (path.startsWith("rehearsal")) { // the interesting part appears only after the buttons were pressed
      await page.getByRole("button", { name: "Rehearse a breach" }).click();
      await page.getByRole("button", { name: "Find the smallest safe fix" }).click();
      await page.getByText("Recommended", { exact: true }).waitFor();
    }
    if (path.includes("katya")) {
      await page.getByLabel("What changes for Katya Moreno?").selectOption("leaving");
      await page.getByRole("heading", { name: "Needs a new owner" }).waitFor();
    }
    if (path.startsWith("risk?")) {
      await page.getByLabel("You act as").selectOption({ label: "Jonas Feld, Information Security" });
      await page.getByRole("button", { name: path.includes("misuse") ? "Assess it again" : "Propose what to do" }).click();
      await page.waitForTimeout(800); // the preview comes from the server
    }
    if (path.startsWith("controls?")) {
      await page.getByLabel("You act as").selectOption({ label: "Tobias Renner, Change Delivery" });
      await page.getByRole("button", { name: path.includes("four-eyes") ? "Test the operation" : path.includes("limits") ? "Test the design" : /^Decide:/ }).click();
    }
    if (path.startsWith("register?")) for (const name of [/^Customer support$/, /^Connect it$/]) await page.locator("button[aria-expanded]", { hasText: name }).click();
    await page.evaluate(axe);
    const result = await page.evaluate(() => window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] }));
    found.push(...result.violations.map((v) => `/${path}: ${v.id} (${v.impact}, ${v.nodes.length}x) ${v.nodes[0].html.slice(0, 120)}`));
  }
  assert.deepEqual(found, [], found.join(" | "));
});
await step("no script failed on the way", async () => assert.deepEqual(problems, [], problems.join(" | ")));

await browser.close();
console.log(failed ? `${failed} steps failed` : "all steps passed");
process.exit(failed ? 1 : 0);
