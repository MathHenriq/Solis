import {build} from 'esbuild'; import fs from 'fs'; import path from 'path'; import {fileURLToPath} from 'url'; const G=fileURLToPath(new URL('../vivo',import.meta.url)),N=fileURLToPath(new URL('./node_modules',import.meta.url));
// junta src/ num arquivo só (vivo/vila.js) e põe o leitor de texturas ao lado: node monta.mjs [dev]
// LUGAR=../../lago/vivo node monta.mjs: o mesmo motor em outro lugar. O que existe no src/ dele entra no lugar do arquivo da vila
const O=process.env.LUGAR&&path.resolve(process.env.LUGAR),L=O||G,troca={name:'lugar',setup(b){ if(O) b.onResolve({filter:/^\.\/[\w]+\.js$/},a=>{ if(!/\/vivo\/src\//.test(a.importer)) return; const f=path.join(O,'src',a.path); return fs.existsSync(f)?{path:f}:{path:path.join(G,'src',a.path)} }) }};
await build({entryPoints:[G+'/src/main.js'],outfile:O?`${O}/${path.basename(path.dirname(O))}.js`:G+'/vila.js',plugins:[troca],bundle:true,format:'esm',minify:process.argv[2]!=='dev',target:'es2022',nodePaths:[N],logLevel:'warning'});
fs.mkdirSync(L+'/lib',{recursive:true}); for(const f of ['basis_transcoder.js','basis_transcoder.wasm']) fs.copyFileSync(`${N}/three/examples/jsm/libs/basis/${f}`,`${L}/lib/${f}`);
