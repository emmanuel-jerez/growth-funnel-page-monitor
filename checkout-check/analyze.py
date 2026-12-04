#!/usr/bin/env python3
"""Offline checks. Never network; never overwrite evidence. Historic output stays here."""
import json, re, sys, subprocess, hashlib
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse
from catalog_provenance import catalog_for_case
HERE=Path(__file__).resolve().parent
BASE=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
if BASE is None: raise SystemExit('usage: python3 checkout-check/analyze.py <runDir> [--stdout-only]')
D=Decimal

def get(obj,*keys,default=None):
    for key in keys:
        if not isinstance(obj,dict): return default
        obj=obj.get(key)
    return default if obj is None else obj

def amount(value):
    try:
        n=D(str(value)); return n if n.is_finite() else None
    except (InvalidOperation,TypeError,ValueError): return None

def money(text):
    if text is None:return None
    if str(text).upper()=='FREE':return D(0)
    return amount(str(text).replace('$','').replace(',',''))

def fmt(n):return f'${n:.2f}' if n is not None else 'MISSING'
def tail(s):return str(s or '').rsplit('/',1)[-1]
def forbidden(url):
    h=urlparse(url or '').hostname or ''
    return h in ('deals.beautyco.example','amazon.beautyco.example','intelligems.io') or h.endswith('.intelligems.io')
def line_total(l):return amount(get(l,'cost','totalAmount','amount'))
def plan(l):return tail(get(l,'sellingPlanAllocation','sellingPlan','id')) or None

def cart_create_count(body):
    # Match harness reservation/recording: fields only, summed over JSON-array batches.
    if isinstance(body,list):return sum(cart_create_count(item) for item in body)
    query=re.sub(r'\bmutation\s+\w+\s*\(', '(', get(body,'query',default=''))
    return len(re.findall(r'\bcartCreate\s*\(',query))

def storefront_operations(body):
    bodies=body if isinstance(body,list) else [body]
    return list(dict.fromkeys(operation for item in bodies for operation in re.findall(r'\b(cart[A-Z]\w*)\s*\(',get(item,'query',default=''))))

def registry_path_for(recorded, case_path):
    if not recorded:
        return BASE/'source/live-intents.json'
    registry_path=Path(recorded)
    # Case-local absolute provenance belongs to this run, even if the old copy exists.
    if registry_path.is_absolute() and registry_path.parts[-4:-1]==('cases',case_path.parent.name,'source') and registry_path.name!='..':
        return case_path.parent/'source'/registry_path.name
    # Existing relative entries retain their cwd-based interpretation; no fallback.
    return registry_path

