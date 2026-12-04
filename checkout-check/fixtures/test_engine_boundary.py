"""Boundary outcomes, timing validity, predictions, hard budgets and local CDP; no external network."""
import copy, json, subprocess, tempfile, unittest
from pathlib import Path
from test_engine_rapid import engine_log, analyze, flight, node, TOOL

def boundary_log(wrong=False,save_offset=3200):
    log=engine_log()
    t=log['test'];t.update(history='boundary',gapMs=1100,returnToCtaMs=1300,cartCreateCap=24)
    data=log.pop('rapid');log['boundary']=data
    clicks=[c for c in data['clicks'] if c.get('box')=='main-offer']
    two=next(c for c in reversed(clicks) if c.get('option')=='2')
    ret=next(c for c in reversed(clicks) if c.get('option')=='1')
    cta=next(c for c in reversed(clicks) if c.get('action')=='submit')
    ret['epochMs']=two['epochMs']+1100;cta['epochMs']=ret['epochMs']+1300
    data['screenshot']['requestedEpochMs']=ret['epochMs']+1
    data['timing']={'two':two,'return':ret,'checkout':cta,'gapMs':1100,'returnToCheckoutMs':1300,'inFlightAtReturn':flight(data['requests'],ret['epochMs']),'inFlightAtCheckout':flight(data['requests'],cta['epochMs'])}
    state=copy.deepcopy(data['initial']['state'])
    save={**state,'packageType':'2-jars','purchaseMode':'buy-once','timestamp':two['epochMs']+save_offset}
    data['events']=[{'kind':'return-check','epochMs':ret['epochMs'],'packageType':'1-jar','state':state,'isUpdating':True,'synced':True}, {'kind':'decision','epochMs':cta['epochMs']+1000,'packageType':'1-jar','state':state,'isUpdating':True,'synced':True}, {'kind':'save','epochMs':save['timestamp'],'state':save}, {'kind':'sample','epochMs':ret['epochMs'],'state':state}, {'kind':'sample','epochMs':ret['epochMs']+50,'state':state}]
    if wrong:
        for stage in ('destinationCart','destinationCartLater'):
            c=log[stage]['data']['cart'];c['id']=state['cartId']
            line=c['lines']['nodes'][0];line['merchandise']['id']='gid://shopify/ProductVariant/47890355650612'
            line['cost']['totalAmount']['amount']='55.98';c['cost']['subtotalAmount']['amount']='55.98'
        token=state['cartId'].split('/Cart/')[1].split('?')[0]
        log['destinationUrl']='https://shop.beautyco.example/cart/c/'+token
        data['cartReuse']['destinationCartId']=state['cartId'];data['cartReuse']['sameCart']=True
    return log

