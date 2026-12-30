import {build} from 'esbuild'; import fs from 'fs'; import {fileURLToPath} from 'url'; const G=fileURLToPath(new URL('../vivo',import.meta.url)),N=fileURLToPath(new URL('./node_modules',import.meta.url));
// junta src/ num arquivo só (vivo/vila.js) e põe o leitor de texturas ao lado: node monta.mjs [dev]
await build({entryPoints:[G+'/src/main.js'],outfile:G+'/vila.js',bundle:true,format:'esm',minify:process.argv[2]!=='dev',target:'es2022',nodePaths:[N],logLevel:'warning'});
fs.mkdirSync(G+'/lib',{recursive:true}); for(const f of ['basis_transcoder.js','basis_transcoder.wasm']) fs.copyFileSync(`${N}/three/examples/jsm/libs/basis/${f}`,`${G}/lib/${f}`);