logs=[]; results=[]; created=set()
for path in sorted((BASE/'cases').glob('*/case.json')):
    checks=[]; ko1_candidates={}
    def check(name,ok,detail=None,ko1=None):
        checks.append({'assertion':name,'pass':bool(ok),'status':'PASS' if ok else 'FAIL',**({'detail':detail} if detail is not None else {})})
        if ko1 is not None:ko1_candidates[id(checks[-1])]=ko1
    result={'case':path.parent.name}
    try:
        log=json.loads(path.read_text()); logs.append(log); t=log.get('test') or {}; steps=log.get('steps') or []
        expected_file=path.parent/'expected.json'
        # Call the same pure expectation function, offline, even for historical evidence.
        script="import fs from 'node:fs';import {expectedFor,ko1Rules} from './expectations.mjs';const x=JSON.parse(fs.readFileSync(0,'utf8'));const expected=expectedFor(x.t,x.catalog,x.registry);console.log(JSON.stringify({expected,ko1Rules,decoyExpected:x.t.history==='reused'?expectedFor({...x.t,target:expected.history.decoyTarget,history:'settled'},x.catalog,x.registry):null}));"
        # Engine pages only: the case's pinned engine-pages.json when saved, else the committed file.
        pinned=log.get('enginePages'); engine_bytes=(BASE/pinned['file']).read_bytes() if pinned else (HERE/'engine-pages.json').read_bytes()
        if pinned and hashlib.sha256(engine_bytes).hexdigest()!=pinned.get('sha256'):raise ValueError('pinned engine-pages.json SHA-256 mismatch: '+pinned['file'])
        engine_input={'enginePages':json.loads(engine_bytes)} if t.get('slug') in json.loads(engine_bytes) else {}
        if engine_input:script="import fs from 'node:fs';import {ko1Rules} from './expectations.mjs';import {engineExpectedFor} from './engine-pages.mjs';const x=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify({expected:engineExpectedFor(x.t.history==='boundary'?{...x.t,history:'rapid',delay:900}:x.t,x.registry,x.enginePages),ko1Rules,decoyExpected:null}));"
        registry_path=registry_path_for(t.get('registryFile'),path)
        if '--trace-registry' in sys.argv:print(f'Registry {path.parent.name}: {registry_path}',file=sys.stderr)
        registry=json.loads(registry_path.read_text())
        catalog=catalog_for_case(log,path,HERE.parent/'catalog-snapshots/2026-09-29/qa-targets.json',checks)
        computed=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],input=json.dumps({'t':t,'catalog':catalog,'registry':registry,**engine_input}).encode(),cwd=HERE,stderr=subprocess.PIPE))
        expected=computed['expected']; ko1_rules=computed['ko1Rules']; lip_id=ko1_rules['lipVariantId']; guarantee_id=ko1_rules['guaranteeVariantId']
        if expected_file.exists():check('saved_expectations_match_recomputed',json.loads(expected_file.read_text())==expected)
        required={l['variantId']:l for l in expected['lines']}; optional={l['variantId']:l for l in expected['optionalGifts']}; price=amount(expected['subtotal'])
        check('harness_completed',not log.get('fatal'),log.get('fatal'))
        check('registry_matches_run_source',get(log,'registry','version')==registry.get('version') and get(log,'registry','updatedAt')==registry.get('updatedAt'))
        u=urlparse(log.get('pageUrl',''))
        check('staging_offer_cache_busted',u.hostname=='beauty-co-funnels.webflow.io' and u.path=='/offers/'+t.get('slug','') and 'nc=' in u.query)
        check('valid_buybox_device',t.get('box') in (1,2) and isinstance(t.get('mobile',False),bool))
        check('cart_settled_after_quiz_or_absent_quiz',any(s.get('type')=='settledAny' and s.get('activeStorefront')==0 for s in steps))
        check('target_settled',any(s.get('type')=='settled' and s.get('code')==t.get('target') for s in steps))
        stages={}; codes={}; gift_ids={vid for vid,e in {**required,**optional}.items() if e['total']==0 and e['plan'] is None}
        stages_to_check=['destinationCart','destinationCartLater']+(['destinationCartAfterAddress'] if t.get('address',t.get('task') in ('B','G')) else [])
        for stage in stages_to_check:
            ko1_meta=lambda kind,vid=None: (kind,vid) if stage=='destinationCartAfterAddress' else None
            response=log.get(stage) or {}; c=get(response,'data','cart',default={}); lines=get(c,'lines','nodes',default=[])
            byid={tail(get(l,'merchandise','id')):l for l in lines}; observed=set(byid)
            stages[stage]={'count':len(lines),'variants':sorted(observed),'gifts':{vid:fmt(line_total(byid[vid])) for vid in sorted(gift_ids&observed)}}
            check(stage+':query_succeeded',bool(c) and not response.get('errors'))
            check(stage+':required_line_set_and_count',set(required)<=observed and observed<=set(required)|set(optional) and len(lines)==len(byid),{'expectedRequired':sorted(required),'optional':sorted(optional),'observed':sorted(observed)},ko1=ko1_meta('line_set'))
            for vid,e in required.items():
                line=byid.get(vid,{})
                check(stage+':'+vid+':quantity_plan_price',bool(line) and line.get('quantity')==e['quantity'] and plan(line)==e['plan'] and line_total(line)==amount(e['total']),ko1=ko1_meta('line',vid))
                if vid in gift_ids:
                    check(stage+':'+vid+':list_price',amount(get(line,'merchandise','price','amount'))==amount(e['list']),ko1=ko1_meta('line',vid))
            for vid in optional:
                if vid in byid:check(stage+':optional_gift_'+vid+':no_charge',line_total(byid[vid])==0)
            if lip_id in required:
                lip=byid.get(lip_id,{}); discounts=[amount(get(x,'discountedAmount','amount')) for x in lip.get('discountAllocations',[])]
                check(stage+':lip_30_fully_discounted',amount(get(lip,'cost','subtotalAmount','amount'))==30 and bool(discounts) and all(x is not None for x in discounts) and sum((x or D(0) for x in discounts),D(0))==30,ko1=ko1_meta('line',lip_id))
            check(stage+':cart_subtotal',amount(get(c,'cost','subtotalAmount','amount'))==price)
            stagecodes={a.get('code'):a.get('applicable') for a in c.get('discountCodes',[]) or []}; codes[stage]=stagecodes
            check(stage+':intended_codes_present',set(expected['codes'])<=set(stagecodes),stagecodes,ko1=ko1_meta('codes'))
            check(stage+':required_codes_applicable',all(stagecodes.get(code) is True for code in expected['codes'] if code not in expected['codeApplicabilityException']))
            token=re.search(r'/(?:cart/c|checkouts/cn)/([^/]+)',urlparse(log.get('destinationUrl','')).path)
            check(stage+':actual_destination_token_matches',bool(token) and c.get('id','').split('/Cart/')[-1].split('?')[0]==token.group(1))
        if t.get('history','settled')=='reused':
            decoy=log.get('historyDecoy') or {}; dc=get(decoy,'cart','data','cart',default={}); ds=decoy.get('state') or {}
            de=computed['decoyExpected']; dt=expected['history']['decoyTarget']; dl=get(dc,'lines','nodes',default=[])
            actual={tail(get(l,'merchandise','id')):l for l in dl}; want={l['variantId']:l for l in de['lines']}; permitted=set(want)|{l['variantId'] for l in de['optionalGifts']}
            matches=bool(dc.get('id')) and dc.get('id')==ds.get('cartId') and decoy.get('target')==dt and ds.get('packageType')=={'1':'1-jar','2':'2-jars','3':'3-jars'}[dt[0]] and ds.get('purchaseMode')==('subscription' if dt[1]=='s' else 'buy-once')
            matches=matches and set(want)<=set(actual)<=permitted and len(actual)==len(dl) and all(actual[v].get('quantity')==e['quantity'] and plan(actual[v])==e['plan'] and line_total(actual[v])==amount(e['total']) for v,e in want.items()) and amount(get(dc,'cost','subtotalAmount','amount'))==amount(de['subtotal'])
            check('history_decoy_verified_by_state_and_cart',decoy.get('verified') is True and matches and not get(decoy,'cart','errors'),{'target':dt,'cartId':dc.get('id')})
            reuse=log.get('historyCartReuse') or {}; destination_id=get(log,'destinationCart','data','cart','id')
            same=destination_id==dc.get('id')
            check('history_cart_reuse_or_replacement_recorded',bool(destination_id) and reuse.get('decoyCartId')==dc.get('id') and reuse.get('destinationCartId')==destination_id and reuse.get('sameCart') is same,{'outcome':'reused' if same else 'replaced',**reuse})
            observed_updates=[]
            for index,g in enumerate(log.get('graphql') or []):
                if g.get('direction')!='request' or g.get('source')=='harness-read' or not get(log,'historyTargetSelection','ms',default=float('inf'))<=g.get('ms',-1)<=get(log,'checkoutClick','ms',default=-1):continue
                # Keep this update-operation regex aligned with harness.mjs; duplication avoids runtime coupling.
                for operation in dict.fromkeys(re.findall(r'\b(cart[A-Z]\w*(?:Update|Add|Remove))\s*\(',get(g,'body','query',default=''))):
                    observed_updates.append({'graphqlIndex':index,'ms':g['ms'],'operation':operation,'cartId':get(g,'body','variables','cartId')})
            # The first reused proof captured a repeated name when mutation and field names
            # matched. Preserve that log; compare distinct operations within each request.
            recorded=log.get('historyUpdateOperations')
            normalized=list({json.dumps(o,sort_keys=True):o for o in recorded}.values()) if isinstance(recorded,list) else None
            check('history_update_operations_recorded',normalized==observed_updates,observed_updates)
            result['history']={'mode':'reused','decoyTarget':dt,'cartReuse':reuse,'updateOperations':observed_updates}
        if t.get('history')=='rapid':
            rapid=log.get('rapid') or {}; timing=rapid.get('timing') or {}; requests=rapid.get('requests') or []
            clicks=[s for s in rapid.get('clicks',[]) if s.get('box')==('main-offer-2' if t.get('box')==2 else 'main-offer')]
            two=next((s for s in reversed(clicks) if s.get('option')=='2'),{})
            ret=next((s for s in reversed(clicks) if s.get('option')=='1'),{})
            cta=next((s for s in reversed(clicks) if s.get('action')=='submit'),{})
            gap=ret.get('epochMs',0)-two.get('epochMs',0) if ret and two else None
            wait=cta.get('epochMs',0)-ret.get('epochMs',0) if cta and ret else None
            def flight(click):
                epoch=click.get('epochMs')
                return [r.get('id') for r in requests if epoch is not None and r.get('sentEpochMs',float('inf'))<=epoch and (r.get('finishedEpochMs') is None or r['finishedEpochMs']>epoch)]
            at_return,at_checkout=flight(ret),flight(cta)
            pre_switch_id=get(rapid,'initial','cart','data','cart','id') or get(rapid,'cartReuse','preSwitchCartId')
            qualifying_updates=[]
            for request in requests:
                query=get(request,'body','query',default='')
                if request.get('id') not in at_return or not pre_switch_id or get(request,'body','variables','cartId')!=pre_switch_id or not re.search(r'\bmutation\b',query):continue
                for operation in dict.fromkeys(re.findall(r'\b(cart[A-Z]\w*(?:Update|Add|Remove))\s*\(',query)):
                    qualifying_updates.append({'id':request['id'],'operation':operation,'cartId':pre_switch_id})
            valid=gap is not None and 850<=gap<=1100 and wait is not None and 0<=wait<=250 and bool(qualifying_updates)
            check('rapid:timing_valid',valid,{'gapMs':gap,'returnToCheckoutMs':wait,'inFlightAtReturn':at_return,'inFlightAtCheckout':at_checkout,'qualifyingUpdatesAtReturn':qualifying_updates})
            if not valid:checks[-1].update(status='INVALID-TIMING',id='missed-window')
            check('rapid:timing_matches_DOM_and_requests',timing.get('gapMs')==gap and timing.get('returnToCheckoutMs')==wait and timing.get('inFlightAtReturn')==at_return and timing.get('inFlightAtCheckout')==at_checkout and all(timing.get(name,{}).get('epochMs')==click.get('epochMs') for name,click in [('two',two),('return',ret),('checkout',cta)]))
            check('rapid:no_address_configuration',t.get('address') is False and t.get('target')=='1o' and t.get('delay')==900)
            initial=rapid.get('initial') or {}; ic=get(initial,'cart','data','cart',default={}); il=get(ic,'lines','nodes',default=[]); istate=initial.get('state') or {}; want=expected['lines'][0]
            initial_ok=initial.get('verified') is True and not get(initial,'cart','errors') and ic.get('id')==istate.get('cartId') and istate.get('packageType')=='1-jar' and istate.get('purchaseMode')=='buy-once' and len(il)==1 and tail(get(il[0],'merchandise','id'))==want['variantId'] and il[0].get('quantity')==1 and plan(il[0]) is None and line_total(il[0])==price and amount(get(ic,'cost','subtotalAmount','amount'))==price
            check('rapid:initial_1pack_OTP_cart_verified',initial_ok)
            ui=get(log,'beforeCheckout','ui',default={}); selected=[c for c in ui.get('cards',[]) if 'os--selected' in c.get('class','').split() or c.get('aria')=='true']
            displayed=len(selected)==1 and selected[0].get('option')=='1' and re.search(r'1\s+Pack',selected[0].get('text',''),re.I) and fmt(price) in selected[0].get('text','') and ui.get('displayedMode')=='buy-once' and re.search(r'One-Time Purchase\s*-\s*'+re.escape(fmt(price)),ui.get('text',''),re.I)
            check('rapid:displayed_1pack_OTP_catalog_price',displayed)
            check('rapid:display_captured_between_return_and_CTA',bool(ret and cta) and ret.get('epochMs',float('inf'))<=get(rapid,'screenshot','requestedEpochMs',default=-1)<=cta.get('epochMs',-1))
            # Engine pages have no saved catalog packages; their expectations name the 2-pack.
            wrong_id=expected.get('wrongPackVariantId')
            if not wrong_id:
                page=next(p for p in catalog['pages'] if p['slug']==t['slug']); packages=next((o for o in page['offers'] if o['offerCode']=='EG41QGP'),{'packages':[]})['packages']
                wrong_id=next(p for p in packages if p['servings']==2)['variantId']
            wrong=False
            for stage in ('destinationCart','destinationCartLater'):
                cart=get(log,stage,'data','cart',default={}); lines=get(cart,'lines','nodes',default=[])
                has_wrong=any(tail(get(l,'merchandise','id'))==wrong_id for l in lines); wrong=wrong or has_wrong
                check('rapid:'+stage+':no_wrong_pack',not has_wrong,{'wrongVariant':wrong_id} if has_wrong else None)
                if has_wrong:checks[-1]['id']='wrong-pack'
                check('rapid:'+stage+':exact_1pack_OTP',bool(cart) and len(lines)==1 and tail(get(lines[0],'merchandise','id'))==want['variantId'] and lines[0].get('quantity')==1 and plan(lines[0]) is None and line_total(lines[0])==price and amount(get(cart,'cost','subtotalAmount','amount'))==price)
            baseline='a68392052a75820779f755dbd0189dd1d78bc6849a6cdde5e62fb2dec649ddff'
            hashes=sorted({b.get('sha256') for b in log.get('offerBundles',[])},key=str)
            accepted=t.get('acceptedBundleSha256',[])
            accepted=[h for h in accepted if isinstance(h,str) and re.fullmatch(r'[0-9a-f]{64}',h)] if isinstance(accepted,list) else []
            check('rapid:bundle_matches_confirmation_target',bool(hashes) and all(h==baseline or h in accepted for h in hashes),{'target':baseline,'acceptedBundleSha256':accepted,'loaded':hashes})
            if not checks[-1]['pass']:checks[-1]['id']='unaccepted-bundle'
            destination_id=get(log,'destinationCart','data','cart','id'); reuse=rapid.get('cartReuse') or {}; same=destination_id==ic.get('id')
            check('rapid:cart_reuse_or_fresh_recorded',bool(destination_id) and reuse.get('preSwitchCartId')==ic.get('id') and reuse.get('destinationCartId')==destination_id and reuse.get('sameCart') is same)
            page_requests=[g for g in log.get('graphql',[]) if g.get('direction')=='request' and g.get('source')!='harness-read']
            operations=storefront_operations
            trace_ok=len(requests)==len(page_requests) and len({r.get('id') for r in requests})==len(requests) and all(r.get('body')==g.get('body') and r.get('operations')==operations(g.get('body') or {}) and r.get('arrivedEpochMs',-1)>=r.get('sentEpochMs',float('inf')) and r.get('finishedEpochMs',-1)>=r.get('arrivedEpochMs',float('inf')) and (not r.get('error') or str(r['error']).startswith('response.json:')) for r,g in zip(requests,page_requests))
            check('rapid:all_page_Storefront_operations_timed',trace_ok,{'responseBodiesSource':'inherited route graphql response records','browserBodyCaptureUnavailable':[{'id':r.get('id'),'error':r.get('responseCaptureError') or r.get('error')} for r in requests if not isinstance(r.get('response'),dict)]})
            creates=sum(cart_create_count(g.get('body')) for g in page_requests)
            check('rapid:actual_cartCreate_count',rapid.get('cartCreateCount')==creates,creates)
            destination_evidence={stage:{'cartId':get(log,stage,'data','cart','id'),'subtotal':get(log,stage,'data','cart','cost','subtotalAmount','amount'),'lines':[{'variant':tail(get(l,'merchandise','id')),'quantity':l.get('quantity'),'plan':plan(l),'merchandise':str(line_total(l))} for l in get(log,stage,'data','cart','lines','nodes',default=[])]} for stage in ('destinationCart','destinationCartLater')}
            result['rapid']={'destinationReads':destination_evidence,'timingValid':valid,'gapMs':gap,'returnToCheckoutMs':wait,'inFlightAtReturn':at_return,'inFlightAtCheckout':at_checkout,'cartReuse':reuse,'cartCreateCount':creates,'bundleSha256s':hashes,'wrongPack':wrong,'displayed':'1-pack OTP '+fmt(price) if displayed else 'MISMATCH'}
        if t.get('history')=='boundary':
            rapid=log.get('boundary') or {}; timing=rapid.get('timing') or {}; requests=rapid.get('requests') or []
            clicks=[s for s in rapid.get('clicks',[]) if s.get('box')==('main-offer-2' if t.get('box')==2 else 'main-offer')]
            two=next((s for s in reversed(clicks) if s.get('option')=='2'),{})
            ret=next((s for s in reversed(clicks) if s.get('option')=='1'),{})
            cta=next((s for s in reversed(clicks) if s.get('action')=='submit'),{})
            gap=ret.get('epochMs',0)-two.get('epochMs',0) if ret and two else None
            wait=cta.get('epochMs',0)-ret.get('epochMs',0) if cta and ret else None
            def flight(click):
                epoch=click.get('epochMs')
                return [r.get('id') for r in requests if epoch is not None and r.get('sentEpochMs',float('inf'))<=epoch and (r.get('finishedEpochMs') is None or r['finishedEpochMs']>epoch)]
            at_return,at_checkout=flight(ret),flight(cta)
            pre_switch_id=get(rapid,'initial','cart','data','cart','id') or get(rapid,'cartReuse','preSwitchCartId')
            qualifying_updates=[]
            for request in requests:
                query=get(request,'body','query',default='')
                if request.get('id') not in at_return or not pre_switch_id or get(request,'body','variables','cartId')!=pre_switch_id or not re.search(r'\bmutation\b',query):continue
                for operation in dict.fromkeys(re.findall(r'\b(cart[A-Z]\w*(?:Update|Add|Remove))\s*\(',query)):
                    qualifying_updates.append({'id':request['id'],'operation':operation,'cartId':pre_switch_id})
            tolerance=150
            valid=gap is not None and isinstance(t.get('gapMs'),int) and abs(gap-t['gapMs'])<=tolerance and wait is not None and isinstance(t.get('returnToCtaMs'),int) and abs(wait-t['returnToCtaMs'])<=tolerance
            check('boundary:timing_valid',valid,{'requestedGapMs':t.get('gapMs'),'requestedReturnToCtaMs':t.get('returnToCtaMs'),'toleranceMs':tolerance,'gapMs':gap,'returnToCheckoutMs':wait,'inFlightAtReturn':at_return,'inFlightAtCheckout':at_checkout,'qualifyingUpdatesAtReturn':qualifying_updates})
            if not valid:checks[-1].update(status='INVALID-TIMING',id='missed-window')
            check('boundary:timing_matches_DOM_and_requests',timing.get('gapMs')==gap and timing.get('returnToCheckoutMs')==wait and timing.get('inFlightAtReturn')==at_return and timing.get('inFlightAtCheckout')==at_checkout and all(timing.get(name,{}).get('epochMs')==click.get('epochMs') for name,click in [('two',two),('return',ret),('checkout',cta)]))
            check('boundary:no_address_configuration',t.get('address') is False and t.get('target')=='1o' and t.get('box') in engine_input['enginePages'].get(t.get('slug'),{}).get('buyboxes',[]))
            initial=rapid.get('initial') or {}; ic=get(initial,'cart','data','cart',default={}); il=get(ic,'lines','nodes',default=[]); istate=initial.get('state') or {}; want=expected['lines'][0]
            initial_ok=initial.get('verified') is True and not get(initial,'cart','errors') and ic.get('id')==istate.get('cartId') and istate.get('packageType')=='1-jar' and istate.get('purchaseMode')=='buy-once' and len(il)==1 and tail(get(il[0],'merchandise','id'))==want['variantId'] and il[0].get('quantity')==1 and plan(il[0]) is None and line_total(il[0])==price and amount(get(ic,'cost','subtotalAmount','amount'))==price
            check('boundary:initial_1pack_OTP_cart_verified',initial_ok)
            ui=get(log,'beforeCheckout','ui',default={}); selected=[c for c in ui.get('cards',[]) if 'os--selected' in c.get('class','').split() or c.get('aria')=='true']
            displayed=len(selected)==1 and selected[0].get('option')=='1' and re.search(r'1\s+Pack',selected[0].get('text',''),re.I) and fmt(price) in selected[0].get('text','') and ui.get('displayedMode')=='buy-once' and re.search(r'One-Time Purchase\s*-\s*'+re.escape(fmt(price)),ui.get('text',''),re.I)
            check('boundary:displayed_1pack_OTP_catalog_price',displayed)
            check('boundary:display_captured_between_return_and_CTA',bool(ret and cta) and ret.get('epochMs',float('inf'))<=get(rapid,'screenshot','requestedEpochMs',default=-1)<=cta.get('epochMs',-1))
            # Engine pages have no saved catalog packages; their expectations name the 2-pack.
            wrong_id=expected.get('wrongPackVariantId')
            if not wrong_id:
                page=next(p for p in catalog['pages'] if p['slug']==t['slug']); packages=next((o for o in page['offers'] if o['offerCode']=='EG41QGP'),{'packages':[]})['packages']
                wrong_id=next(p for p in packages if p['servings']==2)['variantId']
            wrong=False
            for stage in ('destinationCart','destinationCartLater'):
                cart=get(log,stage,'data','cart',default={}); lines=get(cart,'lines','nodes',default=[])
                has_wrong=any(tail(get(l,'merchandise','id'))==wrong_id for l in lines); wrong=wrong or has_wrong
                check('boundary:'+stage+':no_wrong_pack',not has_wrong,{'wrongVariant':wrong_id} if has_wrong else None)
                if has_wrong:checks[-1]['id']='wrong-pack'
                check('boundary:'+stage+':exact_1pack_OTP',bool(cart) and len(lines)==1 and tail(get(lines[0],'merchandise','id'))==want['variantId'] and lines[0].get('quantity')==1 and plan(lines[0]) is None and line_total(lines[0])==price and amount(get(cart,'cost','subtotalAmount','amount'))==price)
            baseline='a68392052a75820779f755dbd0189dd1d78bc6849a6cdde5e62fb2dec649ddff'
            hashes=sorted({b.get('sha256') for b in log.get('offerBundles',[])},key=str)
            accepted=t.get('acceptedBundleSha256',[])
            accepted=[h for h in accepted if isinstance(h,str) and re.fullmatch(r'[0-9a-f]{64}',h)] if isinstance(accepted,list) else []
            check('boundary:bundle_matches_confirmation_target',bool(hashes) and all(h in accepted for h in hashes),{'target':baseline,'acceptedBundleSha256':accepted,'loaded':hashes})
            if not checks[-1]['pass']:checks[-1]['id']='unaccepted-bundle'
            destination_id=get(log,'destinationCart','data','cart','id'); reuse=rapid.get('cartReuse') or {}; same=destination_id==ic.get('id')
            check('boundary:cart_reuse_or_fresh_recorded',bool(destination_id) and reuse.get('preSwitchCartId')==ic.get('id') and reuse.get('destinationCartId')==destination_id and reuse.get('sameCart') is same)
            page_requests=[g for g in log.get('graphql',[]) if g.get('direction')=='request' and g.get('source')!='harness-read']
            operations=storefront_operations
            trace_ok=len(requests)==len(page_requests) and len({r.get('id') for r in requests})==len(requests) and all(r.get('body')==g.get('body') and r.get('operations')==operations(g.get('body') or {}) and r.get('arrivedEpochMs',-1)>=r.get('sentEpochMs',float('inf')) and r.get('finishedEpochMs',-1)>=r.get('arrivedEpochMs',float('inf')) and (not r.get('error') or str(r['error']).startswith('response.json:')) for r,g in zip(requests,page_requests))
            check('boundary:all_page_Storefront_operations_timed',trace_ok,{'responseBodiesSource':'inherited route graphql response records','browserBodyCaptureUnavailable':[{'id':r.get('id'),'error':r.get('responseCaptureError') or r.get('error')} for r in requests if not isinstance(r.get('response'),dict)]})
            creates=sum(cart_create_count(g.get('body')) for g in page_requests)
            check('boundary:actual_cartCreate_count',rapid.get('cartCreateCount')==creates,creates)
            destination_evidence={stage:{'cartId':get(log,stage,'data','cart','id'),'subtotal':get(log,stage,'data','cart','cost','subtotalAmount','amount'),'lines':[{'variant':tail(get(l,'merchandise','id')),'quantity':l.get('quantity'),'plan':plan(l),'merchandise':str(line_total(l))} for l in get(log,stage,'data','cart','lines','nodes',default=[])]} for stage in ('destinationCart','destinationCartLater')}
            result['boundary']={'destinationReads':destination_evidence,'timingValid':valid,'gapMs':gap,'returnToCheckoutMs':wait,'inFlightAtReturn':at_return,'inFlightAtCheckout':at_checkout,'cartReuse':reuse,'cartCreateCount':creates,'bundleSha256s':hashes,'wrongPack':wrong,'displayed':'1-pack OTP '+fmt(price) if displayed else 'MISMATCH'}
            events=rapid.get('events') or []
            decisions=[e for e in events if e.get('kind')=='decision' and e.get('epochMs',-1)>=cta.get('epochMs',float('inf'))]
            decision=decisions[0] if len(decisions)==1 else {}
            returns=[e for e in events if e.get('kind')=='return-check' and e.get('packageType')=='1-jar' and ret.get('epochMs',float('inf'))<=e.get('epochMs',-1)<=cta.get('epochMs',-1)]
            returned=returns[0] if len(returns)==1 else {}
            saves=[e for e in events if e.get('kind')=='save' and get(e,'state','packageType')=='2-jars' and get(e,'state','purchaseMode')=='buy-once' and e.get('epochMs',-1)>=two.get('epochMs',float('inf'))]
            samples=[e for e in events if e.get('kind')=='sample']
            saved=saves[0] if saves else {}
            save_epoch=get(saved,'state','timestamp')
            skipped=returned.get('synced') is True
            predicted=('wrong-pack' if skipped and decision['epochMs']<save_epoch else 'correct') if decision and returned and save_epoch is not None else 'UNKNOWN'
            actual='wrong-pack' if wrong else 'correct' if all(c['pass'] for c in checks if c['assertion'].startswith('boundary:destinationCart') or c['assertion'].startswith('destinationCart')) else 'other-failure'
            match=predicted!='UNKNOWN' and predicted==actual
            check('boundary:decision_and_return_probes_recorded',len(decisions)==1 and len(returns)==1)
            check('boundary:state_save_observed',bool(saved) and save_epoch is not None)
            check('boundary:readonly_state_samples_recorded',len(samples)>=2 and all(e.get('state') is None or isinstance(e.get('state'),dict) for e in samples))
            check('boundary:prediction_match',match,{'predicted':predicted,'actual':actual,'returnSkippedAlreadySynced':skipped,'stateSaveEpochMs':save_epoch,'decisionEpochMs':decision.get('epochMs')})
            check('boundary:no_cartCreate_budget_overrun',not rapid.get('budgetExceeded') and creates<=t.get('cartCreateCap',24))
            result['boundary'].update({'requestedGapMs':t.get('gapMs'),'requestedReturnToCtaMs':t.get('returnToCtaMs'),'toleranceMs':tolerance,'returnSkippedAlreadySynced':skipped,'stateSaveAfterTwoMs':save_epoch-two['epochMs'] if save_epoch is not None and two else None,'decisionAfterTwoMs':decision['epochMs']-two['epochMs'] if decision and two else None,'decisionAfterCtaMs':decision['epochMs']-cta['epochMs'] if decision and cta else None,'predicted':predicted,'actual':actual,'predictionMatch':match,'stateSaveEpochMs':save_epoch,'decisionEpochMs':decision.get('epochMs'),'sampleCount':len(samples),'navigationEpochMs':next((e.get('epochMs') for e in events if e.get('kind')=='navigation' and urlparse(e.get('url','')).hostname in ('shop.beautyco.example','beautyco.myshopify.com')),None)})
        r1=next((s.get('ms') for s in steps if s.get('type')=='read-only destination/cart query' and s.get('ms',-1)>get(log,'navigationAt','ms',default=10**12)),None)
        destination_reads=[s.get('ms') for s in steps if s.get('type')=='read-only destination/cart query' and s.get('ms',-1)>get(log,'navigationAt','ms',default=10**12)]
        check('two_destination_reads_at_least_2500ms_apart',len(destination_reads)>=2 and destination_reads[1]-destination_reads[0]>=2500)
        summary=log.get('orderSummary') or {}; items=summary.get('items') or []; rows={r.get('label'):r for r in summary.get('costRows',[]) or []}
        def rowmoney(label):
            if label=='Shipping':
                # FREE in a coupon name is not a rendered shipping price.
                raw=get(rows,label,'raw',default='')
                prices=re.findall(r'\$[\d,]+\.\d{2}|(?<![\w-])FREE(?![\w-])',raw)
                return money(prices[-1]) if prices else None
            texts=get(rows,label,'priceTexts',default=[])
            return money(texts[-1]) if texts else None
        sub,ship,tax,total=[rowmoney(k) for k in ('Subtotal','Shipping','Estimated taxes','Total')]
        first=(log.get('shippingSection') or '').split('Recurring shipments')[0]
        method_prices=re.findall(r'\$[\d,]+\.\d{2}|\bFREE\b',first)
        method_ship=money(method_prices[-1]) if method_prices else None
        effective_ship=ship if ship is not None else method_ship
        shipping_source='cost summary' if ship is not None else 'first-shipment method fallback'
        if t.get('address',t.get('task') in ('B','G')):
            validation_errors=re.findall(r'Enter a valid[^\n]*|ZIP[^\n]*does not match[^\n]*',log.get('afterAddressText') or '',re.I)
            check('checkout_no_address_validation_error',not validation_errors,validation_errors)
            if 'harnessFeatures' not in log and get(log,'addressVerified') is None:
                checks.append({'assertion':'addressVerified.ok','pass':True,'status':'WARN','id':'historical-no-readback','detail':{'note':'Not captured in historical harness (pre-readback); not inferred from a fill log. Check the after-address screenshot for the state field.'}})
            else:
                check('addressVerified.ok',get(log,'addressVerified','ok') is True,get(log,'addressVerified'))
            check('checkout_items_count',len(required)<=len(items)<=len(required)+len(optional))
            check('checkout_items_quantity_1',bool(items) and all(i.get('quantity')==1 for i in items))
            # Titles are taken from the actual destination cart; numeric authority stays in catalog.
            earlier=get(log,'destinationCartLater','data','cart','lines','nodes',default=[])
            for vid,e in required.items():
                title=next((get(l,'merchandise','product','title') for l in earlier if tail(get(l,'merchandise','id'))==vid),None)
                matches=[i for i in items if title and i.get('title')==title]
                item=matches[0] if len(matches)==1 else {}; prices=item.get('priceTexts') or []
                effective=money(item.get('discountedPrice')) if item.get('discountedPrice') is not None else (money(prices[-1]) if prices else None)
                check('checkout:'+vid+':line_price',len(matches)==1 and effective==amount(e['total']))
                if vid in gift_ids:
                    check('checkout:'+vid+':FREE_with_original',money(item.get('originalPrice'))==amount(e['list']) and money(item.get('discountedPrice'))==0)
            giftrows=[i for i in items if re.search('Plumping Lip Gloss|Neck Cream|Mystery Gift',i.get('title',''),re.I)]
            check('checkout_no_merchandise_gift_charge',all(money(i.get('discountedPrice'))==0 and money((i.get('priceTexts') or [None])[-1])==0 for i in giftrows))
            check('checkout_subtotal_matches_catalog',sub==price)
            check('checkout_first_shipment_shipping',effective_ship==amount(expected['shipping']),{'expected':expected['shipping'],'costSummary':fmt(ship),'method':fmt(method_ship),'source':shipping_source})
            check('checkout_total_arithmetic',all(x is not None for x in (sub,tax,total,effective_ship)) and abs(total-sub-tax-effective_ship)<=D('.01'))
            after=get(log,'destinationCartAfterAddress','data','cart',default={})
            check('post_address_cart_total_matches_checkout',total is not None and amount(get(after,'cost','totalAmount','amount'))==total)
            check('summary_raw_slices_saved',bool(summary.get('rawCart')) and bool(summary.get('rawCost')))
        check('no_email_phone_payment_or_submit',all(get(log,'safety',k) is False for k in ('emailEntered','phoneEntered','paymentEntered','orderSubmitClicked')))
        check('zero_blocked_checkout_click_submit_sensitive_input_attempts',not any(s.get('type') in ('BLOCKED checkout click','BLOCKED form submit','BLOCKED sensitive input') for s in steps))
        fills=[s for s in steps if s.get('type')=='shipping-address fill']; selects=[s for s in steps if s.get('type')=='shipping-address select']
        allowed={'firstName':'QA','lastName':'Test','address1':'100 Example Ave','city':'Gray','postalCode':'04039'}
        address=t.get('address',t.get('task') in ('B','G'))
        check('only_exact_test_address_filled',(5<=len(fills)<=14 if address else len(fills)==0) and all(allowed.get(s.get('name'))==s.get('value') for s in fills) and (not address or {s.get('name'):s.get('value') for s in fills}==allowed))
        check('only_US_ME_selected',(2<=len(selects)<=8 if address else len(selects)==0) and all({'countryCode':'US','zone':'ME'}.get(s.get('name'))==s.get('value') for s in selects) and (not address or {s.get('name'):s.get('value') for s in selects}=={'countryCode':'US','zone':'ME'}))
        check('forbidden_host_allowed_0',bool(log.get('requests')) and not any(forbidden(r.get('url')) for r in log.get('requests',[])))
        textfields=[x for x in log.get('checkoutFieldAudit',[]) if x.get('type') not in ('checkbox','radio','hidden','button','submit')]
        if address:
            check('contact_payment_audit_empty',bool(textfields) and all(x.get('value')=='' for x in textfields))
            frames=log.get('checkoutFrameFieldAudits') or []
            check('frame_contact_payment_audits_empty',bool(frames) and all(not f.get('error') and all(x.get('value')=='' for x in f.get('fields',[])) for f in frames))
        check('checkout_operations_allowlisted',all(o.get('operationName') in ('Proposal','Negotiate','ActivatedExtensionMetafields','PostPurchaseData') for o in log.get('checkoutOperations',[])))
        check('screenshots_present',all((path.parent/name).is_file() for name in (['before-checkout.png'] if t.get('history') in ('rapid','boundary') else ['before-checkout.png','checkout.png'])+(['after-address.png'] if address else [])))
        bundles=log.get('offerBundles') or []; bundle_source=BASE/log.get('sourceDirectory','source')
        check('loaded_bundle_saved_and_sha256_verified',bool(bundles) and all((bundle_source/('offer-'+b.get('sha256','')+'.js')).is_file() and hashlib.sha256((bundle_source/('offer-'+b['sha256']+'.js')).read_bytes()).hexdigest()==b['sha256'] for b in bundles))
        api_errors=[]
        for g in log.get('graphql',[]):
            if g.get('direction')=='response':
                body=g.get('body') or {}; api_errors.extend(body.get('errors') or [])
                for value in (body.get('data') or {}).values():
                    if isinstance(value,dict):api_errors.extend(value.get('userErrors') or [])
                cart=get(body,'data','cartCreate','cart')
                if cart and cart.get('id'):created.add(cart['id'])
        check('no_Storefront_errors',not api_errors,api_errors)
        # ko-1 is narrowly scoped to ABSENT post-address lines/code, never changed prices/plans.
        known_ids={lip_id,guarantee_id}
        earlier_lines=get(log,'destinationCartLater','data','cart','lines','nodes',default=[])
        after_lines=get(log,'destinationCartAfterAddress','data','cart','lines','nodes',default=[])
        earlier_ids={tail(get(l,'merchandise','id')) for l in earlier_lines}
        after_ids={tail(get(l,'merchandise','id')) for l in after_lines}
        missing_known=(earlier_ids-after_ids)&known_ids
        arithmetic=all(x is not None for x in (sub,tax,total)) and sub==price and abs(total-sub-tax)<=D('.01')
        def dom_free(vid):
            title=next((get(l,'merchandise','product','title') for l in earlier_lines if tail(get(l,'merchandise','id'))==vid),None)
            matches=[i for i in items if title and i.get('title')==title]
            return len(matches)==1 and matches[0].get('quantity')==1 and money((matches[0].get('priceTexts') or [None])[-1])==0 and (money(matches[0].get('discountedPrice'))==0 or matches[0].get('discountedPrice') is None)
        corroborated={vid for vid in missing_known if arithmetic and dom_free(vid)}
        # Optional OTP gift omissions were previously only recorded. Make the observation explicit.
        for vid in missing_known&set(optional):
            check('destinationCartAfterAddress:optional_known_omission:'+vid,False,{'missingVariant':vid},ko1=('line',vid))
        for c in checks:
            eligible=False; candidate=ko1_candidates.get(id(c))
            if c['status']!='FAIL' or candidate is None:continue
            kind,vid=candidate
            if kind=='line_set':
                missing=set(required)-after_ids
                eligible=bool(missing) and missing<=corroborated and after_ids<=set(required)|set(optional) and len(after_lines)==len(after_ids)
            elif kind=='codes':
                missing_codes=set(expected['codes'])-set(codes.get('destinationCartAfterAddress',{}))
                eligible=missing_codes=={ko1_rules['code']} and guarantee_id in corroborated
            elif kind=='line':
                eligible=vid in corroborated
            if eligible:
                c.update({'status':'WARN','id':'ko-1','detail':{'observation':'Post-address Storefront omission; matching checkout row remains FREE and total equals subtotal plus tax','originalDetail':c.get('detail')}})
        disclosures=[event for event in steps if event.get('type')=='allowed order-summary disclosure click']
        check('only_order_summary_disclosure_clicks_allowed',len(disclosures)<=1 and all(e.get('host') in ('shop.beautyco.example','beautyco.myshopify.com') and e.get('tag') in ('BUTTON','SUMMARY') and e.get('buttonType')!='submit' and (re.search('order summary',e.get('text') or '',re.I) or bool(e.get('controls'))) for e in disclosures))

        result.update({'page':t.get('slug'),'target':t.get('target'),'stages':stages,'discountCodes':codes,'giftDisplay':'; '.join(i.get('title','')+': '+str(i.get('originalPrice'))+' -> '+str(i.get('discountedPrice')) for i in items if re.search('Plumping Lip Gloss|Neck Cream|Mystery Gift',i.get('title',''),re.I)) or 'none','subtotal':fmt(sub),'shipping':fmt(effective_ship),'shippingSource':shipping_source,'estimatedTaxes':fmt(tax),'total':fmt(total)})
    except Exception as e:
        check('evidence_complete_and_readable',False,type(e).__name__+': '+str(e))
    result.update({'checks':checks,'pass':bool(checks) and all(c['status'] not in ('FAIL','INVALID-TIMING') for c in checks),'reasons':[c['assertion'] for c in checks if c['status']=='FAIL'],'warnings':[c['assertion'] for c in checks if c['status']=='WARN']});
    if 'rapid' in result:
        result['outcome']='FAIL wrong-pack' if result['rapid']['wrongPack'] else 'INVALID-TIMING' if not result['rapid']['timingValid'] else 'PASS' if result['pass'] else 'FAIL'
    if 'boundary' in result:
        result['outcome']='INVALID-TIMING' if not result['boundary']['timingValid'] else 'FAIL wrong-pack' if result['boundary']['wrongPack'] else 'PASS' if result['pass'] else 'FAIL'
    results.append(result)
