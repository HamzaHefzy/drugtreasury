import {localRuntime} from './runtime.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
const artifact=process.argv[2]?path.resolve(process.argv[2]):path.join(root,'dist');
let externalRequests=0;
const {mf,metadata}=await localRuntime(artifact,{onExternalRequest:()=>{externalRequests++;}});
const results=[];
try{
 await mf.ready;
 for(const pathname of ['/','/demo.html','/engine-worker.js','/engine.json','/engine-manifest.json','/data-entry','/data-entry.html','/portal-entry','/portal-entry.html','/home','/home.html','/data-entry?probe=kept']){
  const r=await mf.dispatchFetch('http://prototype.invalid'+pathname);if(r.status!==200)console.error('Local workerd diagnostic',pathname,r.status,(await r.clone().text()).slice(0,1400));assert.equal(r.status,200,pathname);assert.equal(r.headers.get('location'),null,'no HTML redirect loops');
  assert.deepEqual(Buffer.from(await r.arrayBuffer()),await fs.readFile(path.join(artifact,'client',pathname==='/'?'index.html':pathname.split('?')[0].slice(1)+(pathname.split('?')[0].includes('.')?'':'.html'))));
  results.push({path:pathname,status:r.status,check:'actual workerd + ASSETS byte match'});
 }
 const hashed=(await fs.readdir(path.join(artifact,'client/assets'))).find(x=>x.endsWith('.js'));
 let r=await mf.dispatchFetch('http://prototype.invalid/assets/'+hashed);assert.equal(r.status,200);results.push({path:'/assets/'+hashed,status:r.status});
 for(const pathname of ['/login','/reset-password','/app','/app/onboarding']){
  const r=await mf.dispatchFetch('http://prototype.invalid'+pathname);if(r.status!==200)console.error('Local workerd diagnostic',pathname,r.status,(await r.clone().text()).slice(0,1400));assert.equal(r.status,200,pathname);assert.equal(r.headers.get('location'),null,'no HTML redirect loops');
  assert.equal(r.headers.get('cache-control'),'private, no-store');assert.ok((await r.text()).includes('<html'));
  results.push({path:pathname,status:r.status,check:'actual workerd Nitro shell; private no-store'});
 }
 for(const pathname of ['/missing.js','/assets/absent.js','/signup','/callback']){const r=await mf.dispatchFetch('http://prototype.invalid'+pathname);assert.equal(r.status,404,pathname);results.push({path:pathname,status:r.status});}
 assert.equal(externalRequests,0);
 await fs.writeFile(path.join(root,'outputs/workerd-check-report.json'),JSON.stringify({runtime:'workerd through official Miniflare',configuredCompatibilityDate:metadata.compatibility_date,externalRequests,checks:results},null,2)+'\n');
 console.log('PASS: actual workerd/Miniflare, ASSETS bytes, Nitro shells, private no-store, 404s; no external requests.');
}finally{await mf.dispose();}
