// O decodificador de texturas (basis, do three) monta funções a partir de texto, e uma página com regras de segurança rígidas
// barra isso. Aqui as duas montagens viram funções comuns, com o mesmo efeito. node semeval.mjs entrada.js saida.js
import fs from 'fs'; const [,,E,D]=process.argv; let s=fs.readFileSync(E,'utf8');
const troca=(a,b)=>{ if(s.split(a).length!==2) throw Error('o trecho mudou: '+a.slice(0,60)); s=s.replace(a,()=>b) };
troca('let[args,invokerFnBody]=createJsInvoker(argTypes,isClassMethodFunc,returns,isAsync);args.push(invokerFnBody);var invokerFn=newFunc(Function,args)(...closureArgs);',
`var quantos=argCount-2;var invokerFn=function(...a){if(a.length!==quantos)throwBindingError('function '+humanName+' called with '+a.length+' arguments, expected '+quantos);var pilha=needsDestructorStack?[]:null,w=[],eu;if(isClassMethodFunc){eu=argTypes[1].toWireType(pilha,this);w.push(eu)}for(var i=0;i<quantos;++i)w.push(argTypes[i+2].toWireType(pilha,a[i]));var rv=cppInvokerFunc(cppTargetFunc,...w);if(needsDestructorStack)runDestructors(pilha);else for(var i=isClassMethodFunc?1:2;i<argTypes.length;++i)if(argTypes[i].destructorFunction!==null)argTypes[i].destructorFunction(i===1?eu:w[i-2+(isClassMethodFunc?1:0)]);if(returns)return argTypes[0].fromWireType(rv)};`);
troca('var invokerFunction=newFunc(Function,params)(...args);',
`var invokerFunction=function(obj,func,destructorsRef,args){var p=0,v=types.map(t=>{var x=t.readValueFromPointer(args+p);p+=t.argPackAdvance;return x});var rv=kind===1?new func(...v):func.call(...(kind===0?[obj]:[]),...v);if(!retType.isVoid)return emval_returnValue(retType,destructorsRef,rv)};`);
fs.writeFileSync(D,s); console.log('sem eval:',D);
