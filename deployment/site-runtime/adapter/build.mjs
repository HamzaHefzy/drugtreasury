import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import { createHash } from 'node:crypto';
import { sites } from '../scripts/vite/sites-vite-plugin.ts';
const root=fileURLToPath(new URL('..',import.meta.url));
const output=path.join(root,'dist');
await fs.rm(output,{recursive:true,force:true});await fs.mkdir(path.join(output,'server'),{recursive:true});
await fs.cp(path.join(root,'retained/nitro'),path.join(output,'server/nitro'),{recursive:true});
await fs.rm(path.join(output,'server/nitro/wrangler.json'));
await fs.cp(path.join(root,'retained/public'),path.join(output,'client'),{recursive:true});
async function files(dir,prefix=''){let result=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){const name=path.join(prefix,e.name);if(e.isDirectory())result.push(...await files(path.join(dir,e.name),name));else if(e.isFile())result.push(name);else throw Error('Special files unsupported');}return result;}
const collisions=[];
const reviewedDifferences=new Set(['clinic-meeting-data-request.md','engine-manifest.json','engine-worker.js','engine.json','model-research.md','supplier-procedure-guide.md']);
for(const name of await files(path.join(root,'retained/client'))){const target=path.join(output,'client',name),incoming=await fs.readFile(path.join(root,'retained/client',name));try{const previous=await fs.readFile(target);if(!previous.equals(incoming)&&!reviewedDifferences.has(name))throw Error('Unreviewed asset collision: '+name);collisions.push({path:name,identical:previous.equals(incoming),selected:'regenerated_public_demo'});continue;}catch(e){if(e.code!=='ENOENT')throw e;}await fs.mkdir(path.dirname(target),{recursive:true});await fs.writeFile(target,incoming);}
const publicPaths=(await files(path.join(output,'client'))).map(x=>'/'+x.split(path.sep).join('/')).sort();
await fs.copyFile(path.join(root,'adapter/worker.js'),path.join(output,'server/index.js'));
await fs.writeFile(path.join(output,'server/public-paths.js'),'export const publicPaths = '+JSON.stringify(publicPaths)+';\n');
await fs.writeFile(path.join(output,'server/wrangler.json'),JSON.stringify({main:'index.js',compatibility_date:'2026-11-01',compatibility_flags:['nodejs_compat'],no_bundle:true,rules:[{type:'ESModule',globs:['**/*.mjs','**/*.js']}],assets:{binding:'ASSETS',directory:'../client',not_found_handling:'none',html_handling:'none',run_worker_first:true}},null,2)+'\n');
await fs.writeFile(path.join(root,'adapter/build-marker.js'),'export const retainedRuntimePrototype = true;\n');
await build({root,configFile:false,plugins:[sites({mockAuth:false})],build:{write:false,emptyOutDir:false,rollupOptions:{input:path.join(root,'adapter/build-marker.js')}}});
if((await files(output)).some(x=>x.startsWith('.openai/drizzle/')||x.endsWith('.sql')))throw Error('Unexpected database migrations');
const manifest=JSON.parse(await fs.readFile(path.join(output,'.openai/hosting.json'),'utf8'));
if(manifest.static||manifest.project_id!=='appgprj_6ae95dfab4988191b2592fdb4be9c359')throw Error('Invalid retained Site manifest');
await fs.mkdir(path.join(root,'outputs'),{recursive:true});
await fs.writeFile(path.join(root,'outputs/build-report.json'),JSON.stringify({localOnly:true,buildInput:'retained compiled Nitro snapshot; no framework recompilation',sitesPluginExecuted:true,publicFiles:publicPaths.length,collisions,engineSha256:createHash('sha256').update(await fs.readFile(path.join(output,'client/engine.json'))).digest('hex')},null,2)+'\n');
console.log('Local retained Worker artifact built with Sites metadata integration.');
