import {build} from 'esbuild'; import fs from 'fs'; import {fileURLToPath} from 'url'; const G=fileURLToPath(new URL(process.env.VIVO||'../vivo',import.meta.url)),N=fileURLToPath(new URL('./node_modules',import.meta.url));
// junta o andar num arquivo só (vivo/andar.js), a vila dentro: node monta.mjs [dev]
await build({entryPoints:[G+'/src/entra.js'],outfile:G+'/andar.js',bundle:true,format:'esm',minify:process.argv[2]!=='dev',target:'es2022',nodePaths:[N],alias:{ecos:process.env.ECOS||G+'/src/ecos_vazio.js',mundo:G+'/src'},logLevel:'warning'});
fs.mkdirSync(G+'/lib',{recursive:true}); for(const f of ['basis_transcoder.js','basis_transcoder.wasm']) fs.copyFileSync(`${N}/three/examples/jsm/libs/basis/${f}`,`${G}/lib/${f}`);
