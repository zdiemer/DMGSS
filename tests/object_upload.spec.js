const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pixels}=require('./helpers/png');
const {pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs/promises');

// Keep the capacity measurement in its own browser worker. WebKit passed this
// page under 10 GiB, then exceeded that cap when a later context loaded before
// the old browser's allocations were released. This isolates measurements;
// it does not claim that the application's heavy-page transitions are fixed.
const capacityTest=test.extend({objectCapacityWorker:[async({},use,workerInfo)=>{
  console.log('Object-capacity worker',workerInfo.workerIndex);
  await use(true);
},{scope:'worker',auto:true}]});

capacityTest('forty objects render with full automatic storage and retain their OAM',async({page},info)=>{
  test.setTimeout(600000);page.setDefaultTimeout(120000);
  const {cases}=JSON.parse(await fs.readFile('dist/tests/objects/cases.json','utf8'));
  const c=cases.find(c=>c.name==='all-40');
  await page.goto('/tests/objects/automatic/');
  const box=await page.locator('.power-switch').boundingBox();
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['ticks','halted','fault']),{timeout:300000,intervals:[1000,5000]}).toEqual({ticks:1,halted:1,fault:0});
  if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(box.x+box.width/2,box.y+box.height/2);
  else await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
  await expect(page.locator('.bg-view')).toBeVisible();
  const expected=Object.fromEntries(c.objects.flatMap((o,i)=>o.map((v,j)=>[`m${0xFE00+4*i+j}`,v])));
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  expect(await page.locator('.obj-data').evaluateAll(nodes=>nodes.filter(n=>getComputedStyle(n).display!=='none').length)).toBe(40);
  await page.screenshot({path:info.outputPath('objects-full-machine.png'),fullPage:true});
  await page.waitForTimeout(500);
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  expect(await page.locator('script').count()).toBe(0);
});

for(const mode of ['automatic','portable','checkpoint','streaming'])test(`uploaded object cartridge draws in ${mode} and resets`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires native CSS conditionals');
  const offline=mode==='portable';
  test.setTimeout(900000);page.setDefaultTimeout(120000);
  // Original instructions fill tile 1, write one OAM entry and enable LCD/OBJ.
  // Online adds 80 NOPs to require retained execution beyond the first batch.
  const buffer=Buffer.alloc(32768),padding=mode==='automatic'?80:0;
  buffer.set([0xC3,0x50,1],0x100);
  buffer.set([...Array(padding).fill(0),
    0x21,0x10,0x80,0x06,16,0x3E,255,0x22,0x05,0x20,0xFC,
    0x21,0,0xFE,0x3E,24,0x22,0x3E,16,0x22,0x3E,1,0x22,0x3E,0,0x22,
    0x3E,228,0xE0,0x48,0x3E,0x93,0xE0,0x40,0x76],0x150);
  const upload=offline?buffer:execFileSync('python3',['-c',`
import io,sys,zipfile
out=io.BytesIO()
with zipfile.ZipFile(out,'w') as z:z.writestr('objects.gb',sys.stdin.buffer.read())
sys.stdout.buffer.write(out.getvalue())
`],{input:buffer});
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:offline?'objects.gb':'objects.zip',mimeType:'application/octet-stream',buffer:upload});
  await page.locator('#mode').selectOption(mode);
  await page.locator('#display').selectOption('background');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('objects.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  const box=await page.locator('.power-switch').boundingBox();
  await page.locator('.power-switch').click();
  const expected={ticks:66+padding,pc:371+padding,m65024:24,m65025:16,m65026:1,m65027:0,m65352:228,m65344:147,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
  if(mode==='automatic'||mode==='streaming'){
    if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(box.x+box.width/2,box.y+box.height/2);
    else await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
  }
  await expect(page.locator('.bg-view')).toBeVisible();
  for(const width of [info.project.name==='desktop'?1440:390,320]){
    await page.setViewportSize({width,height:844});
    const im=pixels(await page.locator('.bg-view').screenshot());
    for(const [x,y,color] of [[11,11,[49,69,44]],[3,11,[177,195,126]],[20,11,[177,195,126]]])
      expect(im.at(Math.floor(x*im.width/160),Math.floor(y*im.height/144))).toEqual(color);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    if(width===320)await page.screenshot({path:info.outputPath('objects-320.png'),fullPage:true});
  }
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65024','m65025','m65344'])).toEqual({ticks:0,m65024:0,m65025:0,m65344:0});
  await expect(page.locator('.obj')).toHaveCount(40);
  expect(requests).toHaveLength(offline?0:1);
});
