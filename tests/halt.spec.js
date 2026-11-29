const {test,expect}=require('@playwright/test');
const {readState}=require('./helpers/state');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const cases=JSON.parse(execFileSync('python3',['-c','import sys,json;sys.path.insert(0,"tools");from halt_fixtures import cases;print(json.dumps(cases()))']));

for(const decoder of ['math','native'])for(const item of cases)
test(`HALT event ${item.name} (${decoder})`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','CSS if() requires Chromium');
  const defaults=JSON.parse(fs.readFileSync('dist/tests/halt/fields.json'));
  const keys=Object.keys(defaults);
  async function run(variant){
    await page.goto(`/tests/halt/${decoder}-${variant}-${item.name}.html`);
    expect(await page.locator('script').count()).toBe(0);
    await page.locator('#power').check();
    return readState(page,keys,'.result');
  }
  const fast=await run('fast');
  expect(fast).toMatchObject(item.expect);
  const initialPhase=256*(item.initial.m65284||0)+(item.initial['div-low']||0);
  expect(256*fast.m65284+fast['div-low']).toBe((initialPhase+item.cycles)%65536);
  if(item.reference){
    // Compare every retained field, not only the expected peripheral change.
    // Both documents run via native input with page JavaScript disabled.
    expect(fast).toEqual(await run(item.event_reference_steps?'events':'reference'));
  }else{
    // The long idle period exceeds DOM depth for a 4-T pipeline.
    // Its literal oracle specifies every field (no CPU or memory changes).
    expect(fast).toEqual({...defaults,...item.initial,...item.expect});
  }
});

for(const apuIdle of [false,true])test(`HALT batching preserves all full-map fields across native banks${apuIdle?' with APU':''}`,async({page})=>{
  // Two full 8-KiB-cartridge pages, including reference waits and
  // complete readback; allow WebKit's full-memory page-transition headroom.
  test.setTimeout(600000);
  const keys=JSON.parse(fs.readFileSync('dist/tests/halt/full-fields.json'));
  expect(keys.length).toBe(12695);
  const expected={ticks:apuIdle?140:136,tcycles:apuIdle?660:616,halted:1,fault:0,b:1,sp:65534,
    m49152:165,m49154:165,m65344:0,m65295:224,m65284:apuIdle?114:3,'div-low':apuIdle?128:228};
  if(apuIdle)Object.assign(expected,{m49156:240,m65318:0,'apu-frame':0,'apu-length1':0,'apu-sweep-timer':0});
  const results=[];
  for(const variant of ['fast','reference']){
    await page.goto(`/tests/halt/full-${apuIdle?'apu-':''}${variant}/`);
    expect(await page.locator('script').count()).toBe(0);
    await page.locator('.power-switch').click();
    await expect.poll(()=>readState(page,Object.keys(expected)),
      {timeout:240000,intervals:[1000,3000]}).toEqual(expected);
    results.push(await readState(page,keys));
    await page.waitForTimeout(300);
    expect(await readState(page,keys)).toEqual(results.at(-1));
  }
  expect(results[0]).toEqual(results[1]);
});

for(const delivery of ['online GB','offline ZIP'])test(`HALT reaches VBlank through ${delivery} upload and reset`,async({page},info)=>{
  test.setTimeout(300000);
  const {pathToFileURL}=require('node:url');
  const rom=Buffer.alloc(32768);
  rom.set([0xC3,0x50,1],0x100);
  // VBlank handler disables LCD, counts the interrupt, and returns normally.
  rom.set([0xAF,0xE0,0x40,0x04,0xD9],0x40);
  rom.set([0x31,0xFE,0xFF,0xF3,0xAF,0xE0,0x0F,0x3E,1,0xE0,0xFF,
    0x3E,128,0xE0,0x40,0xFB,0,0x76,0x3E,165,0xEA,0,192,0x76],0x150);
  const offline=delivery==='offline ZIP';
  const buffer=offline?execFileSync('python3',['-c',"import io,sys,zipfile; b=io.BytesIO(); z=zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED); z.writestr('wait.gb',sys.stdin.buffer.read()); z.close(); sys.stdout.buffer.write(b.getvalue())"],{input:rom}):rom;
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:offline?'wait.zip':'wait.gb',mimeType:'application/octet-stream',buffer});
  await page.locator('#startup').selectOption('diagnostic');
  await page.locator('#mode').selectOption('automatic');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('wait.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  expect(await readState(page,['ticks','pc','m65344'])).toEqual({ticks:0,pc:256,m65344:0});
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await page.locator('.power-switch').click();
  const expected={ticks:19,tcycles:184,b:1,a:165,pc:360,sp:65534,m49152:165,m65344:0,m65295:224,halted:1,fault:0};
  await expect.poll(()=>readState(page,Object.keys(expected)),{timeout:180000,intervals:[1000,3000]}).toEqual(expected);
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await readState(page,['ticks','pc','m49152','m65344'])).toEqual({ticks:0,pc:256,m49152:0,m65344:0});
});
