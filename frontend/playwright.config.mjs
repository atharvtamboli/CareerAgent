import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:"e2e",testMatch:["**/journey.spec.mjs","**/pixel.spec.ts","**/alerts.spec.ts"],timeout:75000,
use:{baseURL:process.env.TEST_ORIGIN || "http://127.0.0.1:3100",channel:process.env.PLAYWRIGHT_CHANNEL},
projects:[{name:"desktop",use:{viewport:{width:1360,height:940}}},{name:"mobile",use:{viewport:{width:360,height:800}}}]});