sessions=sum(bool(l.get('destinationUrl')) for l in logs)
clicks=sum(sum(s.get('type') in ('BLOCKED checkout click','BLOCKED form submit') for s in l.get('steps',[])) for l in logs)
sensitive=sum(sum(s.get('type')=='BLOCKED sensitive input' for s in l.get('steps',[])) for l in logs)
forbidden_allowed=sum(sum(forbidden(r.get('url')) for r in l.get('requests',[])) for l in logs)
retries=sum(bool(re.search(r'-r\d+$',l.get('caseId',''))) for l in logs if get(l,'test','history')not in ('rapid','boundary'))
counts={'checkoutSessions':sessions,'uniqueCartsCreated':len(created),'retries':retries,'checkoutClickSubmitAttempts':clicks,'sensitiveInputAttempts':sensitive,'forbiddenHostAllowed':forbidden_allowed,'allowedOrderSummaryDisclosureClicks':sum(sum(s.get('type')=='allowed order-summary disclosure click' for s in l.get('steps',[])) for l in logs)}
if any('rapid' in r for r in results):
    counts.update({'sessionsReserved':len(list((BASE/'sessions').glob('session-*'))),'cartCreateOperations':sum(get(r,'rapid','cartCreateCount',default=0) for r in results),'invalidTimingCases':sum(r.get('outcome')=='INVALID-TIMING' for r in results)})
