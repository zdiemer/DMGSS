const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
function cartridge(code,ram=8192,type=3){
  const rom=Buffer.alloc(65536);rom.set([0xC3,0x50,1],0x100);
  rom.set([type,1,ram===8192?2:3],0x147);rom.set(code,0x150);return rom;
}
const write=(address,value)=>[0x3E,value,0xEA,address&255,address>>8];
const copy=(address,target)=>[0xFA,address&255,address>>8,0xEA,target&255,target>>8];
async function upload(page,rom,mode='portable',download=false){
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'cartram.gb',mimeType:'application/octet-stream',buffer:rom});
  await page.locator('#mode').selectOption(mode);
  if(download){const event=page.waitForEvent('download');await page.locator('button[value=download]').click();return event;}
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
}
async function run(page,expected){
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:90000,intervals:[1000,3000]}).toEqual(expected);
}
const vendor=name=>fs.readFileSync(path.join(__dirname,'vendor/mooneye/mbc1',name+'.s'),'utf8');
const hex=line=>[...line.matchAll(/\$([0-9a-f]{2})/gi)].map(x=>parseInt(x[1],16));
const enabledRow=hex(vendor('bits_ramg').split('ramg_expectations:')[1].split('\n').find(x=>x.startsWith('.db')));
const bankData=vendor('ram_256kb').split(/^bank_data:\s*$/m)[1].split('\n').filter(x=>x.startsWith('.db')).flatMap(hex);
if(enabledRow.length!==16||bankData.length!==64)throw new Error('Pinned RAM expectations must contain 16 enable entries and 64 bank bytes');

test('disabled cartridge RAM reads FF and ignores writes without trapping',async({page})=>{
  const code=[...copy(0xA000,0xC000),...write(0xA000,99),...write(0x1FFF,0xFA),
    ...copy(0xA000,0xC001),...write(0xA000,42),...write(0,0xFF),...write(0xA000,77),
    ...copy(0xA000,0xC002),...write(0,0x0A),...copy(0xA000,0xC003),0x76];
  await upload(page,cartridge(code));
  await run(page,{m49152:255,m49153:0,m49154:255,m49155:42,m65536:42,'mbc-ram-enabled':1,halted:1,fault:0});
});

for(let first=0;first<256;first+=24)test(`all RAM enable byte values ${first}..${Math.min(first+23,255)} match pinned Mooneye`,async({page})=>{
  // The upstream .repeat 16 table is the expected enable result; this program
  // is original and tests the real CSS bus, not the upstream harness itself.
  const code=[...write(0,10),...write(0xA000,0x19)],expected={halted:1,fault:0};
  for(let value=first;value<Math.min(first+24,256);value++){
    code.push(...write(value*31, value),...copy(0xA000,0xC000+value-first));
    expected[`m${0xC000+value-first}`]=enabledRow[value%16]===255?0x19:255;
  }
  await upload(page,cartridge([...code,0x76]));await run(page,expected);
});

for(const ram of [8192,32768])test(`${ram} bytes follows pinned Mooneye RAM bank behavior`,async({page})=>{
  const code=[...write(0,10)],expected={halted:1,fault:0};
  // Mode 0 aliases every selector to bank 0. Mode 1 only banks 32 KiB RAM.
  for(let bank=0;bank<4;bank++)code.push(...write(0x4000,bank|252),...write(0xA000,bankData[bank*16]));
  for(let bank=0;bank<4;bank++){
    code.push(...write(0x4000,bank),...copy(0xA000,0xC000+bank));expected[`m${0xC000+bank}`]=bankData[48];
  }
  code.push(...write(0x6000,255));
  for(let bank=0;bank<4;bank++)code.push(...write(0x4000,bank|252),...write(0xBFFF,bankData[bank*16+15]));
  for(let bank=0;bank<4;bank++){
    code.push(...write(0x4000,bank),...copy(0xBFFF,0xC004+bank));expected[`m${0xC004+bank}`]=bankData[(ram===8192?3:bank)*16+15];
  }
  code.push(...write(0x6000,0),...copy(0xBFFF,0xC008),0x76);
  expected.m49160=bankData[(ram===8192?3:0)*16+15];
  await upload(page,cartridge(code,ram));await run(page,expected);
});

