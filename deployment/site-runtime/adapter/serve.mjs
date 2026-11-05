// Local workerd preview only. No credentials, .env loading or native Sites calls.
import path from 'node:path';import {fileURLToPath} from 'node:url';
import {localRuntime} from './runtime.mjs';
const root=fileURLToPath(new URL('..',import.meta.url));
const artifact=process.argv[2]?path.resolve(process.argv[2]):path.join(root,'dist');
const {mf}=await localRuntime(artifact,{port:8770});
let closing=false;
async function close(){if(closing)return;closing=true;await mf.dispose();process.exitCode=0;}
process.once('SIGINT',close);process.once('SIGTERM',close);
try{const url=await mf.ready;console.log('Local workerd preview: '+url.toString());console.log('No platform access guard is simulated. Server outbound disabled; browser retains existing public client configuration.');}
catch(error){await mf.dispose();throw error;}
