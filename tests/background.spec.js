const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pixels}=require('./helpers/png');
const fs=require('node:fs/promises');
const {pathToFileURL}=require('node:url');
const colors=[[177,195,126],[139,175,98],[82,117,71],[49,69,44]];
for(const decoder of ['math','native'])test(`scroll registers and adjacent bus lanes with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','CSS if() requires Chromium');
  test.setTimeout(300000);
  await page.goto(`/tests/background/${decoder}.html`);await page.locator('#power').check();
  const cases=JSON.parse(await fs.readFile('dist/tests/background/cases.json','utf8'));
  for(const c of cases)expect(await read(page,Object.keys(c.expect),`[id="${c.name}"]`),c.name).toEqual(c.expect);
});
test('every background pixel follows map, signed tile data, scroll wrap and BGP',async({page})=>{
  test.setTimeout(300000);
  const views=JSON.parse(await fs.readFile('dist/tests/background/views.json','utf8'));
  for(const [n,[sx,sy,lcdc,palette]] of views.entries()){
    await page.goto(`/tests/background/view-${n}.html`);
    const image=pixels(await page.locator('.bg-view').screenshot());
    expect([image.width,image.height]).toEqual([160,144]);
    const errors=[];
    for(let y=0;y<144;y++)for(let x=0;x<160;x++){
      const xx=(x+sx)&255,yy=(y+sy)&255,i=(yy>>3)*32+(xx>>3),bank=(lcdc>>3)&1;
      let tile=(i*37+bank*61+(i>>5)*17)&255;
      if(!(lcdc&16)&&tile<128)tile+=256;
      const row=yy&7,bit=7-(xx&7),lo=((tile*7+row*19)^0xA5^((tile>>8)*101))&255,hi=((tile*13+row*29)^0x3C^((tile>>8)*43))&255;
      const id=((lo>>bit)&1)|(((hi>>bit)&1)<<1);
      const expected=!(lcdc&128)?[212,222,170]:!(lcdc&1)?colors[0]:colors[(palette>>(2*id))&3];
      const actual=image.at(x,y);
      if(actual.some((v,c)=>v!==expected[c])&&errors.length<8)errors.push({x,y,actual,expected});
    }
    expect(errors,`view ${n}`).toEqual([]);
  }
});
test('fractional sizes and page origins keep every background pixel opaque',async({page})=>{
  test.setTimeout(120000);
  for(let n=0;n<4;n++){
    await page.goto(`/tests/background/scaled-${n}.html`);
    const im=pixels(await page.locator('.bg-view').screenshot());
    const errors=[];
    // Cropping a fractional outer edge can include the page outside the view.
    for(let y=1;y<im.height-1;y++)for(let x=1;x<im.width-1;x++){
      const actual=im.at(x,y);
      if(actual.some((v,c)=>v!==colors[3][c])&&errors.length<8)errors.push({x,y,actual});
    }
    expect(errors,`scaled view ${n}`).toEqual([]);
  }
});
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`background ROM draws and retains scrolling in ${mode}`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  // Native bit saves take ~18 minutes locally and exceed 35 on shared Chromium
  // runners. Keep every save and immutability assertion; allow runner headroom.
  test.setTimeout(mode==='checkpoint'?3600000:900000);
  page.setDefaultTimeout(120000);page.setDefaultNavigationTimeout(180000);
  await page.goto(mode==='streaming'?'/background/':`/${mode}/background/`);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  const powerBox=await page.locator('.power-switch').boundingBox();
  const powerPoint={x:powerBox.x+powerBox.width/2,y:powerBox.y+powerBox.height/2};
  await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    const before={ticks:128,pc:493,m65346:0,m65347:0,m65344:145,m65351:228};
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0,point;
    while(true){
      const copy=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!copy['copy-remaining'])break;
      expect(saves++).toBeLessThan(400);
      const label=page.locator(`.bank${1-copy['bank-phase']}.copy-${copy['copy-index']}`);
      if(saves===1){await label.locator('a').focus();await page.keyboard.press('Enter');await page.keyboard.press('Space');}
      else{
        if(!point){await label.scrollIntoViewIfNeeded();const box=await label.boundingBox();expect(box).not.toBeNull();point={x:box.x+box.width/2,y:box.y+box.height/2};}
        if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(point.x,point.y);else await page.mouse.click(point.x,point.y);
      }
      await expect.poll(async()=>(await read(page,['copy-remaining'],'.checkpoint-select'))['copy-remaining']).toBe(copy['copy-remaining']-1);
      expect(await read(page,Object.keys(before))).toEqual(before);
      if(saves%32===0)console.log(`Background checkpoint: ${saves} native saves, ${copy['copy-remaining']-1} remaining`);
    }
    await page.locator('.commit-control label').click();
  }
  const expected=mode==='portable'?{ticks:128,pc:493,m65346:0,m65347:0,halted:0,fault:0}:{ticks:133,pc:502,m65346:251,m65347:253,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:mode==='streaming'?600000:180000,intervals:[1000,5000]}).toEqual(expected);
  // HALT keeps LCD timing active; pause through native input after observing it.
  if(mode==='automatic'||mode==='streaming'){
    if(info.project.name.endsWith('mobile'))await page.touchscreen.tap(powerPoint.x,powerPoint.y);
    else await page.mouse.click(powerPoint.x,powerPoint.y);
  }
  const memory={m65344:145,m65351:228,m39108:1,...Object.fromEntries(Array.from({length:32},(_,i)=>[`m${32768+i}`,i<16?(i%2?0:85):255]))};
  expect(await read(page,Object.keys(memory))).toEqual(memory);
  expect(await read(page,['bg-map-index'],'.bg-view > .bg-cell:first-child')).toEqual({'bg-map-index':mode==='portable'?0:1023});
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
  expect(await page.locator('.cartridges [aria-current=page]').textContent()).toBe('Background');
  if(mode==='automatic'){
    await expect(page.locator('.bg-view')).toBeVisible();
    const phase=await read(page,['lcd-line','lcd-dot']);
    const toggle=()=>info.project.name.endsWith('mobile')?page.touchscreen.tap(powerPoint.x,powerPoint.y):page.mouse.click(powerPoint.x,powerPoint.y);
    await toggle();
    await expect(page.locator('.tile-preview')).toBeHidden();
    await expect.poll(()=>read(page,['lcd-line','lcd-dot']),{timeout:180000,intervals:[1000,5000]}).not.toEqual(phase);
    await toggle();
    expect(await read(page,['ticks','m65346','m65347',...Object.keys(memory)])).toEqual({ticks:133,m65346:251,m65347:253,...memory});
    await expect(page.locator('.bg-view')).toBeVisible();
  }
  await page.setViewportSize({width:320,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await expect(page.locator('.bg-view')).toBeVisible();
  await page.screenshot({path:info.outputPath('background.png'),fullPage:true});
});
for(const offline of [false,true])test(`converted background runs ${offline?'offline':'online'} and preserves display selection`,async({page},info)=>{
  test.setTimeout(300000);
  const buffer=Buffer.from([0x31,255,255,0x08,0,0x90,0x3E,228,0xE0,0x47,0x3E,255,0xE0,0x42,0xE0,0x43,0x3E,137,0xE0,0x40,0x76]);
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'background.bin',mimeType:'application/octet-stream',buffer});
  await page.locator('#format').selectOption('raw');await page.locator('#display').selectOption('background');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('background.html');await (await pending).saveAs(file);await page.goto(pathToFileURL(file).href);
  }else await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.locator('.power-switch').click();
  const expected={ticks:10,pc:277,m65346:255,m65347:255,m65344:137,m65351:228,m36864:255,m36865:255,halted:1,fault:0};
  expect(await read(page,Object.keys(expected))).toEqual(expected);
  expect(await page.locator('.bg-tile-address').first().evaluate(el=>getComputedStyle(el).getPropertyValue('--bg-tile'))).toBe('256');
  const paints=await page.locator('.bg-view > .bg-cell .bg-paint').evaluateAll(nodes=>nodes.map(el=>{const s=getComputedStyle(el);return [s.getPropertyValue('--bg-row0'),s.getPropertyValue('--bg-row7')]}));
  expect(paints).toEqual(Array.from({length:399},()=>['65535','0']));
  expect(requests).toEqual([]);expect(await page.locator('script,.passed').count()).toBe(0);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','m65344','m65346','m65347'])).toEqual({ticks:0,m65344:0,m65346:0,m65347:0});
  await expect(page.locator('.bg-view')).toHaveCount(1);
  if(offline)expect(requests).toEqual([]);
  else expect(requests).toHaveLength(1);
});
