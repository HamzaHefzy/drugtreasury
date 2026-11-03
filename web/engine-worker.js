/* The hosted demo executes the backend's exact Python source in an isolated worker. */
let python;
const ready=(async()=>{
  importScripts('https://cdn.jsdelivr.net/pyodide/v0.29.5/full/pyodide.js');
  const [runtime,response]=await Promise.all([loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.29.5/full/'}),fetch('/engine.json')]);
  if(!response.ok)throw Error('Engine source unavailable.');
  python=runtime;const sources=await response.json();python.FS.mkdirTree('/app/drugtreasury');
  for(const [name,text] of Object.entries(sources))python.FS.writeFile('/app/drugtreasury/'+name,text);
  python.runPython('import sys, json\nsys.path.insert(0,"/app")\nfrom drugtreasury.algorithm import evaluate\nfrom drugtreasury.portfolio import plan_portfolio');
  self.postMessage({ready:true});
})();
ready.catch(()=>self.postMessage({fatal:true,error:'Python runtime could not load.'}));
self.onmessage=async({data:{id,op,input}})=>{try{await ready;if(!['evaluate','portfolio'].includes(op))throw Error('Unknown operation.');python.globals.set('_input_json',JSON.stringify(input));const output=python.runPython(`json.dumps(${op==='evaluate'?'evaluate':'plan_portfolio'}(json.loads(_input_json)))`);self.postMessage({id,result:JSON.parse(output)});}catch(e){self.postMessage({id,error:'Check the amounts and required inputs. '+String(e.message).split('\n').slice(-2).join(' ')});}};
