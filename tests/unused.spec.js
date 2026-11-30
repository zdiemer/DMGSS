const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');

async function upload(page,code){
  await page.goto('/convert/');
  await page.locator('#rom').setInputFiles({name:'unused-bus.bin',mimeType:'application/octet-stream',buffer:Buffer.from(code)});
  await page.locator('#format').selectOption('raw');
  await page.locator('#mode').selectOption('portable');
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
  await page.locator('.power-switch').click();
}

for(let first=0xA0;first<0x100;first+=24)test(`unused DMG bytes ${first.toString(16)} read zero after writes`,async({page})=>{
  const code=[0x3E,42,0xEA,0x9F,0xFE];
  const expected={ticks:99,pc:256+5+24*11+1,a:0,m65183:42,halted:1,fault:0};
  for(let low=first;low<first+24;low++){
    code.push(0x3E,low,0xEA,low,0xFE,0xFA,low,0xFE,0xEA,low,0xC0);
    expected['m'+(0xC000+low)]=0;
  }
  code.push(0x76);await upload(page,code);
  expect(await read(page,Object.keys(expected))).toEqual(expected);
});

for(const item of [
  {name:'word store discards only the unused half',code:[0x31,0x34,0x12,0x08,0x9F,0xFE,0xFA,0xA0,0xFE,0x76],expect:{ticks:4,pc:266,a:0,m65183:52,halted:1,fault:0}},
  {name:'push and pop preserve the real OAM lane',code:[0x31,0xA1,0xFE,0x01,0x34,0x12,0xC5,0xD1,0x76],expect:{ticks:5,pc:265,sp:65185,d:0,e:52,m65183:52,halted:1,fault:0}},
  {name:'CB writes are ignored and BIT still updates flags',code:[0x21,0xA0,0xFE,0xCB,0xC6,0xCB,0x46,0x7E,0x76],expect:{ticks:5,pc:265,a:0,f:160,halted:1,fault:0}},
  {name:'word store crosses unused bus into JOYP',code:[0x31,0x55,0x20,0x08,0xFF,0xFE,0xFA,0xFF,0xFE,0x47,0xF0,0,0x76],expect:{ticks:6,pc:269,a:239,b:0,m65280:239,halted:1,fault:0}},
])test(item.name,async({page})=>{
  await upload(page,item.code);
  expect(await read(page,Object.keys(item.expect))).toEqual(item.expect);
});

test('startup clear crosses the unused bus and clears all real OAM',async({page})=>{
  test.setTimeout(600000);
  await page.goto('/tests/unused/sweep/');await page.locator('.power-switch').click();
  const expected={ticks:772,pc:268,h:253,l:255,b:0,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:480000,intervals:[1000,5000]}).toEqual(expected);
  const keys=Array.from({length:160},(_,i)=>'m'+(0xFE00+i));
  expect(await read(page,keys)).toEqual(Object.fromEntries(keys.map(k=>[k,0])));
});

for(const mode of ['portable','automatic','checkpoint','streaming'])test(`unused bus keeps OAM distinct across ${mode} storage`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires Chromium');
  test.setTimeout(mode==='streaming'?1200000:900000);page.setDefaultTimeout(120000);
  await page.goto(`/tests/unused/${mode}/`);
  const requests=[];page.on('request',r=>requests.push(r.url()));
  await page.locator('.power-switch').click();
  if(mode==='checkpoint'){
    const before={ticks:128,pc:387,a:42,m65183:42,halted:0,fault:0};
    expect(await read(page,Object.keys(before))).toEqual(before);
    let saves=0;
    for(;;){
      const state=await read(page,['copy-index','copy-remaining','bank-phase'],'.checkpoint-select');
      if(!state['copy-remaining'])break;
      expect(saves++).toBeLessThan(100);
      await page.locator(`.bank${1-state['bank-phase']}.copy-${state['copy-index']}`).click();
      expect(await read(page,Object.keys(before))).toEqual(before);
    }
    await page.locator('.commit-control label').click();
  }
  const expected=mode==='portable'?{ticks:128,pc:387,a:42,b:0,m65183:42,halted:0,fault:0}:{ticks:133,pc:398,a:42,b:0,m65183:42,halted:1,fault:0};
  await expect.poll(()=>read(page,Object.keys(expected)),{timeout:mode==='streaming'?900000:600000,intervals:[1000,5000]}).toEqual(expected);
  expect(await page.locator('.memory-b0-m65184').count()).toBe(0);
  expect(requests).toEqual([]);expect(await page.locator('script').count()).toBe(0);
});