test('cartridge RAM word boundaries, stack and CB updates keep distinct byte lanes',async({page})=>{
  const code=[...write(0,10),0x31,0x34,0x12,0x08,0xFF,0x9F, // 9FFF/A000
    0x31,0x78,0x56,0x08,0xFF,0xBF, // BFFF/C000
    0x31,0xFF,0x9F,0xD1,0x31,0xFF,0xBF,0xC1, // POP DE / BC
    0x21,0,0xA0,0xCB,0xC6, // SET 0,[A000]
    0x31,2,0xA1,0xC5,0xD1,0x76]; // PUSH/POP within cart
  await upload(page,cartridge(code));
  await run(page,{m40959:52,m65536:19,m73727:120,m49152:86,m65792:120,m65793:86,b:86,c:120,d:86,e:120,sp:41218,halted:1,fault:0});
});

test('disabled cartridge half of a word write is ignored while the WRAM half commits',async({page})=>{
  await upload(page,cartridge([0x31,0x34,0x12,0x08,0xFF,0xBF,0x76]));
  await run(page,{m73727:0,m49152:18,'mbc-ram-enabled':0,halted:1,fault:0});
});

for(const [name,code,enabled] of [
  ['SP high byte last',[0x31,0,10,0x08,0,0],1],
  ['PUSH low byte last',[0x31,2,0x10,0x01,10,0,0xC5],1],
  ['enable and bank register crossing',[0x31,10,3,0x08,0xFF,0x1F],1],
])test(`RAM enable word ordering: ${name}`,async({page})=>{
  await upload(page,cartridge([...code,...write(0xA000,42),0x76]));
  await run(page,{m65536:42,'mbc-ram-enabled':enabled,halted:1,fault:0});
});

test('CPU executes cartridge RAM and fetches across BFFF/C000',async({page})=>{
  const code=[...write(0,10),...write(0xBFFE,0x01),...write(0xBFFF,0x34),
    ...write(0xC000,0x12),...write(0xC001,0x76),0xC3,0xFE,0xBF];
  await upload(page,cartridge(code));await run(page,{b:18,c:52,pc:49154,halted:1,fault:0});
});

test('RAM bank writes change the next cartridge RAM instruction fetch',async({page})=>{
  // At A000 in bank0: LD [4000],A. A=1 selects bank1, so the next
  // instruction at A003 must come from bank1. No precomputed CPU state.
  const code=[...write(0,10),...write(0x6000,1),...write(0xA000,0xEA),...write(0xA001,0),...write(0xA002,0x40),
    ...write(0x4000,1),...write(0xA003,0x06),...write(0xA004,42),...write(0xA005,0x76),
    ...write(0x4000,0),0x3E,1,0xC3,0,0xA0];
  await upload(page,cartridge(code,32768));await run(page,{b:42,pc:40966,'mbc-high':1,halted:1,fault:0});
});

