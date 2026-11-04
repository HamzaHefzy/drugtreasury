/* Execute the same financial Python source as the backend, isolated from the UI. */
let python;
const ready=(async()=>{
 importScripts('https://cdn.jsdelivr.net/pyodide/v0.29.5/full/pyodide.js');
 const [runtime,response]=await Promise.all([loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.29.5/full/'}),fetch('/engine.json')]);
 if(!response.ok)throw Error('Engine source unavailable.');
 python=runtime;python.FS.mkdirTree('/app/drugtreasury');
 for(const [name,text] of Object.entries(await response.json()))python.FS.writeFile('/app/drugtreasury/'+name,text);
 python.runPython('import sys, json\nsys.path.insert(0,"/app")\nfrom drugtreasury.clinic_mapping import preview_clinic_csv\nfrom drugtreasury.underpayments import review_underpayments\nfrom drugtreasury.rebate_tracker import evaluate_rebates\nfrom drugtreasury.export_adapter import preview_export\nfrom drugtreasury.invoice_variance import check_invoice\nfrom drugtreasury.pilot_value import score_pilot\nfrom drugtreasury.supplier import forecast as supplier_forecast\nfrom drugtreasury.procedure import estimate as procedure_estimate\nfrom drugtreasury.algorithm import evaluate\nfrom drugtreasury.portfolio import plan_portfolio\nfrom drugtreasury.opportunities import review_batch\nfrom drugtreasury.pilot import stock_position, reconcile_purchase, reconcile_payment, import_quotes, plan_purchase_batch');
 self.postMessage({ready:true});
})();
ready.catch(()=>self.postMessage({fatal:true,error:'Calculation engine could not load. Refresh to try again.'}));
self.onmessage=async({data:{id,op,input}})=>{try{await ready;const names={'clinic-map-preview':'preview_clinic_csv','underpayment-review':'review_underpayments','rebate-review':'evaluate_rebates','export-preview':'preview_export','invoice-check':'check_invoice','pilot-value':'score_pilot','supplier-forecast':'supplier_forecast','procedure-estimate':'procedure_estimate',evaluate:'evaluate',portfolio:'plan_portfolio',review:'review_batch',stock:'stock_position',outcome:'reconcile_purchase',payment:'reconcile_payment','import-quotes':'import_quotes','batch-plan':'plan_purchase_batch'};if(!Object.hasOwn(names,op))throw Error('Unknown operation.');python.globals.set('_input_json',JSON.stringify(input));const output=python.runPython(`json.dumps(${names[op]}(json.loads(_input_json)))`);self.postMessage({id,result:JSON.parse(output)});}catch(e){self.postMessage({id,error:'Check the amounts, dates and required inputs. '+String(e.message).split('\n').slice(-2).join(' ')});}};
