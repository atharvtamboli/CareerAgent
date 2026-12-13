import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { randomUUID } from "node:crypto";

test("search, register, confirm evidence and see matches", async ({
  page,
}, info) => {
  async function check(name) {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: info.outputPath(name + ".png") });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect
      .soft(
        violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
        name,
      )
      .toEqual([]);
  }
  await page.goto("/");
  await expect(page.locator(".opening").first()).toBeVisible();
  await check("home");
  await page.locator("#q").fill("Engineer");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.locator(".opening h3").first()).toContainText("Engineer");
  await page.goto("/account");
  await check("account");
  await page.locator("#email").fill(randomUUID() + "@example.test");
  await page.locator("#password").fill(randomUUID());
  await page.locator("button[value=register]").click();
  await page.waitForURL(/\/(home|profile|openings)/);
  await page.goto("/profile");
  await page
    .locator("#cv")
    .setInputFiles({
      name: "cv.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Education\nGraduation: 2028\nSkills\nPython"),
    });
  await page.locator("button[value=upload]").click();
  await expect(page.locator("body")).toContainText("Python");
  await page.locator("#field-name").fill("Sample Student");
  await page.locator("#field-roles").fill("Software Engineer Intern");
  await page.locator("#field-year").fill("2028");
  await page.locator("#field-skills").fill("Python");
  await page.locator("button[value=save]").click();
  await page.waitForLoadState("domcontentloaded");
  await page.goto("/matches");
  await expect(page.locator("main h2").first()).toContainText("Engineer", {
    timeout: 15000,
  });
  await check("matches");
});

test("PostgreSQL profile, kit and deletion", async ({ page }, info) => {
  const password = randomUUID();
  await page.goto("/studio/account");
  await page
    .getByLabel("Email", { exact: true })
    .fill(randomUUID() + "@example.test");
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/studio/profile");
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "sample.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Education\nGraduation: 2028\nSkills\nPython"),
    });
  await page.getByLabel("Extract this document").check();
  await page.getByRole("button", { name: "Read résumé" }).click();
  await expect(page.locator("[name=skills]")).toHaveValue("Python", {
    timeout: 15000,
  });
  await page.locator("[name=name]").fill("Studio Student");
  await page.locator("[name=roles]").fill("Software Engineer Intern");
  await page.getByLabel("I confirm these details").check();
  await page.getByRole("button", { name: "Confirm profile" }).click();
  await page.waitForURL("**/studio/matches");
  await page
    .getByRole("link", { name: "Software Engineer Intern" })
    .first()
    .click();
  await page.getByRole("button", { name: "Prepare application" }).click();
  await page.waitForURL("**/studio/kit/*");
  await page.getByLabel("I reviewed this version").check();
  await page.getByRole("button", { name: "Save version" }).click();
  const doc = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download DOCX" }).first().click();
  expect(await (await doc).failure()).toBeNull();
  await page.screenshot({ path: info.outputPath("kit.png") });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect
    .soft(scan.violations.map((v) => [v.id, v.nodes.map((n) => n.target)]))
    .toEqual([]);
  await page.goto("/studio/privacy");
  await page.getByLabel("Confirm password").fill(password);
  await page.getByLabel("To delete").fill("DELETE");
  await page
    .getByRole("button", { name: "Delete account permanently" })
    .click();
  await page.waitForURL("**/studio/account");
});