for(const mode of ['automatic','streaming','checkpoint'])test(`cartridge RAM and enable state survive ${mode} continuation`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming remains Chromium-only');
  test.setTimeout(1200000);
  // JP + four setup instructions + 123 NOPs fill the first 128-step batch.
  const rom=cartridge([...write(0,10),...write(0xBFFF,42),...Array(123).fill(0),...copy(0xBFFF,0xC000),0x76]);
  await upload(page,rom,mode);await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    expect(await read(page,['ticks','m73727','mbc-ram-enabled'])).toEqual({ticks:128,m73727:42,'mbc-ram-enabled':1});
    let saved=0;
    const copyFields=['copy-index','copy-remaining','bank-phase'];
    let pending=await read(page,copyFields,'.checkpoint-select');
    while(pending['copy-remaining']){
      const state=pending;
      expect(saved++).toBeLessThan(100);
      const target=page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`);
      if(info.project.name.endsWith('mobile'))await target.tap();else await target.click();
      // Reuse the complete copy snapshot already checked after the last save.
      await expect.poll(async()=>{
        pending=await read(page,copyFields,'.checkpoint-select');
        return pending['copy-remaining'];
      }).toBe(state['copy-remaining']-1);
      expect(await read(page,['ticks','m73727','mbc-ram-enabled'])).toEqual({ticks:128,m73727:42,'mbc-ram-enabled':1});
    }
    await page.locator('.commit-control label').click();
  }
  // The isolated 8 KiB Streaming probe retired 131 instructions in 243s.
  // Keep exact final state and allow slow scroll commits a ten-minute window.
  const progressBudget=mode==='streaming'?600000:180000;
  await expect.poll(()=>read(page,['ticks','m49152','m73727','mbc-ram-enabled','halted','fault']),{timeout:progressBudget,intervals:[1000,3000]})
    .toEqual({ticks:131,m49152:42,m73727:42,'mbc-ram-enabled':1,halted:1,fault:0});
});

test('battery cartridge download executes offline and native reset clears session RAM',async({page},info)=>{
  test.setTimeout(300000);
  const download=await upload(page,cartridge([...write(0,10),...write(0xBFFF,42),0x76]),'portable',true);
  const file=info.outputPath('cartram.html');await download.saveAs(file);
  await page.goto(pathToFileURL(file).href);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await run(page,{m73727:42,'mbc-ram-enabled':1,halted:1,fault:0});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['m73727','mbc-ram-enabled','ticks'])).toEqual({m73727:0,'mbc-ram-enabled':0,ticks:0});
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
});

for(const size of [8192,32768])for(const mode of ['portable','automatic','checkpoint','streaming'])
test(`all ${size} cartridge bytes survive ${mode} storage`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming remains Chromium-only');
  const largeCopy=size===32768&&(mode==='checkpoint'||mode==='streaming');
  test.setTimeout(largeCopy?1800000:1200000);
  await page.goto(`/tests/cartram/${size}/${mode}/`);
  const expected=Object.fromEntries(Array.from({length:size},(_,i)=>[`m${65536+i}`,(i*37+Math.floor(i/256)+11)%256]));
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  // An HTML parser silently reparents overly deep markup. Verify the retained
  // readers and complete CPU remain structurally intact, not just nonzero.
  const depth=await page.locator('.machine').evaluate(el=>{let d=0;for(;el;el=el.parentElement)d++;return d});
  expect(depth).toBeLessThan(512);
  await page.locator('.power-switch').click();
  expected[`m${65536+size-1}`]=42;
  if(mode==='checkpoint'){
    expect(await read(page,['ticks','mbc-ram-enabled','mbc-high','mbc-mode'])).toEqual({ticks:128,'mbc-ram-enabled':1,'mbc-high':3,'mbc-mode':1});
    expect(await read(page,Object.keys(expected))).toEqual(expected);
    let saved=0;
    const copyFields=['copy-index','copy-remaining','bank-phase'];
    let pending=await read(page,copyFields,'.checkpoint-select');
    while(pending['copy-remaining']){
      const state=pending;
      expect(saved++).toBeLessThan(100);
      const target=page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`);
      if(info.project.name.endsWith('mobile'))await target.tap();else await target.click();
      // Reuse the complete copy snapshot already checked after the last save.
      await expect.poll(async()=>{
        pending=await read(page,copyFields,'.checkpoint-select');
        return pending['copy-remaining'];
      }).toBe(state['copy-remaining']-1);
      expect(await read(page,['ticks',`m${65536+size-1}`])).toEqual({ticks:128,[`m${65536+size-1}`]:42});
    }
    await page.locator('.commit-control label').click();
  }
  const final=mode==='portable'?{ticks:128,halted:0,fault:0}:{ticks:133,b:42,halted:1,fault:0};
  if(mode!=='portable')expected[`m${65536+size-1}`]=0;
  // CI was still progressing at tick 115 after 15 minutes. The full 32 KiB
  // case also checks every byte before running and twice after HALT. Keep its
  // 133-instruction contract, with bounded progress and whole-case allowances.
  const progressBudget=mode==='streaming'?(size===32768?1200000:600000):300000;
  let reportAt=0;
  await expect.poll(async()=>{
    const state=await read(page,Object.keys(final));
    if(mode==='streaming'&&state.ticks>=reportAt){
      console.log(`Streaming ${size} bytes: ${JSON.stringify(state)}`);
      reportAt=(Math.floor(state.ticks/32)+1)*32;
    }
    return state;
  },{timeout:progressBudget,intervals:[1000,5000]}).toEqual(final);
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  if(mode!=='portable'){
    await page.waitForTimeout(2000);
    expect(await read(page,Object.keys(expected))).toEqual(expected);
  }
});
