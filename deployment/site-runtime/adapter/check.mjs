import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
process.env.SUPABASE_URL='https://example.invalid';
process.env.SUPABASE_PUBLISHABLE_KEY='local-prototype-not-a-real-key';
let externalFetches=0;
globalThis.fetch=async()=>{externalFetches++;throw Error('External network disabled during prototype checks');};
const {default:worker}=await import('../dist/server/index.js');
const assetRoot=path.join(root,'dist/client');
const types={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml'};
const env={ASSETS:{async fetch(request){const filename=path.resolve(assetRoot,'.'+decodeURIComponent(new URL(request.url).pathname));if(!filename.startsWith(assetRoot+path.sep))return new Response('No',{status:403});try{return new Response(await fs.readFile(filename),{headers:{'content-type':types[path.extname(filename)]||'application/octet-stream'}});}catch(e){if(e.code==='ENOENT')return new Response('Missing',{status:404});throw e;}}}};
const engine=JSON.parse(await fs.readFile(path.join(assetRoot,'engine.json'),'utf8'));
const manifest=JSON.parse(await fs.readFile(path.join(assetRoot,'engine-manifest.json'),'utf8'));
for(const [name,hash] of Object.entries(manifest.source_sha256))assert.equal(createHash('sha256').update(engine[name]).digest('hex'),hash,'engine manifest '+name);
const ctx={waitUntil(promise){return promise;}};
const results=[];
for(const pathname of ['/','/demo.html','/engine-worker.js','/engine.json','/engine-manifest.json','/data-entry','/data-entry.html','/portal-entry','/portal-entry.html','/home','/home.html','/data-entry?probe=kept']){
 const response=await worker.fetch(new Request('https://prototype.invalid'+pathname),env,ctx);assert.equal(response.status,200,pathname);
 const expected=await fs.readFile(path.join(assetRoot,pathname==='/'?'index.html':pathname.split('?')[0].slice(1)+(pathname.split('?')[0].includes('.')?'':'.html')));
 assert.deepEqual(Buffer.from(await response.arrayBuffer()),expected,pathname+' byte preservation');results.push({path:pathname,status:response.status,check:'static bytes match'});
}
const assets=await fs.readdir(path.join(assetRoot,'assets'));const hashed=assets.find(x=>x.endsWith('.js'));assert.ok(hashed);
assert.equal((await worker.fetch(new Request('https://prototype.invalid/assets/'+hashed),env,ctx)).status,200);
for(const pathname of ['/login','/reset-password','/app','/app/onboarding']){
 const response=await worker.fetch(new Request('https://prototype.invalid'+pathname),env,ctx);assert.equal(response.status,200,pathname);
 assert.equal(response.headers.get('cache-control'),'private, no-store');assert.ok((await response.text()).includes('<html'),pathname+' HTML shell');
 results.push({path:pathname,status:response.status,check:'Nitro HTML shell; private no-store'});
}
for(const pathname of ['/missing.js','/assets/absent.js','/signup','/callback']){
 const response=await worker.fetch(new Request('https://prototype.invalid'+pathname),env,ctx);assert.equal(response.status,404,pathname);
 results.push({path:pathname,status:response.status,check:'real 404; no SPA fallback'});
}
assert.equal((await worker.fetch(new Request('https://prototype.invalid/'),{},ctx)).status,503,'missing ASSETS fails visibly');
assert.equal(externalFetches,0,'no live external requests');
await fs.writeFile(path.join(root,'outputs/node-check-report.json'),JSON.stringify({runtime:'Node; not workerd',externalFetches,checks:results,limitations:['No browser hydration/authentication tested','No actual ASSETS platform binding provisioned','No signup route in retained build','No hosted environment changed']},null,2)+'\n');
console.log('PASS: Node adapter routing/static bytes, Nitro HTML shells, no-store, real 404s, no external requests.');
