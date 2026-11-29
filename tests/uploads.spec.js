const {test,expect}=require('@playwright/test');
const {execFileSync}=require('node:child_process');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs/promises');
const {readState:read}=require('./helpers/state');

for(const offline of [false,true])test(`ZIP upload above the former size cap runs ${offline?'offline':'online'} and resets`,async({page},info)=>{
  test.setTimeout(300000);
  const rom=await (await page.request.get('/convert/sample.gb')).body();
  const buffer=execFileSync('python3',['-c',`
import io,sys,zipfile
out=io.BytesIO()
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as archive:
 archive.writestr('nested/SAMPLE.GB',sys.stdin.buffer.read())
 archive.writestr('readme.dat',bytes(1024*1024))
sys.stdout.buffer.write(out.getvalue())
`],{input:rom,maxBuffer:2*1024*1024});
  expect(buffer.length).toBeGreaterThan(196608);
  await page.goto('/convert/');
  expect(await page.locator('#rom').getAttribute('accept')).toContain('.zip');
  await page.locator('#rom').setInputFiles({name:'sample.zip',mimeType:'application/zip',buffer});
  await page.locator('#mode').selectOption(offline?'portable':'automatic');
  if(offline){
    const pending=page.waitForEvent('download');await page.locator('button[value=download]').click();
    const file=info.outputPath('sample.html');await (await pending).saveAs(file);
    const html=await fs.readFile(file,'utf8');
    expect(html).not.toContain('action="/convert/"');
    await page.goto(pathToFileURL(file).href);
  }else{
    await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('button[value=open]').click()]);
    expect(await page.locator('input[name=payload]').getAttribute('value')).toBe(rom.toString('base64url')+'='.repeat((3-rom.length%3)%3));
  }
  await expect(page.locator('.imported-name')).toHaveText('SAMPLE.GB');
  expect(await page.locator('script').count()).toBe(0);
  const requests=[];page.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  await page.locator('.power-switch').click();
  await expect.poll(()=>read(page,['ticks','pc','a','sp','halted','fault']),{timeout:90000}).toEqual({ticks:53,pc:358,a:165,sp:49216,halted:1,fault:0});
  expect(requests).toEqual([]);
  await Promise.all([page.waitForNavigation({waitUntil:'load'}),page.locator('.reset').click()]);
  expect(await read(page,['ticks','pc'])).toEqual({ticks:0,pc:256});
  await expect(page.locator('.imported-name')).toHaveText('SAMPLE.GB');
  expect(requests).toHaveLength(offline?0:1);
  await page.setViewportSize({width:320,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
