import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {randomUUID} from 'node:crypto';

test('search, register, confirm evidence and see matches',async({page},info)=>{
  async function check(name) {
    await page.evaluate(()=>document.fonts.ready);
    await page.screenshot({path:info.outputPath(name+'.png')});
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    const {violations}=await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa"]).analyze();
    expect.soft(violations.map(v=>[v.id,v.nodes.map(n=>n.target)]),name).toEqual([]);
  }
  await page.goto('/');
  await expect(page.locator(".opening").first()).toBeVisible();
  await check('home');
  await page.locator('#q').fill("Engineer");
  await page.getByRole('button',{name:'Search'}).click();
  await expect(page.locator('.opening h3').first()).toContainText('Engineer');
  await page.goto('/account');
  await check('account');
  await page.locator('#email').fill(randomUUID()+'@example.test');
  await page.locator('#password').fill(randomUUID());
  await page.locator('button[value=register]').click();
  await page.waitForURL(/\/(home|profile|openings)/);
  await page.goto('/profile');
  await page.locator('#cv').setInputFiles({name:"cv.txt",mimeType:"text/plain",buffer:Buffer.from("Education\nGraduation: 2028\nSkills\nPython")});
  await page.locator('button[value=upload]').click();
  await expect(page.locator('body')).toContainText("Python");
  await page.locator('#field-name').fill('Sample Student');
  await page.locator('#field-roles').fill('Software Engineer Intern');
  await page.locator('#field-year').fill('2028');
  await page.locator('#field-skills').fill('Python');
  await page.locator('button[value=save]').click();
  await page.waitForLoadState('domcontentloaded');
  await page.goto('/matches');
  await expect(page.locator('main h2').first()).toContainText("Engineer",{timeout:15000});
  await check("matches");
});
