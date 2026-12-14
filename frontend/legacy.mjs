import { cpSync, existsSync, mkdirSync, rmdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const legacy=fileURLToPath(new URL('./public/legacy/',import.meta.url));
const root=fileURLToPath(new URL('../',import.meta.url));
if (!existsSync(root+'/brigadas.html')) throw new Error('Falta brigadas.html de la rama original. Ejecuta en el repo completo.');
mkdirSync(legacy,{recursive:true});
for (const [a,b] of [['brigadas.html','index.html'],['css','css'],['js','js'],['imagenes','imagenes']]) cpSync(root+'/'+a,legacy+b,{recursive:true});