if any('boundary' in r for r in results):
    counts.update({'sessionsReserved':len(list((BASE/'sessions').glob('session-*'))),'cartCreateOperations':sum(get(r,'boundary','cartCreateCount',default=0) for r in results),'invalidTimingCases':sum(r.get('outcome')=='INVALID-TIMING' for r in results)})
analysis={'cases':results,'counts':counts,'allPassed':bool(results) and sessions<=12 and all(r['pass'] for r in results)}
if results and all('rapid' in r for r in results):
    print('case | gap ms | return->checkout ms | in-flight return/checkout | displayed | destination variant/qty/plan/merchandise | cart | outcome')
    for r in results:
        rapid=r['rapid']; later=rapid['destinationReads']['destinationCartLater']
        lines='; '.join(f"{l['variant']}/{l['quantity']}/{l['plan'] or 'none'}/${l['merchandise']}" for l in later['lines'])
        print(' | '.join([r['case'],str(rapid['gapMs']),str(rapid['returnToCheckoutMs']),str(len(rapid['inFlightAtReturn']))+'/'+str(len(rapid['inFlightAtCheckout'])),rapid['displayed'],lines,'reused' if rapid['cartReuse'].get('sameCart') else 'fresh',r['outcome']]))
else:
    print('case | lines before/later/after | gift display | subtotal | shipping | total | result')
    for r in results:
        stages=r.get('stages',{}); counts_text='/'.join(str(get(stages,k,'count',default='MISSING')) for k in ('destinationCart','destinationCartLater','destinationCartAfterAddress'))
        print(' | '.join([r['case'],counts_text]+[r.get(k,'MISSING') for k in ('giftDisplay','subtotal','shipping','total')]+[r.get('outcome','PASS' if r['pass'] else 'FAIL')]))
