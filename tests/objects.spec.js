const {test,expect}=require('@playwright/test');
const {pixels}=require('./helpers/png');
const fs=require('node:fs/promises');
const colors=[[177,195,126],[139,175,98],[82,117,71],[49,69,44]];

test('fractional sprite sizes keep opaque rows opaque',async({page})=>{
  for(let n=0;n<4;n++){
    await page.goto(`/tests/objects/scaled-${n}.html`);
    const im=pixels(await page.locator('.obj').first().screenshot());
    const errors=[];
    for(let y=1;y<im.height-1;y++)for(let x=1;x<im.width-1;x++){
      const actual=im.at(x,y);
      if(actual.some((v,k)=>v!==colors[3][k])&&errors.length<8)errors.push({x,y,actual});
    }
    expect(errors,`scaled ${n}`).toEqual([]);
  }
});

// Independent pixel oracle over raw memory inputs. Selection, priority and
// palette ordering follow Pan Docs OAM.md; no generated CSS is inspected.
function expectedPixel(vram,c,x,y){
  if(!(c.lcdc&128))return [212,222,170];
  const bitplane=(tile,row,column)=>{
    const a=tile*16+row*2,bit=7-column;
    return ((vram[a]>>bit)&1)|(((vram[a+1]>>bit)&1)<<1);
  };
  let bg=0,shade=0;
  if(c.lcdc&1){
    const window=!!(c.lcdc&32)&&x>=c.wx-7&&y>=c.wy;
    const xx=window?x-c.wx+7:(x+c.sx)&255,yy=window?y-c.wy:(y+c.sy)&255;
    const map=(c.lcdc&(window?64:8))?0x1C00:0x1800;
    let tile=vram[map+(yy>>3)*32+(xx>>3)];
    if(!(c.lcdc&16)&&tile<128)tile+=256;
    bg=bitplane(tile,yy&7,xx&7);shade=(c.bgp>>(2*bg))&3;
  }
  if(c.lcdc&2){
    const height=(c.lcdc&4)?16:8;
    const selected=c.objects.map((o,i)=>({o,i})).filter(({o})=>y>=o[0]-16&&y<o[0]-16+height).slice(0,10);
    selected.sort((a,b)=>a.o[1]-b.o[1]||a.i-b.i);
    for(const {o:[oy,ox,index,flags]} of selected){
      if(x<ox-8||x>=ox)continue;
      let row=y-oy+16,column=x-ox+8;
      if(flags&64)row=height-1-row;
      if(flags&32)column=7-column;
      const tile=(height===16?index&254:index)+(row>>3);
      const id=bitplane(tile,row&7,column);
      if(!id)continue;
      if(!(flags&128)||!bg)shade=((flags&16?c.obp1:c.obp0)>>(2*id))&3;
      break;
    }
  }
  return colors[shade];
}

test('object pixels obey flips, palettes, line selection and two-stage priority',async({page})=>{
  test.setTimeout(600000);
  const {vram,cases}=JSON.parse(await fs.readFile('dist/tests/objects/cases.json','utf8'));
  for(const [n,c] of cases.entries()){
    await page.goto(`/tests/objects/view-${n}.html`);
    expect(await page.locator('script').count()).toBe(0);
    const png=await page.locator('.bg-view').screenshot(),image=pixels(png);
    if(c.name==='all-40')await fs.writeFile(test.info().outputPath('objects-all40.png'),png);
    expect([image.width,image.height]).toEqual([160,144]);
    const errors=[];
    for(let y=0;y<144;y++)for(let x=0;x<160;x++){
      const expected=expectedPixel(vram,c,x,y),actual=image.at(x,y);
      if(actual.some((v,k)=>v!==expected[k])&&errors.length<8)errors.push({x,y,actual,expected});
    }
    expect(errors,c.name).toEqual([]);
  }
});
