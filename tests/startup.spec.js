const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const initial={ticks:0,pc:256,a:1,b:0,c:19,d:0,e:216,h:1,l:77,f:176,sp:65534,ime:0,
  m65284:171,m65295:225,m65344:145,m65345:133,m65348:0,m65351:252,m65318:129,m65317:243,m65316:119,m65298:243,'apu-length1':64,'apu-shadow':1985,'apu-frame':0,'lcd-line':153,'lcd-dot':4};
function cartridge(checksum=42){
 const rom=Buffer.alloc(32768);rom.set([0xC3,0x50,1],0x100);rom[0x14D]=checksum;
 // JP + 127 NOPs fill the first batch. Only browser CSS executes the tail.
 rom.set([0x79,0xEA,0,0xC0,0x7B,0xEA,1,0xC0,0xF5,0x76],0x150+127);
 return rom;
}
async function load(page,mode,checksum=42){
 await page.goto('/convert/');
 await page.locator('#rom').setInputFiles({name:'startup.gb',mimeType:'application/octet-stream',buffer:cartridge(checksum)});
 await page.locator('#mode').selectOption(mode);await page.locator('#startup').selectOption('dmg');
 await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
}
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`DMG startup registers survive execution and reset in ${mode}`,async({page},info)=>{
 test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
 test.setTimeout(mode==='checkpoint'?1200000:900000);
 page.setDefaultTimeout(120000);page.setDefaultNavigationTimeout(180000);
 await load(page,mode);
 expect(await read(page,Object.keys(initial))).toEqual(initial);
 await expect(page.locator('.startup-note')).toContainText('DMG register profile');
 const box=await page.locator('.power-switch').boundingBox(),point={x:box.x+box.width/2,y:box.y+box.height/2};
 const requests=[];page.on('request',r=>requests.push(r.url()));
 await page.locator('.power-switch').click();
 if(mode==='checkpoint'){
  const source={ticks:128,pc:463,a:1,f:176,c:19,e:216,sp:65534};
  expect(await read(page,Object.keys(source))).toEqual(source);
  let saves=0,savePoint;
  while(true){
   const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
   if(!copy['copy-remaining'])break;
   expect(saves++).toBeLessThan(128);
   const label=page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`);
   if(saves===1){await label.locator('a').focus();await page.keyboard.press('Enter');await page.keyboard.press('Space');}
   else{
    if(!savePoint){await label.scrollIntoViewIfNeeded();const b=await label.boundingBox();savePoint={x:b.x+b.width/2,y:b.y+b.height/2};}
    if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(savePoint.x,savePoint.y);else await page.mouse.click(savePoint.x,savePoint.y);
   }
   await expect.poll(async()=>(await read(page,['copy-remaining'],'.checkpoint-select'))['copy-remaining']).toBe(copy['copy-remaining']-1);
   expect(await read(page,Object.keys(source))).toEqual(source);
  }
  await page.locator('.commit-control label').click();
 }
 const expected=mode==='portable'?{ticks:128,pc:463,halted:0,fault:0}:{ticks:134,pc:473,halted:1,fault:0};
 await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
 if(mode==='automatic'||mode==='streaming'){
  if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(point.x,point.y);else await page.mouse.click(point.x,point.y);
 }
 if(mode!=='portable')expect(await read(page,['c','e','f','sp','m49152','m49153','m65532','m65533'])).toEqual({c:19,e:216,f:176,sp:65532,m49152:19,m49153:216,m65532:176,m65533:216});
 expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
 await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
 expect(await read(page,Object.keys(initial))).toEqual(initial);
 expect(await page.locator('input[name=startup]').getAttribute('value')).toBe('dmg');
});
test('zero checksum clears startup H/C and the offline profile resets without requests',async({page},info)=>{
 test.setTimeout(300000);
 await page.goto('/convert/');
 const buffer=execFileSync('python3',['-c',"import io,sys,zipfile; out=io.BytesIO(); z=zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED); z.writestr('zero.gb',sys.stdin.buffer.read()); z.close(); sys.stdout.buffer.write(out.getvalue())"],{input:cartridge(0)});
 await page.locator('#rom').setInputFiles({name:'zero.zip',mimeType:'application/zip',buffer});
 await page.locator('#startup').selectOption('dmg');
 const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
 const file=info.outputPath('startup.html');await (await pending).saveAs(file);
 await page.goto(pathToFileURL(file).href);
 const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
 expect(await read(page,['a','f','sp'])).toEqual({a:1,f:128,sp:65534});
 await page.locator('.power-switch').click();
 expect(await read(page,['ticks','pc','f'])).toEqual({ticks:128,pc:463,f:128});
 await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
 expect(await read(page,['ticks','a','f','sp'])).toEqual({ticks:0,a:1,f:128,sp:65534});
 expect(requests).toEqual([]);
});
