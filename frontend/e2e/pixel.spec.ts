import { expect, test, type Page } from "@playwright/test";

const pdf = {
  name: "synthetic.pdf",
  mimeType: "application/pdf",
  buffer: Buffer.from("synthetic test bytes"),
};
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready);
});

test("validates metadata, removes and replaces files without transmitting them", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) =>
    requests.push([request.method(), request.url(), request.postData()].join(" ")),
  );
  const input = page.locator("input[type=file]");
  await input.setInputFiles({ ...pdf, name: "sample.doc" });
  const error = page.getByRole("main").getByRole("alert");
  await expect(error).toContainText("Choose a PDF");
  await input.setInputFiles({ ...pdf, buffer: Buffer.alloc(0) });
  await expect(error).toContainText("empty");
  await input.setInputFiles({ ...pdf, buffer: Buffer.alloc(5 * 1024 * 1024 + 1) });
  await expect(error).toContainText("5 MiB");
  await input.setInputFiles({ ...pdf, buffer: Buffer.alloc(5 * 1024 * 1024) });
  await expect(page.getByText(pdf.name)).toBeVisible();
  await button(page, "Remove file").click();
  await expect(page.getByText(pdf.name)).toHaveCount(0);
  await input.setInputFiles(pdf);
  const chooser = page.waitForEvent("filechooser");
  await button(page, "Replace file").click();
  await (await chooser).setFiles({ ...pdf, name: "second.pdf" });
  await expect(page.getByText("second.pdf")).toBeVisible();
  await button(page, "Start simulation").click();
  await button(page, "Skip animation").click();
  await expect(page.getByText(/Synthetic profile and jobs/)).toBeVisible();
  expect(requests.join(" ")).not.toMatch(
    /synthetic\.pdf|second\.pdf|synthetic test bytes|POST|PUT|\/api\//,
  );
  expect(requests.some((entry) => entry.includes("/demo-profile"))).toBeTruthy();
});

test("drag and drop rejects multiple files and accepts one", async ({ page }) => {
  for (const count of [2, 1]) {
    const transfer = await page.evaluateHandle((n) => {
      const data = new DataTransfer();
      for (let i = 0; i < n; i++)
        data.items.add(new File(["sample"], "sample.pdf", { type: "application/pdf" }));
      return data;
    }, count);
    await page.locator(".dropzone").dispatchEvent("drop", { dataTransfer: transfer });
    if (count === 2) await expect(page.getByRole("main").getByRole("alert")).toContainText("just one");
    else await expect(page.getByText("sample.pdf")).toBeVisible();
    await transfer.dispose();
  }
});

test("red, blue and green stages lead to the sample dashboard", async ({ page }) => {
  await button(page, "Explore demo instead").press("Enter");
  for (const stage of ["Upload", "Analyze", "Discover"]) {
    await expect(page.locator('li[aria-current="step"]')).toHaveText(stage);
  }
  await expect(page.locator(".job .tier")).toHaveText([
    "Ready now",
    "Quick upgrade",
    "Stretch role",
    "Review eligibility",
  ]);
});

test("failed sample request offers retry and reduced motion stays static", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/demo-profile", (route) => route.fulfill({ status: 503 }), { times: 1 });
  await button(page, "Explore demo instead").click();
  await expect(button(page, "Retry")).toBeVisible();
  await button(page, "Retry").click();
  await expect(page.locator(".walker .explorer")).toHaveCSS("animation-name", "none");
  await button(page, "Skip animation").click();
  await expect(page.locator(".job")).toHaveCount(4);
});

test("skipping visuals waits for a pending result", async ({ page }) => {
  let complete!: () => void;
  const blocked = new Promise<void>((resolve) => {
    complete = resolve;
  });
  await page.route("**/demo-profile", async (route) => {
    await blocked;
    await route.continue();
  });
  await button(page, "Explore demo instead").click();
  await button(page, "Skip animation").click();
  await expect(page.getByText("Waiting for results…")).toBeDisabled();
  await expect(page.locator(".job")).toHaveCount(0);
  complete();
  await expect(page.locator(".job")).toHaveCount(4);
});

test("skill confirmation, bookmarks, job details, demo application and reset", async ({ page }) => {
  await button(page, "Explore demo instead").click(); await expect(page.locator(".job").first()).toBeVisible({timeout:12000}); await button(page,"Saved").click();
  await button(page, "Explore jobs").click();
  await button(page, "Linux").click();
  await button(page, "I know this").click();
  await expect(button(page, "Linux")).toHaveClass(/known/);
  await button(page, "Save Backend Intern").click();
  await page.getByRole("button", { name: /^Saved/ }).click();
  await expect(page.locator(".job")).toHaveCount(1);
  await button(page, "Details").click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Sample evidence");
  await dialog.getByRole("button", { name: "Apply now" }).click();
  await expect(dialog).toContainText("No application or resume has been sent");
  await page.keyboard.press("Escape");
  await button(page, "Unsave Backend Intern").click();
  await expect(page.getByText("No bookmarks yet")).toBeVisible();
  await button(page, "Profile").click();
  await dialog.getByRole("button", { name: "Change resume" }).click();
  await expect(button(page, "Upload resume")).toBeVisible();
});

test("plans change by role and keep independent task progress", async ({ page }) => {
  await button(page, "Explore demo instead").click(); await expect(page.locator(".job").first()).toBeVisible({timeout:12000});
  await button(page, "View plan").click();
  await expect(page.getByText(/About 4 study days/)).toBeVisible();
  await page.getByLabel("Daily time").selectOption("1");
  await expect(page.getByText(/About 8 study days/)).toBeVisible();
  await page.getByRole("checkbox").first().check();
  await expect(page.getByText(/About 6 study days/)).toBeVisible();
  await page.getByText("Project milestones & deliverable").click();
  await expect(page.getByText(/A Git repository/)).toBeVisible();
  await button(page, "View roadmap").click();
  await expect(page.getByText(/About 18 study days/)).toBeVisible();
  await expect(page.getByText("Containerized campus service")).toBeVisible();
  await page.getByLabel("Target role").selectOption("api");
  await expect(page.getByRole("checkbox").first()).toBeChecked();
  await page.reload();
  await button(page, "Explore demo instead").click(); await expect(page.locator(".job").first()).toBeVisible({timeout:12000});
  await expect(page.getByRole("checkbox").first()).not.toBeChecked();
});

for (const [width, height] of [
  [320, 640],
  [390, 844],
  [768, 1024],
  [1024, 768],
  [1536, 820],
  [1440, 900],
]) {
  test("layout at " + width + " by " + height, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(await overflow()).toBeLessThanOrEqual(0);
    const gap = await page.evaluate(() => {
      const bottom = document.querySelector(".headline")!.getBoundingClientRect().bottom;
      const top = document.querySelector(".upload-box")!.getBoundingClientRect().top;
      return top - bottom;
    });
    expect(gap).toBeGreaterThan(8);
    await button(page, "Explore demo instead").click(); await expect(page.locator(".job").first()).toBeVisible({timeout:12000});
    await expect(page.locator(".job")).toHaveCount(4);
    await button(page, "View roadmap").click();
    expect(await overflow()).toBeLessThanOrEqual(0);
    await expect(page.getByLabel("Target role")).toHaveValue("platform");
  });
}