class BoundaryFixtures(unittest.TestCase):
    def test_correct_and_wrong_with_matching_predictions(self):
        for wrong,save in [(False,3200),(True,3800)]:
            with self.subTest(wrong=wrong):
                row=analyze(boundary_log(wrong,save))
                self.assertEqual(row['outcome'],'FAIL wrong-pack' if wrong else 'PASS',row['reasons'])
                self.assertTrue(row['boundary']['predictionMatch'])
    def test_prediction_mismatch_is_failure(self):
        row=analyze(boundary_log(False,3800))
        self.assertEqual(row['outcome'],'FAIL');self.assertFalse(row['boundary']['predictionMatch'])
    def test_timing_miss_has_priority_even_with_wrong_pack(self):
        for wrong in (False,True):
            for field in ('gapMs','returnToCtaMs'):
                log=boundary_log(wrong,3800 if wrong else 3200);log['test'][field]+=151
                row=analyze(log);self.assertEqual(row['outcome'],'INVALID-TIMING')
    def test_missing_save_is_unknown_not_false_confirmation(self):
        log=boundary_log();log['boundary']['events']=[e for e in log['boundary']['events'] if e['kind']!='save']
        row=analyze(log);self.assertEqual(row['boundary']['predicted'],'UNKNOWN');self.assertEqual(row['outcome'],'FAIL')
    def test_changed_boundary_report_stays_in_run_and_preserves_original(self):
        from test_engine_rapid import ENGINE_BUNDLE, ENGINE_SHA
        with tempfile.TemporaryDirectory(prefix='boundary-report-fixture-') as tmp:
            root=Path(tmp);case=root/'cases/engine-fixture';case.mkdir(parents=True)
            (case/'before-checkout.png').write_bytes(b'fixture screenshot')
            source=root/'source';source.mkdir();(source/('offer-'+ENGINE_SHA+'.js')).write_bytes(ENGINE_BUNDLE)
            def write(log):
                log['sourceDirectory']='source';log['offerBundles']=[{'url':'https://cdn-wf.beautyco.example/js/offers/eg41-3pack-v1.js','sha256':ENGINE_SHA}]
                (case/'case.json').write_text(json.dumps(log))
            write(boundary_log(False,3200))
            first=subprocess.run(['python3',str(TOOL/'analyze.py'),str(root)],capture_output=True,text=True)
            self.assertEqual(first.returncode,0,first.stdout+first.stderr)
            original=(root/'analysis.json').read_bytes()
            write(boundary_log(True,3800))
            second=subprocess.run(['python3',str(TOOL/'analyze.py'),str(root)],capture_output=True,text=True)
            self.assertEqual(second.returncode,1)
            reports=list(root.glob('analysis-*.json'));self.assertEqual(len(reports),1,second.stdout+second.stderr)
            self.assertEqual((root/'analysis.json').read_bytes(),original)
            self.assertEqual(json.loads(reports[0].read_text())['cases'][0]['outcome'],'FAIL wrong-pack')

    def test_return_not_skipped_predicts_correct(self):
        log=boundary_log(False,3800);log['boundary']['events'][0]['synced']=False
        row=analyze(log);self.assertEqual(row['boundary']['predicted'],'correct');self.assertTrue(row['boundary']['predictionMatch'])
    def test_probe_locations_match_saved_bundle_and_fail_closed(self):
        result=json.loads(node("""
import fs from 'node:fs';import {boundaryProbeLocations} from './harness.mjs';
const source=fs.readFileSync('../staging-runs/2026-10-01-engine-rapid-switch/source/gate/eg41-3pack-v1.js','utf8');
const points=boundaryProbeLocations(source);let refused=false;try{boundaryProbeLocations('no methods')}catch{refused=true;}
console.log(JSON.stringify({points,refused}));
"""))
        self.assertEqual([p['kind'] for p in result['points']],['decision','return-check','save']);self.assertTrue(result['refused'])
    def test_real_cdp_probes_without_network_or_debug_flag(self):
        # Local Chromium only; all network requests aborted. The synthetic engine creates no carts.
        result=json.loads(node("""
import {chromium} from '/home/emi/.local/share/pnpm/store/v11/links/@/playwright/1.63.0/fe1f8ae18aeed1527a84e9e4148b9e1560cc1d20616d8596f789a0569a536ae1/node_modules/playwright/index.mjs';
import {attachBoundaryProbes} from './harness.mjs';
const browser=await chromium.launch({headless:true,executablePath:'/home/emi/.cache/ms-playwright/chromium_headless_shell-1161/chrome-linux/headless_shell'});
const ctx=await browser.newContext();await ctx.route('**/*',r=>r.abort());const page=await ctx.newPage();const events=[];
await ctx.exposeBinding('__qaBoundaryEvent',(_,event)=>events.push(event));
await page.addScriptTag({content:`class Cart {constructor(){this.cartState={packageType:'1-jar',purchaseMode:'buy-once'};this.purchaseMode='buy-once';this.isUpdating=true;}isSynced(e){return this.cartState.packageType===e;}getCheckoutUrl(e){return this.isSynced(e)?'url':null;}updateCartDebounced(e){if(this.isSynced(e))return;}saveCartState(e){try{this.cartState=e;}catch{}}} window.fake=new Cart();\n//# sourceURL=https://cdn-wf.beautyco.example/js/offers/eg41-3pack-v1.js`});
const client=await ctx.newCDPSession(page);let pauses=0;client.on('Debugger.paused',()=>{pauses++;client.send('Debugger.resume');});
const probes=await attachBoundaryProbes(client,'https://cdn-wf.beautyco.example/js/offers/eg41-3pack-v1.js');
const answer=await page.evaluate(()=>{window.fake.updateCartDebounced('1-jar');const url=window.fake.getCheckoutUrl('1-jar');window.fake.saveCartState({packageType:'2-jars',purchaseMode:'buy-once',timestamp:Date.now()});return url;});
await new Promise(r=>setTimeout(r,50));await browser.close();console.log(JSON.stringify({events,answer,pauses,probes}));
"""))
        self.assertEqual(result['answer'],'url');self.assertEqual(result['pauses'],0)
        self.assertEqual([e['kind'] for e in result['events']],['return-check','decision','save'])
        self.assertTrue(result['events'][0]['synced']);self.assertEqual(result['events'][2]['state']['packageType'],'2-jars')
        harness=(TOOL/'harness.mjs').read_text();self.assertNotIn('&debug=true',harness)

    def test_harness_rejects_out_of_scope_before_creating_evidence(self):
        result=json.loads(node("""
import {run} from './harness.mjs';
const base={id:'invalid-boundary',slug:'eg41-3pack',box:1,mobile:false,address:false,target:'1o',history:'boundary',gapMs:1100,returnToCtaMs:1300};const errors=[];
for(const change of [{slug:'eg41-bof'},{box:2},{target:'2o'},{address:true},{gapMs:-1},{returnToCtaMs:1.5},{cartCreateCap:25}]){try{await run({...base,...change},'/unreachable-fixture');errors.push('ACCEPTED');}catch(e){errors.push(e.message);}}
console.log(JSON.stringify(errors));
"""))
        self.assertEqual(len(result),7);self.assertTrue(all('Boundary' in e for e in result))
    def test_cartCreate_reservations_stop_at_cap_across_invocations(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=json.loads(node("""
import {reserveBoundaryCreates} from './harness.mjs';
const root=%s;const result=[];
result.push(await reserveBoundaryCreates(root,'case-a',2,1));
result.push(await reserveBoundaryCreates(root,'case-b',2,1));
result.push(await reserveBoundaryCreates(root,'case-c',2,1));
console.log(JSON.stringify(result));
""" % json.dumps(tmp)))
            self.assertEqual(result,[True,True,False]);self.assertEqual(len(list((Path(tmp)/'cart-create-operations').glob('op-*'))),2)

    def check_create_body(self,body,count):
        # Use the same field counter as request recording and pre-dispatch reservation.
        with tempfile.TemporaryDirectory() as tmp:
            result=json.loads(node("""
import {countCartCreates,reserveBoundaryCreates} from './harness.mjs';
const body=%s,root=%s,count=countCartCreates(body);
const reserved=await reserveBoundaryCreates(root,'fixture',count,count);
const exhausted=await reserveBoundaryCreates(root,'next',count,1);
console.log(JSON.stringify({count,reserved,exhausted}));
""" % (json.dumps(body),json.dumps(tmp))))
            self.assertEqual(result,{'count':count,'reserved':True,'exhausted':False})
            self.assertEqual(len(list((Path(tmp)/'cart-create-operations').glob('op-*'))),count)
        log=boundary_log()
        request=next(r for r in log['boundary']['requests'] if 'cartCreate' in r['operations'])
        old_body=copy.deepcopy(request['body']);request['body']=body
        for g in log['graphql']:
            if g.get('direction')=='request' and g.get('source')!='harness-read' and g.get('body')==old_body:
                g['body']=body;break
        log['boundary']['cartCreateCount']+=count-1
        row=analyze(log)
        self.assertEqual(row['outcome'],'PASS',row['reasons'])
        self.assertEqual(row['boundary']['cartCreateCount'],log['boundary']['cartCreateCount'])
        log['boundary']['cartCreateCount']-=count-1
        row=analyze(log)
        check=next(c for c in row['checks'] if c['assertion']=='boundary:actual_cartCreate_count')
        self.assertFalse(check['pass'])  # Reject the old one-per-request recorded count.
        log['boundary']['cartCreateCount']+=count-1
        log['test']['cartCreateCap']=count
        row=analyze(log)
        check=next(c for c in row['checks'] if c['assertion']=='boundary:no_cartCreate_budget_overrun')
        self.assertFalse(check['pass'])  # The second saved cartCreate must also consume budget.

    def test_two_aliased_cartCreate_fields_reserve_and_record_two(self):
        self.check_create_body({'query':'mutation cartCreate($input: CartInput!) { first: cartCreate(input: $input) { cart { id } } second: cartCreate(input: $input) { cart { id } } }'},2)

    def test_array_batched_cartCreate_fields_reserve_and_record_sum(self):
        self.check_create_body([
            {'query':'mutation cartCreate($input: CartInput!) { first: cartCreate(input: $input) { cart { id } } second: cartCreate(input: $input) { cart { id } } }'},
            {'query':'mutation cartCreate($input: CartInput!) { cartCreate(input: $input) { cart { id } } }'},
            {'query':'query { shop { name } }'},
        ],3)

    def test_non_boundary_cases_obey_budgeted_run_cap(self):
        for history in ('settled','reused','rapid','boundary'):
            with self.subTest(history=history),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);tool=root/'checkout-check';tool.mkdir()
                (tool/'run.mjs').write_bytes((TOOL/'run.mjs').read_bytes())
                # Any harness entry would be a cap bypass. No browser or network exists here.
                (tool/'harness.mjs').write_text("export async function run(){throw Error('BYPASSED cartCreate cap');}\n")
                run=root/'run';prior=run/'cases/prior';prior.mkdir(parents=True)
                (prior/'case.json').write_text(json.dumps({'test':{'history':'settled','cartCreateCap':1}}))
                (run/'cart-create-operations/op-1').mkdir(parents=True)
                config=root/'config.json'
                config.write_text(json.dumps({'budget':{'maxCartCreates':1},'cases':[{'id':'next','history':history}]}))
                result=subprocess.run(['node',str(tool/'run.mjs'),str(config),str(run)],capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('cartCreate cap exhausted',result.stderr)
                self.assertFalse((run/'cases/next').exists())

    def run_with_prior_cases(self,root,prior_tests,history,budget):
        tool=root/'checkout-check';tool.mkdir()
        (tool/'run.mjs').write_bytes((TOOL/'run.mjs').read_bytes())
        # A marker proves whether the runner called the offline harness stub.
        (tool/'harness.mjs').write_text("import fs from 'node:fs/promises';export async function run(t,out){await fs.writeFile(out+'/harness-called',JSON.stringify(t));return {result:'offline fixture'};}\n")
        run=root/'run'
        for index,test in enumerate(prior_tests):
            prior=run/'cases'/f'prior-{index}';prior.mkdir(parents=True)
            (prior/'case.json').write_text(json.dumps({'test':test}))
        config={'cases':[{'id':'next','history':history}]}
        if budget is not None:config['budget']=budget
        file=root/'config.json';file.write_text(json.dumps(config))
        return subprocess.run(['node',str(tool/'run.mjs'),str(file),str(run)],capture_output=True,text=True),run

    def test_runner_refuses_uncapped_prior_cases_before_harness(self):
        for budget,history in [({'maxCartCreates':24},'boundary'),({'maxCartCreates':24},'rapid'),(None,'boundary')]:
            for prior_history in ('rapid','boundary'):
                for cap in ({},{'cartCreateCap':None},{'cartCreateCap':'24'},{'cartCreateCap':True}):
                    with self.subTest(budget=budget,history=history,prior=prior_history,cap=cap),tempfile.TemporaryDirectory() as tmp:
                        result,run=self.run_with_prior_cases(Path(tmp),[{'history':prior_history,**cap}],history,budget)
                        self.assertNotEqual(result.returncode,0,result.stdout+result.stderr)
                        self.assertIn('prior-0',result.stderr)
                        self.assertIn('no numeric test.cartCreateCap',result.stderr)
                        self.assertFalse((run/'harness-called').exists())

    def test_runner_accepts_capped_prior_cases_regardless_of_history(self):
        prior=[{'history':h,'cartCreateCap':24} for h in ('settled','reused','rapid','boundary')]
        for budget,history in [({'maxCartCreates':24},'boundary'),({'maxCartCreates':24},'settled'),(None,'boundary')]:
            with self.subTest(budget=budget,history=history),tempfile.TemporaryDirectory() as tmp:
                result,run=self.run_with_prior_cases(Path(tmp),prior,history,budget)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertEqual(json.loads((run/'harness-called').read_text())['cartCreateCap'],24)

    def test_runner_keeps_unbudgeted_non_boundary_prior_case_behavior(self):
        for history in ('settled','reused','rapid'):
            with self.subTest(history=history),tempfile.TemporaryDirectory() as tmp:
                result,run=self.run_with_prior_cases(Path(tmp),[{'history':'rapid'}],history,None)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertNotIn('cartCreateCap',json.loads((run/'harness-called').read_text()))

    def test_runner_passes_cart_budget_only_when_declared(self):
        for budget in (None,{'maxCartCreates':2}):
            with self.subTest(budget=budget),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);tool=root/'checkout-check';tool.mkdir()
                (tool/'run.mjs').write_bytes((TOOL/'run.mjs').read_bytes())
                (tool/'harness.mjs').write_text("export async function run(t){console.log(JSON.stringify({receivedCap:t.cartCreateCap??null}));return {fatal:'offline fixture stop'};}\n")
                config={'cases':[{'id':'fixture','history':'settled'}]}
                if budget is not None:config['budget']=budget
                file=root/'config.json';file.write_text(json.dumps(config))
                result=subprocess.run(['node',str(tool/'run.mjs'),str(file),str(root/'run')],capture_output=True,text=True)
                received=next(json.loads(line) for line in result.stdout.splitlines() if 'receivedCap' in line)
                self.assertEqual(received['receivedCap'],None if budget is None else 2)
                self.assertEqual(result.returncode,1)

    def test_budgeted_run_still_refuses_incomplete_prior_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);tool=root/'checkout-check';tool.mkdir()
            (tool/'run.mjs').write_bytes((TOOL/'run.mjs').read_bytes())
            (tool/'harness.mjs').write_text("export async function run(){throw Error('BYPASSED incomplete case');}\n")
            run=root/'run';(run/'cases/incomplete').mkdir(parents=True)
            config=root/'config.json';config.write_text(json.dumps({'budget':{'maxCartCreates':2},'cases':[{'id':'next','history':'settled'}]}))
            result=subprocess.run(['node',str(tool/'run.mjs'),str(config),str(run)],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('ENOENT',result.stderr);self.assertIn('incomplete/case.json',result.stderr)
            self.assertFalse((run/'cases/next').exists())

    def test_budget_route_applies_without_boundary_history(self):
        for history in ('settled','reused','rapid','boundary'):
            with self.subTest(history=history),tempfile.TemporaryDirectory() as tmp:
                result=json.loads(node("""
import {attachCartCreateBudget} from './harness.mjs';
const root=%s,t={id:'fixture',history:%s,cartCreateCap:2},log={blockedRequests:[]};
if(t.history==='boundary')log.boundary={};
let handler;const ctx={route:async(_,fn)=>{handler=fn;}};
await attachCartCreateBudget(ctx,root,t,log,()=>({}));
const answers=[];
const request={url:()=> 'https://beautyco.myshopify.com/api/2026-01/graphql.json',postData:()=>JSON.stringify([{query:'mutation cartCreate($input: CartInput!) { a: cartCreate(input: $input) { cart { id } } b: cartCreate(input: $input) { cart { id } } }'}]),method:()=> 'POST'};
const route={request:()=>request,fallback:async()=>answers.push('dispatch'),abort:async()=>answers.push('blocked')};
await handler(route);await handler(route);
console.log(JSON.stringify({answers,blocked:log.blockedRequests.length,exceeded:log.boundary?.budgetExceeded??log.cartCreateBudgetExceeded}));
""" % (json.dumps(tmp),json.dumps(history))))
                self.assertEqual(result,{'answers':['dispatch','blocked'],'blocked':1,'exceeded':True})

    def test_unbudgeted_non_boundary_case_has_no_reservation_route(self):
        result=json.loads(node("""
import {attachCartCreateBudget} from './harness.mjs';
let installed=false;
await attachCartCreateBudget({route:async()=>{installed=true;}},'/unreachable-fixture',{history:'settled'},{},()=>({}));
console.log(JSON.stringify({installed}));
"""))
        self.assertFalse(result['installed'])

if __name__=='__main__':unittest.main(verbosity=2)
