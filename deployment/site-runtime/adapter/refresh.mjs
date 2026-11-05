// Refresh local test inputs from the final reviewed build, without modifying sources.
import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';import {execFileSync} from 'node:child_process';
const root=fileURLToPath(new URL('..',import.meta.url));
const source=process.argv[2]||process.env.DRUGTREASURY_SOURCE_ROOT;
if(!source)throw Error('Pass the DrugTreasury source checkout as the first argument or DRUGTREASURY_SOURCE_ROOT');
const repo=path.resolve(source);
await fs.access(path.join(repo,'hosted/.output/server/index.mjs'));
await fs.access(path.join(repo,'drugtreasury/demo.py'));
if(repo===root)throw Error('Source checkout must differ from this retained artifact project');
for(const name of ['nitro','client','public'])await fs.rm(path.join(root,'retained',name),{recursive:true,force:true});
await fs.cp(path.join(repo,'hosted/.output/server'),path.join(root,'retained/nitro'),{recursive:true});
await fs.cp(path.join(repo,'hosted/.output/public'),path.join(root,'retained/client'),{recursive:true});
await fs.mkdir(path.join(root,'retained/public'),{recursive:true});
execFileSync('python3',['-m','drugtreasury','build-demo',path.join(root,'retained/public')],{cwd:repo,stdio:'pipe'});
console.log('Refreshed local compiled graph/assets and regenerated public demo; no source or live changes.');
