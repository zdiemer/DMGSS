const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const fs=require('node:fs/promises');
for(const decoder of ['math','native'])test(`APU control contracts with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','CSS if() requires Chromium');
  test.setTimeout(300000);
  await page.goto(`/tests/apu/${decoder}.html`);await page.locator('#power').check();
  const cases=JSON.parse(await fs.readFile('dist/tests/apu/cases.json','utf8'));
  for(const c of cases)expect(await read(page,Object.keys(c.expect),'#'+c.name),c.name).toEqual(c.expect);
});
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`APU state survives ${mode} continuation`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(1200000);page.setDefaultTimeout(120000);
  await page.goto(`/tests/apu/${mode}/`);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await page.locator('.power-switch').click();
  const before={ticks:128,pc:392,a:165,m65318:129,m65298:240,m65328:165,'apu-length1':64,halted:0,fault:0};
  if(mode==='checkpoint'){
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const state=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!state['copy-remaining'])break;
      expect(saves++).toBeLessThan(240);
      await page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`).click();
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    await page.locator('.commit-control label').click();
  }
  const expected=mode==='portable'?before:{ticks:135,pc:402,a:0,b:241,c:165,m65318:0,m65298:0,m65328:165,'apu-length1':64,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
  if(mode==='automatic'||mode==='streaming'){
    await page.waitForTimeout(1500);expect(await read(page,Object.keys(expected))).toEqual(expected);
  }
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
});
for(const delivery of ['online GB','offline ZIP'])test(`APU startup, power off and wave RAM through ${delivery} upload/reset`,async({page},info)=>{
  test.setTimeout(300000);page.setDefaultTimeout(120000);
  const {pathToFileURL}=require('node:url');const {execFileSync}=require('node:child_process');
  const rom=Buffer.alloc(32768);rom.set([0xC3,0x50,1],0x100);
  rom.set([0xF0,0x26,0x47,0xAF,0xE0,0x26,0x3E,90,0xE0,0x30,0xF0,0x30,0x4F,0x76],0x150);
  const offline=delivery==='offline ZIP';
  const buffer=offline?execFileSync('python3',['-c',"import io,sys,zipfile; out=io.BytesIO(); z=zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED); z.writestr('apu.gb',sys.stdin.buffer.read()); z.close(); sys.stdout.buffer.write(out.getvalue())"],{input:rom}):rom;
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:offline?'apu.zip':'apu.gb',mimeType:'application/octet-stream',buffer});
  await page.locator('#startup').selectOption('dmg');
  await page.locator('#mode').selectOption(offline?'portable':'automatic');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('apu.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  expect(await read(page,['m65318','m65316','m65317'])).toEqual({m65318:129,m65316:119,m65317:243});
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.locator('.power-switch').click();
  const final={ticks:10,b:241,c:90,m65318:0,m65328:90,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(final)),{timeout:120000,intervals:[1000,3000]}).toEqual(final);
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65318','m65328'])).toEqual({ticks:0,m65318:129,m65328:0});
});
for(const mode of ['automatic','checkpoint'])test(`wide APU length and sweep state survives ${mode}`,async({page})=>{
  test.setTimeout(1200000);page.setDefaultTimeout(120000);
  await page.goto(`/tests/apu/wide-${mode}/`);await page.locator('.power-switch').click();
  const retained={m65318:133,m65328:165,'apu-length1':64,'apu-length3':256,'apu-shadow':1985,fault:0};
  if(mode==='checkpoint'){
    const source={...retained,ticks:128,pc:398,a:128,halted:0};
    expect(await read(page,Object.keys(source))).toEqual(source);
    let saved=0;
    for(;;){
      const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!copy['copy-remaining'])break;
      expect(saved++).toBeLessThan(256);
      await page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`).click();
      expect(await read(page,Object.keys(source))).toEqual(source);
    }
    await page.locator('.commit-control label').click();
  }
  const expected={...retained,ticks:131,pc:402,a:245,b:245,halted:1};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
  if(mode==='automatic'){
    await page.locator('.power-switch').click();await page.waitForTimeout(1500);
    expect(await read(page,Object.keys(expected))).toEqual(expected);
  }
});
