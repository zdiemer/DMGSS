const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const fs=require('node:fs/promises');
const fixturePath=process.env.DMGSS_DMA_FIXTURES||'tests/dma';
for(const decoder of ['math','native','phased'])test(`DMA contracts with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','CSS if() requires Chromium');
  test.setTimeout(300000);
  await page.goto(`/${fixturePath}/${decoder}.html`);await page.locator('#power').check();
  const cases=JSON.parse(await fs.readFile(`dist/${fixturePath}/cases.json`,'utf8'));
  for(const c of cases)expect(await read(page,Object.keys(c.expect),'#'+c.name),c.name).toEqual(c.expect);
});
test('DMA sources follow MBC1 ROM and cartridge RAM mapping',async({page})=>{
  test.setTimeout(300000);
  await page.goto(`/${fixturePath}/mapped.html`);await page.locator('#power').check();
  const cases=JSON.parse(await fs.readFile(`dist/${fixturePath}/mapped.json`,'utf8'));
  for(const c of cases)expect(await read(page,Object.keys(c.expect),'#'+c.name),c.name).toEqual(c.expect);
});
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`DMA continues across ${mode} banks`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(1200000);page.setDefaultTimeout(120000);
  await page.goto(`/${fixturePath}/${mode}/`);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await page.locator('.power-switch').click();
  const before={ticks:128,pc:0xFF86,a:192,b:39,m65350:192,'dma-page':192,'dma-index':5,'dma-pending':0,halted:0,fault:0};
  if(mode==='checkpoint'){
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!copy['copy-remaining'])break;
      expect(saves++).toBeLessThan(240);
      await page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`).click();
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    await page.locator('.commit-control label').click();
  }
  const expected=mode==='portable'?before:{...before,ticks:207,pc:0xFF8A,b:0,'dma-index':160,halted:1};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
  const keys=Array.from({length:160},(_,i)=>`m${0xFE00+i}`);
  const oam=await read(page,keys);
  for(let i=0;i<160;i++)expect(oam[keys[i]],`OAM byte ${i}`).toBe(mode==='portable'&&i>=5?0:i===0?90:i^165);
  if(mode==='automatic'||mode==='streaming'){
    await page.locator('.power-switch').click();await page.waitForTimeout(1000);
    expect(await read(page,Object.keys(expected))).toEqual(expected);
  }
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
});
for(const delivery of ['online GB','offline ZIP'])test(`DMA executes through ${delivery} upload and reset`,async({page},info)=>{
  test.setTimeout(300000);page.setDefaultTimeout(120000);
  const {pathToFileURL}=require('node:url');const {execFileSync}=require('node:child_process');
  const rom=Buffer.alloc(32768);rom.set([0xC3,0x50,1],0x100);
  const hram=[0x3E,192,0xE0,0x46,0x06,40,0x05,0x20,0xFD,0x76];
  const code=[0x3E,90,0xEA,0,192,0x21,0x80,255];
  for(let i=0;i<hram.length;i++){code.push(0x36,hram[i]);if(i<hram.length-1)code.push(0x23)}
  code.push(0xC3,0x80,255);rom.set(code,0x150);
  const offline=delivery==='offline ZIP';
  const buffer=offline?execFileSync('python3',['-c',"import io,sys,zipfile; out=io.BytesIO(); z=zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED); z.writestr('dma.gb',sys.stdin.buffer.read()); z.close(); sys.stdout.buffer.write(out.getvalue())"],{input:rom}):rom;
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:offline?'dma.zip':'dma.gb',mimeType:'application/octet-stream',buffer});
  await page.locator('#mode').selectOption(offline?'portable':'automatic');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('dma.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.locator('.power-switch').click();
  const final={ticks:108,m65024:90,m65025:0,m65183:0,m65350:192,'dma-index':160,'dma-pending':0,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(final)),{timeout:120000,intervals:[1000,3000]}).toEqual(final);
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65024','m65350','dma-index','dma-pending'])).toEqual({ticks:0,m65024:0,m65350:0,'dma-index':160,'dma-pending':0});
});
for(const mode of ['automatic','checkpoint'])test(`HALT keeps DMA running across ${mode} banks`,async({page})=>{
  test.setTimeout(900000);page.setDefaultTimeout(120000);
  await page.goto(`/${fixturePath}/halt-${mode}/`);await page.locator('.power-switch').click();
  const before={ticks:0,tcycles:0,halted:1,fault:0,'dma-index':128,m65024:170,m65183:0,m65284:2,'div-low':0};
  if(mode==='checkpoint'){
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saved=0;
    for(;;){
      const c=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!c['copy-remaining'])break;
      expect(saved++).toBeLessThan(100);
      await page.locator(`.bank${1-c['bank-phase']}.copy-${c['copy-index']}`).click();
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    await page.locator('.commit-control label').click();
  }
  const expected={...before,'dma-index':160,m65183:85,'div-low':128};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:300000,intervals:[1000,3000]}).toEqual(expected);
  await page.waitForTimeout(1000);expect(await read(page,Object.keys(expected))).toEqual(expected);
});
