const {test,expect}=require('@playwright/test');
const {readState:read}=require('./helpers/state');
const fs=require('node:fs/promises');
test('JOYP matrix, selection writes, falling edges and frozen state',async({page})=>{
  const cases=JSON.parse(await fs.readFile('dist/tests/joypad/cases.json','utf8'));
  await page.goto('/tests/joypad/matrix.html');
  const rows=await page.locator('.case').evaluateAll(nodes=>nodes.map(el=>{
    const s=getComputedStyle(el);return Object.fromEntries(['joypad-read','joypad-read-request','joypad-write-request','result-m65280','result-joypad-lines'].map(n=>[n,Number(s.getPropertyValue('--'+n))]));
  }));
  const low=(selection,pressed)=>15&~(((selection&1)?0:pressed&15)|((selection&2)?0:pressed>>4));
  const edge=(old,next)=>Number(Boolean(old&~next&15));
  expect(rows.length).toBe(cases.length);
  for(let i=0;i<cases.length;i++){
    const c=cases[i],r=rows[i],before=low(c.select,c.held),selection=c.writing&&!c.frozen?(c.write>>4)&3:c.select,after=low(selection,c.held);
    expect(r,`case ${i}`).toEqual({'joypad-read':192+c.select*16+before,'joypad-read-request':c.frozen?0:edge(c.old,before),'joypad-write-request':c.writing&&!c.frozen?edge(before,after):0,'result-m65280':c.frozen?192+c.select*16+c.old:192+selection*16+after,'result-joypad-lines':c.frozen?c.old:after});
  }
});
test('CPU JOYP reads select both groups and ignore low write bits',async({page})=>{
  await page.goto('/tests/joypad/portable/');await page.locator('.power-switch').click();
  expect(await read(page,['ticks','halted','fault','m49152','m49153','m49154','m49155','m65280','m65295'])).toEqual({ticks:17,halted:1,fault:0,m49152:234,m49153:214,m49154:194,m49155:255,m65280:255,m65295:240});
});
for(const mode of ['automatic','streaming'])test(`native joypad buttons wake HALT in ${mode}`,async({page},info)=>{
  test.skip(mode==='streaming'&&info.project.name==='webkit-mobile','Streaming requires CSS if()');test.setTimeout(600000);
  await page.goto(`/tests/joypad/${mode}/`);
  expect(await page.locator('input').count()).toBe(9);
  expect(await page.locator('.scroll-memory').count()).toBe(16801);
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['ticks','halted','fault']),{timeout:180000,intervals:[1000,5000]}).toEqual({ticks:12,halted:1,fault:0});
  await page.locator('label[for="joy-right"]').click();
  await expect.poll(()=>read(page,['joypad-held','joypad-lines','ticks','m49154']),{timeout:180000,intervals:[1000,5000]}).toEqual({'joypad-held':1,'joypad-lines':15,ticks:12,m49154:0});
  await page.locator('label[for="joy-right"]').click();
  await expect.poll(()=>read(page,['joypad-held']),{timeout:180000,intervals:[1000,5000]}).toEqual({'joypad-held':0});
  // Actual native keyboard activation of the checkbox, never a state write.
  await page.locator('#joy-a').focus();await page.keyboard.press('Space');
  await expect.poll(()=>read(page,['m49152','m49154','halted','fault']),{timeout:180000,intervals:[1000,5000]}).toEqual({m49152:222,m49154:1,halted:1,fault:0});
  await page.locator('.power-switch').click();
  const paused=await read(page,['ticks','pc','m49152','m49154','joypad-held']);
  await page.locator('label[for="joy-b"]').click();
  expect(await read(page,Object.keys(paused))).toEqual(paused);
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['m49152','m49154','halted','fault']),{timeout:180000,intervals:[1000,5000]}).toEqual({m49152:220,m49154:2,halted:1,fault:0});
  await page.locator('label[for="joy-a"]').click();await page.locator('label[for="joy-b"]').click();
  await expect.poll(()=>read(page,['joypad-held','joypad-lines']),{timeout:180000,intervals:[1000,5000]}).toEqual({'joypad-held':0,'joypad-lines':15});
  expect((await read(page,['m49154'])).m49154).toBe(2);
  await page.locator('label[for="joy-start"]').click();
  await expect.poll(()=>read(page,['m49152','m49154']),{timeout:180000,intervals:[1000,5000]}).toEqual({m49152:215,m49154:3});
});
async function save(page,expected){
  let count=0;
  const copyKeys=['copy-index','copy-remaining','bank-phase'];
  let before=await read(page,copyKeys,'.checkpoint-select');
  while(true){
    if(!before['copy-remaining'])break;
    expect(count++).toBeLessThan(256);
    if(count%16===0)console.log(`Saved ${count} joypad checkpoint bits`);
    await page.locator(`.bank${1-before['bank-phase']}.copy-${before['copy-index']}`).click({timeout:30000});
    let after;
    await expect.poll(async()=>{
      after=await read(page,copyKeys,'.checkpoint-select');
      return after['copy-remaining'];
    }).toBe(before['copy-remaining']-1);
    expect(await read(page,Object.keys(expected))).toEqual(expected);
    // Reuse this verified selector snapshot; the source check is read-only.
    before=after;
  }
  // This native commit evaluates a full CPU batch. Shared WebKit CI exceeded
  // 30 seconds after the button became actionable; keep a bounded render budget.
  await page.locator('.commit-control label').click({timeout:120000});
}
test('manual input is retained without replay while saving bits',async({page})=>{
  // Bound real copying separately from each native action; hidden controls fail quickly.
  test.setTimeout(1200000);
  await page.goto('/tests/joypad/checkpoint/');
  expect(await page.locator('input').count()).toBe(267718);
  await page.locator('.power-switch').click();
  const first={ticks:12,pc:354,m49152:0,m49154:0};
  expect(await read(page,Object.keys(first))).toEqual(first);
  await page.locator('label[for="joy-a"]').click();
  expect(await read(page,Object.keys(first))).toEqual(first);
  await save(page,first);
  const second={ticks:18,pc:360,m49152:222,m49154:1};
  expect(await read(page,Object.keys(second))).toEqual(second);
  await page.locator('label[for="joy-b"]').click();
  expect(await read(page,Object.keys(second))).toEqual(second);
  await save(page,second);
  expect(await read(page,['ticks','pc','m49152','m49154','fault'])).toEqual({ticks:25,pc:360,m49152:220,m49154:2,fault:0});
});
for(const decoder of ['math','native'])test(`JOYP CPU edge and atomic bus contracts with ${decoder}`,async({page},info)=>{
  test.skip(decoder==='native'&&info.project.name==='webkit-mobile','Native CSS if() is Chromium-only');
  const cases=JSON.parse(await fs.readFile('dist/tests/joypad/cpu-cases.json','utf8'));
  await page.goto(`/tests/joypad/${decoder}.html`);await page.locator('#power').check({timeout:30000});
  for(const c of cases)expect(await read(page,Object.keys(c.expect),'#'+c.name),c.name).toEqual(c.expect);
});
test('downloaded input cartridge runs offline and resets native controls',async({page},info)=>{
  test.setTimeout(360000);
  const {pathToFileURL}=require('node:url');
  const rom=await fs.readFile('dist/tests/joypad/input.gb');
  await page.goto('/convert/');await page.locator('#rom').setInputFiles({name:'input.gb',mimeType:'application/octet-stream',buffer:rom});
  await page.locator('#mode').selectOption('automatic');
  const pending=page.waitForEvent('download');await page.locator('button[value="download"]').click();
  const file=info.outputPath('input.html');await(await pending).saveAs(file);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.goto(pathToFileURL(file).href);await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['ticks','halted']),{timeout:180000,intervals:[1000,5000]}).toEqual({ticks:12,halted:1});
  const button=page.locator('label[for="joy-a"]');if(info.project.name.endsWith('mobile'))await button.tap();else await button.click();
  await expect.poll(()=>read(page,['m49152','m49154']),{timeout:180000,intervals:[1000,5000]}).toEqual({m49152:222,m49154:1});
  await page.setViewportSize({width:320,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await page.locator('.console').screenshot({path:info.outputPath('joypad-mobile.png')});
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  await expect(page.locator('#joy-a')).not.toBeChecked();expect(await read(page,['ticks','joypad-held'])).toEqual({ticks:0,'joypad-held':0});
  expect(await page.locator('script').count()).toBe(0);expect(requests).toEqual([]);
});
test('manual pause keeps requested input out of retained state',async({page})=>{
  test.setTimeout(180000);
  await page.goto('/tests/joypad/checkpoint/');
  await page.locator('label[for="joy-a"]').click();
  expect(await read(page,['ticks','joypad-held','m65280'])).toEqual({ticks:0,'joypad-held':0,m65280:255});
  await page.locator('.power-switch').click();
  expect(await read(page,['ticks','joypad-held','m65280'])).toEqual({ticks:12,'joypad-held':16,m65280:223});
  await page.locator('.power-switch').click();
  expect(await read(page,['ticks','joypad-held','m65280'])).toEqual({ticks:0,'joypad-held':0,m65280:255});
});
test('Joypad lab exposes controls and fits a narrow screen',async({page},info)=>{
  test.setTimeout(180000);
  await page.setViewportSize({width:320,height:844});await page.goto('/automatic/joypad/');
  await expect(page.getByRole('link',{name:'Joypad',exact:true})).toHaveAttribute('aria-current','page');
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['ticks','halted']),{timeout:120000,intervals:[1000,5000]}).toEqual({ticks:12,halted:1});
  await expect(page.locator('.halt-message .stopped')).toHaveText('WAITING');
  expect(await page.locator('.passed').count()).toBe(0);
  await page.locator('label[for="joy-a"]').click();
  await expect.poll(()=>read(page,['m49152','m49154']),{timeout:120000,intervals:[1000,5000]}).toEqual({m49152:222,m49154:1});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await page.locator('.console').screenshot({path:info.outputPath('joypad-lab-mobile.png')});
});