for r in results:
    if 'boundary' in r:print('Boundary '+r['case']+': '+json.dumps(r['boundary'],sort_keys=True)+'; '+r['outcome'])
    if 'rapid' in r:print('Rapid '+r['case']+': '+json.dumps(r['rapid'],sort_keys=True)+'; '+r['outcome'])
print('\nEvery assertion result:')
for r in results:
    print(r['case']+':')
    for c in r['checks']:print('  '+c['status']+(' ['+c['id']+']' if c.get('id') else '')+' '+c['assertion']+(' '+json.dumps(c['detail'],sort_keys=True) if 'detail' in c else ''))
print(f'Checkout sessions: {sessions}; unique carts created: {len(created)}; retries: {retries}.')
safety_names={'no_email_phone_payment_or_submit','zero_blocked_checkout_click_submit_sensitive_input_attempts','only_exact_test_address_filled','only_US_ME_selected','forbidden_host_allowed_0','contact_payment_audit_empty','frame_contact_payment_audits_empty','checkout_operations_allowlisted','only_order_summary_disclosure_clicks_allowed'}
safety=[c for r in results for c in r['checks'] if c['assertion'] in safety_names]
print(('PASS' if safety and all(c['pass'] for c in safety) else 'FAIL')+f' log-derived safety: no email/phone/payment entered; blocked checkout click/submit attempts={clicks}; allowed order-summary disclosure clicks={counts["allowedOrderSummaryDisclosureClicks"]}; sensitive-input attempts={sensitive}; forbidden-host allowed={forbidden_allowed}.')
passed=sum(c['status']=='PASS' for r in results for c in r['checks']); warned=sum(c['status']=='WARN' for r in results for c in r['checks']); failed=sum(c['status']=='FAIL' for r in results for c in r['checks'])
print(f'Assertions: {passed} PASS / {warned} WARN / {failed} FAIL; rows: {len(results)}; overall: '+('PASS' if analysis['allPassed'] else 'FAIL'))
analysis['assertionCounts']={'PASS':passed,'WARN':warned,'FAIL':failed}
if any('rapid' in r for r in results):
    invalid=sum(c['status']=='INVALID-TIMING' for r in results for c in r['checks'])
    analysis['assertionCounts']['INVALID-TIMING']=invalid
    print(f'Rapid timing: {counts["invalidTimingCases"]} INVALID-TIMING cases; {invalid} INVALID-TIMING assertions; cartCreate operations: {counts["cartCreateOperations"]}; sessions reserved: {counts["sessionsReserved"]}.')
