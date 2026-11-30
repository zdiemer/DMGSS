const {test,expect}=require('@playwright/test');
const {readState}=require('./helpers/state');
const {readFileSync}=require('node:fs');

for(const decoder of ['math','native'])test(`paged bus sees runtime RAM writes and independent lanes with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','Native CSS if() requires Chromium');
  test.setTimeout(180000);
  await page.goto(`/tests/bus/${decoder}.html`);
  await page.locator('#power').check();
  const cases=JSON.parse(readFileSync('dist/tests/bus/cases.json','utf8'));
  for(const item of cases){
    expect(await readState(page,Object.keys(item.expected),`[id="${item.name}"]`),item.name).toEqual(item.expected);
  }
  expect(await page.locator('script').count()).toBe(0);
});
