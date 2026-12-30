// texturas -> KTX2 (cor e aspereza em ETC1S; relevo das superfícies grandes em UASTC)
import {encodeToKTX2} from 'ktx2-encoder'; import sharp from 'sharp'; import fs from 'fs';
const [,,ent,sai,k,n]=process.argv, L=fs.readdirSync(ent).filter(f=>f.endsWith('.png')).sort().filter((_,i)=>i%n==k); fs.mkdirSync(sai,{recursive:true});
const FINO=/^t_|^n_(rough_wood_2048|wood_shutter|rock_boulder|rock_surface|wood_table_large)|chao[02]_n|^rua_n|cobblestone|red_bricks_04_2048/; let b=0;
for(const f of L){ const d=sai+'/'+f.replace('.png','.ktx2'); if(fs.existsSync(d)&&fs.statSync(d).mtimeMs>fs.statSync(ent+'/'+f).mtimeMs) continue;
 const nor=/_n\.png$|^n_|livro_n/.test(f), arm=/_a\.png$|^a_|livro_a/.test(f), placa=/^placa/.test(f), fino=FINO.test(f);
 const img=sharp(fs.readFileSync(ent+'/'+f)); const m=await img.metadata(), W=Math.max(4,m.width&~3), H=Math.max(4,m.height&~3);
 const u=await encodeToKTX2(new Uint8Array(fs.readFileSync(ent+'/'+f)),{isUASTC:fino,needSupercompression:fino,qualityLevel:nor||placa?200:arm?90:160,compressionLevel:1,isPerceptual:!nor&&!arm,isSetKTX2SRGBTransferFunc:!nor&&!arm&&!placa,isNormalMap:nor,generateMipmap:true,isKTX2File:true,
  imageDecoder:async x=>{const {data,info}=await sharp(x).resize(W,H,{fit:'fill'}).ensureAlpha().raw().toBuffer({resolveWithObject:true}); return {data:new Uint8Array(data),width:info.width,height:info.height}}});
 fs.writeFileSync(d,u); b+=u.length }
console.log(k,L.length,(b/1e6).toFixed(1)+' MB');
