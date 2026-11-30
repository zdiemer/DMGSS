const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {readFileSync}=require('node:fs');
const {pathToFileURL}=require('node:url');
test('CPU word stores reach every OAM byte without changing work RAM',async({page})=>{
  const code=[0x31,0x34,0x12];
  for(let address=0xFE00;address<0xFEA0;address+=2)code.push(0x08,address&255,address>>8);
  code.push(0x76);
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'oam-fill.bin',mimeType:'application/octet-stream',buffer:Buffer.from(code)});
  await page.locator('#format').selectOption('raw');await page.locator('#mode').selectOption('portable');
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  await page.locator('.power-switch').click();
  const expected={ticks:82,pc:500,halted:1,fault:0,m56832:0,m56833:0};
  for(let i=0;i<160;i++)expected['m'+(0xFE00+i)]=i%2?18:52;
  expect(await read(page,Object.keys(expected))).toEqual(expected);
});
for(const decoder of ['math','native'])test(`OAM and OBJ palette bus contracts with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','Native CSS if() requires Chromium');
  test.setTimeout(240000);
  await page.goto(`/tests/oam/${decoder}.html`);await page.locator('#power').check();
  for(const item of JSON.parse(readFileSync('dist/tests/oam/cases.json','utf8')))
    expect(await read(page,Object.keys(item.expected),`[id="${item.name}"]`),item.name).toEqual(item.expected);
});
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`all 160 OAM bytes and both palettes survive ${mode}`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(mode==='checkpoint'?1200000:600000);
  await page.goto(`/tests/oam/${mode}/`);await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    const before={ticks:128,pc:394,m65024:1,m65183:2,m65352:18,m65353:52};
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!copy['copy-remaining'])break;
      expect(saves++).toBeLessThan(200);
      await page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`).click({timeout:30000});
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    // Committing a full bank triggers synchronous style work on shared runners.
    // Keep the exact post-commit CPU/OAM checks below and bound the native action.
    await page.locator('.commit-control label').click({timeout:120000});
  }
  const cpu=mode==='portable'?{ticks:128,pc:394,halted:0,fault:0}:{ticks:133,pc:403,a:1,b:2,c:1,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(cpu)),{timeout:360000,intervals:[1000,5000]}).toEqual(cpu);
  const memory=Object.fromEntries(Array.from({length:160},(_,i)=>['m'+(0xFE00+i),(i*37+11)&255]));
  Object.assign(memory,{m65024:1,m65183:2,m65352:18,m65353:52});
  expect(await read(page,Object.keys(memory))).toEqual(memory);
  if(mode==='automatic'||mode==='streaming')expect(await page.locator('.scroll-memory').count()).toBe(16805);
  if(mode==='checkpoint')expect(await page.locator('input').count()).toBe(267750);
  expect(await page.locator('script').count()).toBe(0);
});
test('OAM upload executes offline and native reset clears object state',async({page},info)=>{
  test.setTimeout(240000);await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'objects.bin',mimeType:'application/octet-stream',buffer:Buffer.from([0x3E,42,0xEA,0x9F,0xFE,0xE0,0x48,0xE0,0x49,0x76])});
  await page.locator('#format').selectOption('raw');await page.locator('#mode').selectOption('portable');
  const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
  const download=await pending;const file=info.outputPath('objects.html');await download.saveAs(file);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.goto(pathToFileURL(file).href);await page.locator('.power-switch').click();
  expect(await read(page,['ticks','m65183','m65352','m65353','halted','fault'])).toEqual({ticks:5,m65183:42,m65352:42,m65353:42,halted:1,fault:0});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65183','m65352','m65353'])).toEqual({ticks:0,m65183:0,m65352:0,m65353:0});
  await page.locator('.debug summary').click();
  for(const width of [320,1440]){
    await page.setViewportSize({width,height:900});
    await page.locator('.power-switch').click();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await expect(page.locator('.register-m65352')).toBeVisible();
    await expect(page.locator('.register-m65183')).toBeVisible();
    if(width===320)await page.screenshot({path:info.outputPath('oam-320.png'),fullPage:true});
    await page.locator('.power-switch').click();
  }
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
});
