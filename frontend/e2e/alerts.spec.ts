import { expect, test } from "@playwright/test";

test("discover fresh listings, referral links and new alerts without a resume", async ({ page }) => {
  const job = { title: "Design intern", company: "Example", location: "Remote", early_career: true,
    skills: [], source: "Ashby", url: "https://jobs.ashbyhq.com/example/1", posted_at: new Date().toISOString() };
  const jobs = [job, { ...job, title: "Undated opening", posted_at: null, url: job.url + "2" }];
  const careers = {Example: ["https://jobs.ashbyhq.com/example"], TCS: ["https://ibegin.tcs.com/iBegin/"]};
  await page.route("**/rest/jobs/directory", route => route.fulfill({json: careers}));
  await page.route("**/rest/jobs/feed", route => route.fulfill({ json: {
    checked_at: new Date().toISOString(), careers, unavailable: [], companies: ["Example"], jobs,
  } }));
  let prefs={};
  await page.route("**/rest/me/watch",route=>{
    if(route.request().method()==="PUT") prefs=route.request().postDataJSON();
    return route.fulfill({json:prefs})
  });
  await page.route("**/rest/me/watch/history",route=>route.fulfill({json:jobs.slice(2)}));
  await page.goto("/");
  await page.getByRole("link", {name:"Job alerts"}).first().click();
  await expect(page.getByRole("heading", {name:job.title})).toBeVisible();
  await page.getByLabel("Find a company").fill("Outside directory");
  await expect(page.getByRole("link", {name: "Search LinkedIn Jobs for Outside directory"}))
    .toHaveAttribute("href", "https://www.linkedin.com/jobs/search/?keywords=Outside+directory");
  await page.getByLabel("Find a company").fill("tcs");
  await expect(page.getByRole("link", {name: "TCS careers 1"})).toHaveAttribute("href", careers.TCS[0]);
  await expect(page.getByText("TCS · Careers page only")).toBeVisible();
  await page.getByLabel("Find a company").fill("example");
  await page.getByRole("checkbox", {name: "Example", exact: true}).check();
  await page.getByRole("button", {name: "Search all companies"}).click();
  await expect(page.getByText("Undated opening")).toHaveCount(0);
  await page.getByLabel("College for alumni search").fill("Example College");
  await expect(page.getByRole("link", {name:"College alumni"})).toHaveAttribute("href", /Example\+College/);
  await page.getByLabel("Check every 30 minutes").check();
  jobs.push({...job, title:"New internship", url:job.url+"3"});
  await page.getByRole("button",{name:"Check now"}).click();
  await page.getByRole("button",{name:"Alert history"}).click();
  await expect(page.getByRole("heading",{name:"New internship"})).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("College for alumni search")).toHaveValue("Example College");
});
