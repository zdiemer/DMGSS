const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pathToFileURL}=require('node:url');
function cartridge(size=65536,code=[0x76]){
  const rom=Buffer.alloc(size);rom.set([0xC3,0x50,1],0x100);
  rom[0x147]=1;rom[0x148]=Math.log2(size/32768);rom.set(code,0x150);return rom;
}
async function upload(page,rom,mode='portable',download=false){
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'mbc1.gb',mimeType:'application/octet-stream',buffer:rom});
  await page.locator('#mode').selectOption(mode);
  if(download){const event=page.waitForEvent('download');await page.locator('button[value=download]').click();return event;}
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
}
async function run(page,expected){
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:90000,intervals:[1000,3000]}).toEqual(expected);
}
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`MBC1 sample switches code and data in ${mode}`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming remains Chromium-only');
  if(mode==='checkpoint')test.setTimeout(600000); // Upload and native reset each parse the full Manual bank.
  const rom=await (await page.request.get('/convert/mbc1.gb')).body();await upload(page,rom,mode);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await run(page,{ticks:13,pc:361,a:17,m49152:42,m49153:17,'mbc-bank':0,halted:1,fault:0});
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','mbc-bank'])).toEqual({ticks:0,'mbc-bank':0});
});
for(const mode of ['automatic','checkpoint'])test(`MBC1 selected bank survives ${mode} continuation`,async({page},info)=>{
  test.setTimeout(900000);
  const rom=cartridge(65536,[0x3E,2,0xEA,0,0x20,...Array(125).fill(0),0xC3,0,0x40]);
  // JP at 0100 + bank setup + 125 NOPs = 128. Bank 2 switches
  // to bank 3, whose instruction at the next logical PC must be fetched.
  rom.set([0x3E,3,0xEA,0,0x20],0x8000);
  rom.set([0x3E,42,0xEA,0,0xC0,0x76],0xC005);
  await upload(page,rom,mode);await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    const expected={ticks:128,pc:466,'mbc-bank':2};expect(await read(page,Object.keys(expected))).toEqual(expected);
    let saved=0;
    while(true){
      const state=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!state['copy-remaining'])break;
      expect(saved++).toBeLessThan(100);
      const target=page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`);
      if(info.project.name.endsWith('mobile'))await target.tap();else await target.click();
      await expect.poll(async()=>(await read(page,['copy-remaining'],'.checkpoint-select'))['copy-remaining']).toBe(state['copy-remaining']-1);
      expect(await read(page,Object.keys(expected))).toEqual(expected);
    }
    await page.locator('.commit-control label').click();
  }
  await expect.poll(()=>read(page,['ticks','pc','mbc-bank','m49152','halted','fault']),{timeout:120000}).toEqual({ticks:134,pc:16395,'mbc-bank':3,m49152:42,halted:1,fault:0});
});
test('MBC1 download runs offline and reset restores the initial bank',async({page},info)=>{
  const rom=cartridge(131072,[0x3E,7,0xEA,0,0x20,0xFA,0xFF,0x7F,0x76]);rom[rom.length-1]=123;
  const download=await upload(page,rom,'automatic',true);const file=info.outputPath('mbc1.html');await download.saveAs(file);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});await page.goto(pathToFileURL(file).href);
  await run(page,{ticks:5,a:123,'mbc-bank':7,halted:1,fault:0});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','mbc-bank'])).toEqual({ticks:0,'mbc-bank':0});expect(requests).toEqual([]);
});
for(const [name,code,bank] of [
  ['SP low then high',[0x31,2,3,0x08,0,0x20],3],
  ['PUSH high then low',[0x31,2,0x20,0x01,2,3,0xC5],2],
  ['word enters bank register',[0x31,2,3,0x08,0xFF,0x1F],3],
  ['word leaves bank register',[0x31,2,3,0x08,0xFF,0x3F],2],
])test(`MBC1 ${name}`,async({page})=>{
  const rom=cartridge(131072,[...code,0xFA,0,0x41,0x76]);
  for(let i=0;i<8;i++)rom[i*16384+256]=i;
  // Restore entry after bank markers.
  rom.set([0xC3,0x50,1],0x100);
  await upload(page,rom);await run(page,{a:bank,'mbc-bank':bank,halted:1,fault:0});
});
test('MBC1 fetch and word read cross the fixed/switched bank boundary',async({page})=>{
  const rom=cartridge(131072,[0x3E,7,0xEA,0,0x20,0x31,0xFF,0x3F,0xD1,0xC3,0xFF,0x3F]);
  rom[0x3FFF]=0x3E;rom.set([42,0x76],7*16384);
  await upload(page,rom);await run(page,{ticks:8,pc:16386,a:42,d:42,e:62,sp:16385,halted:1,fault:0});
});
test('MBC1 rejected word write preserves bank and stack atomically',async({page})=>{
  // FF08 remains unsupported. Reject both PUSH lanes, including the otherwise
  // writable TAC at FF07; FEFF is now a valid unused-bus access.
  const rom=cartridge(65536,[0x3E,2,0xEA,0,0x20,0x01,0x34,0x12,0x31,9,0xFF,0xC5]);
  await upload(page,rom);await run(page,{ticks:5,pc:347,sp:65289,b:18,c:52,m65287:248,'mbc-bank':2,fault:1});
});

const fs=require('node:fs');
for(const [size,file] of [[65536,'rom_512kb'],[131072,'rom_1Mb'],[262144,'rom_2Mb'],[524288,'rom_4Mb'],[1048576,'rom_8Mb'],[2097152,'rom_16Mb']])for(const mode of [0,1])
// Bound repeated full-page uploads without dropping any raw bank selectors.
for(const firstBank of [0,32,64,96])
test(`MBC1 ${size}-byte bank map matches upstream in mode ${mode}, banks ${firstBank}–${firstBank+31}`,async({page})=>{
  test.setTimeout(600000);
  const source=fs.readFileSync(`${__dirname}/vendor/mooneye/mbc1/${file}.s`,'utf8');
  const expected=[...source.matchAll(/^\.db\s+([0-9 ]+)$/gm)].flatMap(m=>m[1].trim().split(/\s+/).map(Number));
  expect(expected).toHaveLength(384);
  // Fifteen selections retire 124 instructions including entry/setup/HALT.
  // Every raw 7-bit selector is still compared with the pinned hardware table.
  for(let start=firstBank;start<firstBank+32;start+=15){
    const code=[0x3E,mode,0xEA,0,0x60];
    const values={halted:1,fault:0};
    for(let i=0;i<Math.min(15,firstBank+32-start);i++){
      const bank=start+i;
      code.push(0x3E,bank>>5,0xEA,0,0x40,0x3E,bank&31,0xEA,0,0x20,
        0xFA,0,0,0xEA,i*2,0xC0,0xFA,0,0x40,0xEA,i*2+1,0xC0);
      values[`m${49152+i*2}`]=expected[mode*128+bank];
      values[`m${49153+i*2}`]=expected[256+bank];
    }
    code.push(0x76);const rom=cartridge(size,code);
    for(let bank=0;bank<size/16384;bank++){
      rom[bank*16384]=bank;
      // The test's code is mirrored so mode 1 can switch its fixed window.
      // Dedicated fetch tests below use distinct instructions in each bank.
      rom.set(code,bank*16384+0x150);
    }
    await upload(page,rom);await run(page,values);
  }
});
for(const execution of ['portable','automatic','checkpoint'])test(`dense 128 KiB MBC1 data and native reset in ${execution}`,async({page})=>{
  test.setTimeout(execution==='checkpoint'?900000:300000);
  // All physical pages differ; values are data, including unreachable bytes.
  const rom=Buffer.from(Array.from({length:131072},(_,i)=>(i*73 ^ (i>>5)*29 ^ ((i*i)>>9))&255));
  rom.fill(0,0x100,0x150);rom.set([0xC3,0x50,1],0x100);rom[0x147]=1;rom[0x148]=2;
  rom.set([0x3E,7,0xEA,0,0x20,0xFA,0xFF,0x7F,0xEA,0,0xC0,0x3E,0x10,0xEA,0,0x20,0xFA,0,0x40,0x76],0x150);
  await upload(page,rom,execution);await run(page,{ticks:9,a:rom[0],m49152:rom[131071],'mbc-bank':16,halted:1,fault:0});
  const request=page.waitForRequest(r=>r.method()==='POST');
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(Buffer.from(new URLSearchParams((await request).postData()).get('payload'),'base64url')).toEqual(rom);
  expect(await read(page,['ticks','mbc-bank'])).toEqual({ticks:0,'mbc-bank':0});
});
for(const [size,expected] of [[32768,[1,1,0,1]],[65536,[1,1,0,3]],[131072,[1,1,0,7]]])test(`MBC1 ${size} zero adjustment precedes masking`,async({page})=>{
  const code=[];
  for(const [i,bank] of [0,32,16,255].entries())code.push(0x3E,bank,0xEA,0,0x20,0xFA,0,0x43,0xEA,i,0xC0);
  const rom=cartridge(size,[...code,0x76]);
  for(let bank=0;bank<size/16384;bank++)rom[bank*16384+768]=bank;
  await upload(page,rom);await run(page,{...Object.fromEntries(expected.map((x,i)=>[`m${49152+i}`,x])),'mbc-bank':31,halted:1,fault:0});
});
test('MBC1 third fetch lane and VRAM override stay independent',async({page})=>{
  const rom=cartridge(131072,[0x3E,7,0xEA,0,0x20,0x3E,0x99,0xEA,0,0x80,0x31,0xFF,0x7F,0xD1,0xC3,0xFE,0x3F]);
  rom.set([0x01,0x34],0x3FFE);rom.set([0x12,0x76],7*16384);rom[131071]=0xAB;
  await upload(page,rom);await run(page,{a:153,b:18,c:52,d:153,e:171,sp:32769,m32768:153,pc:16386,halted:1,fault:0});
});
test('sparse 128 KiB MBC1 reads the last physical byte in Streaming',async({page},info)=>{
  test.skip(info.project.name==='webkit-mobile','Streaming remains Chromium-only');
  const rom=cartridge(131072,[0x3E,7,0xEA,0,0x20,0xFA,0xFF,0x7F,0x76]);rom[131071]=123;
  await upload(page,rom,'streaming');await run(page,{ticks:5,a:123,'mbc-bank':7,halted:1,fault:0});
});
test('MBC1 CB read-modify-write changes the controller, not ROM bytes',async({page})=>{
  const rom=cartridge(65536,[0x21,0,0x20,0xCB,0xC6,0xFA,0,0x20,0x47,0xFA,0,0x41,0x76]);
  rom[0x2000]=2;rom[0xC100]=99;
  await upload(page,rom);await run(page,{a:99,b:2,'mbc-bank':3,halted:1,fault:0});
});

test('MBC1 mode 1 remaps instruction fetch and all boundary byte lanes',async({page})=>{
  const rom=cartridge(2097152,[0x3E,3,0xEA,0,0x40,0x3E,1,0xEA,0,0x60]);
  // The write to mode at logical 0157 retires into physical bank 60h.
  rom.set([0x3E,165,0xEA,0,0xC0,0x31,0xFF,0x3F,0xD1,0xC3,0xFE,0x3F],96*16384+0x15A);
  rom.set([0x01,0x34],96*16384+0x3FFE);rom.set([0x12,0x76],97*16384);
  await upload(page,rom);await run(page,{ticks:12,pc:16386,a:165,b:18,c:52,d:18,e:52,sp:16385,m49152:165,'mbc-bank':0,'mbc-high':3,'mbc-mode':1,halted:1,fault:0});
});
test('MBC1 upper-bank write changes the very next switched-window instruction',async({page})=>{
  const rom=cartridge(2097152,[0xC3,0,0x40]);
  rom.set([0x3E,2,0xEA,0,0x40],16384);
  rom.set([0x3E,42,0x76],65*16384+5);
  await upload(page,rom);await run(page,{ticks:6,pc:16392,a:42,'mbc-bank':0,'mbc-high':2,'mbc-mode':0,halted:1,fault:0});
});
for(const [name,code,high,mode] of [
  ['upper SP high byte last',[0x31,2,1,0x08,0,0x40],1,0],
  ['upper PUSH low byte last',[0x31,2,0x40,0x01,2,1,0xC5],2,0],
  ['upper masks high bits',[0x3E,254,0xEA,0,0x40],2,0],
  ['mode masks high bits',[0x3E,254,0xEA,0,0x60],0,0],
  ['word crosses upper and mode',[0x31,3,1,0x08,0xFF,0x5F],3,1],
])test(`MBC1 ${name}`,async({page})=>{
  const program=[...code,0xFA,0,0,0x47,0xFA,0,0x40,0x76];
  const rom=cartridge(2097152,program);
  for(let bank=0;bank<128;bank++){rom[bank*16384]=bank;rom.set(program,bank*16384+0x150);}
  await upload(page,rom);await run(page,{a:high*32+1,b:mode*high*32,'mbc-bank':0,'mbc-high':high,'mbc-mode':mode,halted:1,fault:0});
});
for(const mode of ['automatic','checkpoint','streaming'])test(`MBC1 upper register and mode survive ${mode} continuation`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(1200000);
  const code=[0x3E,3,0xEA,0,0x40,0x3E,1,0xEA,0,0x60,...Array(123).fill(0),0xFA,0,0,0xEA,0,0xC0,0xFA,0,0x40,0xEA,1,0xC0,0x76];
  const rom=cartridge(2097152,code);rom.set(code,96*16384+0x150);
  rom[96*16384]=96;rom[97*16384]=97;
  await upload(page,rom,mode);await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    const before={ticks:128,pc:469,'mbc-bank':0,'mbc-high':3,'mbc-mode':1};
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!copy['copy-remaining'])break;
      expect(saves++).toBeLessThan(150);
      await page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`).click({timeout:30000});
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    // Full-bank commit rendering exceeded 30s in two CI attempts.
    // Preserve the exact mapper/CPU/RAM assertions and overall test budget.
    await page.locator('.commit-control label').click({timeout:120000});
  }
  await expect.poll(()=>read(page,['ticks','a','m49152','m49153','mbc-high','mbc-mode','halted','fault']),{timeout:600000,intervals:[1000,5000]}).toEqual({ticks:133,a:97,m49152:96,m49153:97,'mbc-high':3,'mbc-mode':1,halted:1,fault:0});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','mbc-bank','mbc-high','mbc-mode'])).toEqual({ticks:0,'mbc-bank':0,'mbc-high':0,'mbc-mode':0});
});
test('2 MiB MBC1 ZIP downloads offline and reads the last physical byte',async({page},info)=>{
  test.setTimeout(300000);
  const rom=cartridge(2097152,[0x3E,3,0xEA,0,0x40,0x3E,31,0xEA,0,0x20,0xFA,0xFF,0x7F,0x76]);rom[2097151]=123;
  const {execFileSync}=require('node:child_process');
  const buffer=execFileSync('python3',['-c',`
import io,sys,zipfile
out=io.BytesIO()
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as archive:
 archive.writestr('cart.gb',sys.stdin.buffer.read())
sys.stdout.buffer.write(out.getvalue())
`],{input:rom,maxBuffer:3*1024*1024});
  await page.goto('/convert/');await page.locator('#rom').setInputFiles({name:'large.zip',mimeType:'application/zip',buffer});
  await page.locator('#mode').selectOption('portable');
  const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
  const file=info.outputPath('large.html');await(await pending).saveAs(file);
  await page.goto(pathToFileURL(file).href);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await run(page,{ticks:7,a:123,'mbc-bank':31,'mbc-high':3,'mbc-mode':0,halted:1,fault:0});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','mbc-bank','mbc-high','mbc-mode'])).toEqual({ticks:0,'mbc-bank':0,'mbc-high':0,'mbc-mode':0});
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
});
