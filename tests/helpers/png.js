// Decode browser screenshot RGB/RGBA pixels without adding a runtime dependency.
const {inflateSync}=require('node:zlib');
function pixels(png){
  let width,height,channels;const chunks=[];
  for(let offset=8;offset<png.length;){
    const length=png.readUInt32BE(offset),type=png.toString('ascii',offset+4,offset+8),data=png.subarray(offset+8,offset+8+length);
    if(type==='IHDR'){
      width=data.readUInt32BE(0);height=data.readUInt32BE(4);channels=data[9]===6?4:data[9]===2?3:0;
      if(data[8]!==8||!channels||data[12])throw Error('Expected non-interlaced 8-bit RGB(A) screenshot');
    }
    if(type==='IDAT')chunks.push(data);
    offset+=length+12;
  }
  const raw=inflateSync(Buffer.concat(chunks)),stride=width*channels,decoded=Buffer.alloc(height*stride);
  for(let y=0;y<height;y++){
    const filter=raw[y*(stride+1)];
    for(let x=0;x<stride;x++){
      const index=y*stride+x,left=x>=channels?decoded[index-channels]:0,up=y?decoded[index-stride]:0,corner=y&&x>=channels?decoded[index-stride-channels]:0;
      let predictor=0;
      if(filter===1)predictor=left;
      else if(filter===2)predictor=up;
      else if(filter===3)predictor=Math.floor((left+up)/2);
      else if(filter===4){const p=left+up-corner,a=Math.abs(p-left),b=Math.abs(p-up),c=Math.abs(p-corner);predictor=a<=b&&a<=c?left:b<=c?up:corner;}
      else if(filter!==0)throw Error(`Unsupported PNG filter ${filter}`);
      decoded[index]=(raw[y*(stride+1)+1+x]+predictor)&255;
    }
  }
  return {width,height,at:(x,y)=>[...decoded.subarray((y*width+x)*channels,(y*width+x)*channels+3)]};
}
module.exports={pixels};
