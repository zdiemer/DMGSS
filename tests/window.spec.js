const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const {pixels}=require('./helpers/png');
const fs=require('node:fs/promises');
const colors=[[177,195,126],[139,175,98],[82,117,71],[49,69,44]];
for(const decoder of ['math','native'])test(`window register bus contracts with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','CSS if() requires Chromium');
  test.setTimeout(300000);
  await page.goto(`/tests/window/${decoder}.html`);await page.locator('#power').check();
  const cases=JSON.parse(await fs.readFile('dist/tests/window/cases.json','utf8'));
  for(const c of cases)expect(await read(page,Object.keys(c.expect),'#'+c.name),c.name).toEqual(c.expect);
});
test('window pixels use their own origin and map over the scrolling background',async({page})=>{
  test.setTimeout(600000);
  const views=JSON.parse(await fs.readFile('dist/tests/window/views.json','utf8'));
  for(const [n,v] of views.entries()){
    await page.goto(`/tests/window/view-${n}.html`);
    const im=pixels(await page.locator('.bg-view').screenshot());
    expect([im.width,im.height]).toEqual([160,144]);
    const errors=[];
    for(let y=0;y<144;y++)for(let x=0;x<160;x++){
      const window=!!(v.lcdc&32)&&v.wx<167&&v.wy<144&&x>=v.wx-7&&y>=v.wy;
      const xx=window?x-(v.wx-7):(x+v.sx)&255, yy=window?y-v.wy:(y+v.sy)&255;
      const i=(yy>>3)*32+(xx>>3),bank=(v.lcdc>>(window?6:3))&1;
      let tile=(i*37+bank*61+(i>>5)*17)&255;
      if(!(v.lcdc&16)&&tile<128)tile+=256;
      const row=yy&7,bit=7-(xx&7);
      const lo=((tile*7+row*19)^0xA5^((tile>>8)*101))&255,hi=((tile*13+row*29)^0x3C^((tile>>8)*43))&255;
      const id=((lo>>bit)&1)|(((hi>>bit)&1)<<1);
      const expected=!(v.lcdc&128)?[212,222,170]:!(v.lcdc&1)?colors[0]:colors[(v.palette>>(2*id))&3];
      const actual=im.at(x,y);
      if(actual.some((a,c)=>a!==expected[c])&&errors.length<8)errors.push({x,y,actual,expected});
    }
    expect(errors,`view ${n}: ${JSON.stringify(v)}`).toEqual([]);
  }
});
for(const mode of ['portable','automatic','checkpoint','streaming'])test(`window registers survive ${mode} continuation`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(1200000);page.setDefaultTimeout(120000);
  await page.goto(`/tests/window/${mode}/`);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await page.locator('.power-switch').click();
  const before={ticks:128,pc:388,a:165,m65354:143,m65355:165,halted:0,fault:0};
  if(mode==='checkpoint'){
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const state=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!state['copy-remaining'])break;
      expect(saves++).toBeLessThan(160);
      await page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`).click();
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    await page.locator('.commit-control label').click();
  }
  const expected=mode==='portable'?before:{ticks:137,pc:402,a:0,b:143,c:165,m65354:0,m65355:7,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:600000,intervals:[1000,5000]}).toEqual(expected);
  if(mode==='automatic'||mode==='streaming'){
    await page.waitForTimeout(1500);
    expect(await read(page,Object.keys(expected))).toEqual(expected);
  }
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
});
