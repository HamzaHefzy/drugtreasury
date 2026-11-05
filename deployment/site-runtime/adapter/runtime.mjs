import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('..',import.meta.url));
export async function localRuntime(artifact=path.join(root,'dist'),{port=0,onExternalRequest=()=>{}}={}){
 const metadata=JSON.parse(await fs.readFile(path.join(artifact,'server/wrangler.json'),'utf8'));
 const serverRoot=path.join(artifact,'server');
 async function moduleFiles(dir){let r=[];for(const e of await fs.readdir(dir,{withFileTypes:true})){const p=path.join(dir,e.name);if(e.isDirectory())r.push(...await moduleFiles(p));else if(/\.m?js$/.test(p))r.push(p);}return r;}
 const entry=path.join(serverRoot,metadata.main);
 const modules=[entry,...(await moduleFiles(serverRoot)).filter(p=>p!==entry)].map(p=>({type:'ESModule',path:p}));
 const options=convertV4MiniflareOptions({host:'127.0.0.1',port,cf:false,defaultPersistRoot:path.join(root,'.wrangler/miniflare'),
 modules,modulesRoot:serverRoot,compatibilityDate:metadata.compatibility_date,compatibilityFlags:metadata.compatibility_flags,
 bindings:{SUPABASE_URL:'https://example.invalid',SUPABASE_PUBLISHABLE_KEY:'local-prototype-not-a-real-key'},
 outboundService:()=>{onExternalRequest();throw Error('Server outbound requests disabled in local preview; browser uses existing public configuration');},
 assets:{directory:path.resolve(artifact,'server',metadata.assets.directory),binding:'ASSETS',routerConfig:{invoke_user_worker_ahead_of_assets:true,has_user_worker:true},assetConfig:{not_found_handling:'none',html_handling:'none'}}});
 options.telemetry={enabled:false};options.enableDevRegistry=false;
 return {mf:new Miniflare(options),metadata};
}
