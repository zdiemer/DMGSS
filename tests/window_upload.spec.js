const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pixels}=require('./helpers/png');
const {pathToFileURL}=require('node:url');

for(const offline of [false,true])test(`uploaded window cartridge renders ${offline?'offline':'online'} and resets`,async({page},info)=>{
  test.setTimeout(600000);page.setDefaultTimeout(120000);
  // Original ROM draws a solid tile at the window map's first cell. All other
  // VRAM stays zero; no fixture seed or generated frame is passed to the CPU.
  const buffer=Buffer.alloc(32768);
  buffer.set([0xC3,0x50,1],0x100);
  buffer.set([0x21,0x10,0x80,0x06,16,0x3E,255,0x22,0x05,0x20,0xFC,
    0x3E,1,0xEA,0,0x9C,0x3E,228,0xE0,0x47,0x3E,7,0xE0,0x4B,
    0xAF,0xE0,0x4A,0x3E,0xF1,0xE0,0x40,0x76],0x150);
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'window.gb',mimeType:'application/octet-stream',buffer});
  await page.locator('#mode').selectOption(offline?'portable':'automatic');
  await page.locator('#display').selectOption('background');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('window.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  const box=await page.locator('.power-switch').boundingBox();
  await page.locator('.power-switch').click();
  const expected={ticks:63,pc:368,m65354:0,m65355:7,m65344:241,m65351:228,m39936:1,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:300000,intervals:[1000,5000]}).toEqual(expected);
  if(!offline){
    if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(box.x+box.width/2,box.y+box.height/2);
    else await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
  }
  await expect(page.locator('.bg-view')).toBeVisible();
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  const im=pixels(await page.locator('.bg-view').screenshot());
  // Sample interiors, independent of fractional responsive scaling at tile edges.
  for(const [x,y,color] of [[3,3,[49,69,44]],[12,3,[177,195,126]],[3,12,[177,195,126]]]){
    expect(im.at(Math.floor(x*im.width/160),Math.floor(y*im.height/144))).toEqual(color);
  }
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
  await page.setViewportSize({width:320,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65354','m65355','m65344'])).toEqual({ticks:0,m65354:0,m65355:0,m65344:0});
  await expect(page.locator('.bg-view')).toHaveCount(1);
  expect(requests).toHaveLength(offline?0:1);
});