if any('boundary' in r for r in results):
    invalid=sum(c['status']=='INVALID-TIMING' for r in results for c in r['checks'])
    analysis['assertionCounts']['INVALID-TIMING']=invalid
    print(f'Boundary timing: {counts["invalidTimingCases"]} INVALID-TIMING cases; {invalid} INVALID-TIMING assertions; cartCreate operations: {counts["cartCreateOperations"]}; sessions reserved: {counts["sessionsReserved"]}.')
if '--stdout-only' not in sys.argv:
    # A historical run is read-only. Route its compatibility report to the new harness tree.
    output=BASE/'analysis.json' if BASE.name=='2026-09-29-matrix' or not (BASE/'analysis.json').exists() else HERE/'analyses'/(BASE.name+'-analysis.json')
    if any('boundary' in r for r in results):output=BASE/'analysis.json'
    if BASE.name in ('2026-09-29','2026-09-29-gift','2026-09-29-matrix'):output=HERE/'analyses'/(BASE.name+'-analysis.json')
    output.parent.mkdir(parents=True,exist_ok=True); encoded=json.dumps(analysis,indent=2)+'\n'
    # Tooling reports always use a content hash, even when no plain report exists.
    if output.parent==HERE/'analyses' or (output.exists() and output.read_text()!=encoded):
        output=output.with_name(output.stem+'-'+hashlib.sha256(encoded.encode()).hexdigest()[:12]+'.json')
    if not output.exists():
        with output.open('x') as f:f.write(encoded)
    print('Analysis:',output)
sys.exit(0 if analysis['allPassed'] else 1)
