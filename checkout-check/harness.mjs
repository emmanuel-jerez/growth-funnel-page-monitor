import {chromium} from '/home/emi/.local/share/pnpm/store/v11/links/@/playwright/1.63.0/fe1f8ae18aeed1527a84e9e4148b9e1560cc1d20616d8596f789a0569a536ae1/node_modules/playwright/index.mjs';
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {expectedFor} from './expectations.mjs';
import {enginePage,expectedForCase,pinEnginePages,attachEngineBundleCapture,annotateEngineCase} from './engine-pages.mjs';
import {loadCatalog,captureCatalog} from './catalog-provenance.mjs';
const workspaceRoot=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const query=await fs.readFile(new URL('../purchase-evidence/cart-query.graphql',import.meta.url),'utf8');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const launchBrowser=()=>chromium.launch({headless:true,executablePath:'/home/emi/.cache/ms-playwright/chromium_headless_shell-1161/chrome-linux/headless_shell',args:['--disable-dev-shm-usage']});
// Count fields, excluding a mutation declaration named cartCreate; batches sum their bodies.
export function countCartCreates(body){
 if(Array.isArray(body))return body.reduce((total,item)=>total+countCartCreates(item),0);
 return [...(body?.query||'').replace(/\bmutation\s+\w+\s*\(/g,'(').matchAll(/\bcartCreate\s*\(/g)].length;
}
function storefrontOperations(body){
 const bodies=Array.isArray(body)?body:[body];
 return [...new Set(bodies.flatMap(item=>[...(item?.query||'').matchAll(/\b(cart[A-Z]\w*)\s*\(/g)].map(m=>m[1])))];
}
// Reserve before dispatch. Exclusive directories conservatively count interrupted attempts.
export async function reserveBoundaryCreates(runRoot,caseId,cap,count){
 await fs.mkdir(`${runRoot}/cart-create-operations`,{recursive:true});
 for(let n=0;n<count;n++){
  let reserved=false;
  for(let i=1;i<=cap;i++){try{await fs.mkdir(`${runRoot}/cart-create-operations/op-${i}`);await fs.writeFile(`${runRoot}/cart-create-operations/op-${i}/case-id.txt`,caseId+'\n',{flag:'wx'});reserved=true;break;}catch(e){if(e.code!=='EEXIST')throw e;}}
  if(!reserved)return false;
 }
 return true;
}
export async function attachCartCreateBudget(ctx,runRoot,t,log,stamp){
 const cap=t.cartCreateCap??(t.history==='boundary'?24:null);
 if(cap===null)return;
 await fs.mkdir(`${runRoot}/cart-create-operations`,{recursive:true});
 return ctx.route('**/*',async route=>{
  const request=route.request(),u=new URL(request.url());
  if(u.hostname==='beautyco.myshopify.com'&&/\/api\/[^/]+\/graphql/.test(u.pathname)){
   const body=JSON.parse(request.postData()||'{}');
   if(!await reserveBoundaryCreates(runRoot,t.id,cap,countCartCreates(body))){
    if(log.boundary)log.boundary.budgetExceeded=true;else log.cartCreateBudgetExceeded=true;
    log.blockedRequests.push({...stamp(),url:request.url(),method:request.method(),reason:'cartCreate budget exhausted',status:'BLOCKED'});await route.abort('blockedbyclient');return;
   }
  }
  await route.fallback();
 });
}
// Locate observer points in the loaded engine bytes; no global debug flag or code replacement.
export function boundaryProbeLocations(source){
 const patterns=[['decision',/getCheckoutUrl\(\w+\)\{(?=return this\.isSynced\()/g],['return-check',/updateCartDebounced\(\w+\)\{/g],['save',/saveCartState\(\w+\)\{/g]];
 return patterns.map(([kind,pattern])=>{
  const matches=[...source.matchAll(pattern)];if(matches.length!==1)throw Error('Boundary probe ambiguous/unavailable: '+kind);
  const offset=matches[0].index+matches[0][0].length,prefix=source.slice(0,offset),lines=prefix.split('\n');
  return {kind,lineNumber:lines.length-1,columnNumber:lines.at(-1).length};
 });
}
export async function attachBoundaryProbes(client,bundleUrl,timing={}){
 const setupStart=Date.now();
 const scripts=[];client.on('Debugger.scriptParsed',event=>scripts.push(event));
 const enableStart=Date.now();await client.send('Debugger.enable');timing.debuggerEnableRoundTripMs=Date.now()-enableStart;
 const want=new URL(bundleUrl),script=scripts.find(event=>{try{const url=new URL(event.url);return url.origin===want.origin&&url.pathname===want.pathname;}catch{return false;}});
 if(!script)throw Error('Boundary loaded engine script unavailable');
 const {scriptSource}=await client.send('Debugger.getScriptSource',{scriptId:script.scriptId});
 const probes=[];
 for(const point of boundaryProbeLocations(scriptSource)){
  const {kind,...location}=point;
  const condition=`(window.__qaBoundaryEvent({kind:${JSON.stringify(kind)},epochMs:Date.now(),packageType:arguments[0]?.packageType??arguments[0],state:${kind==='save'?'arguments[0]':'this.cartState'},isUpdating:this.isUpdating,purchaseMode:this.purchaseMode,synced:${kind==='save'?'null':'this.isSynced(arguments[0])'}}),false)`;
  const probe=await client.send('Debugger.setBreakpoint',{location:{scriptId:script.scriptId,...location},condition});
  if(probe.actualLocation.lineNumber!==location.lineNumber||probe.actualLocation.columnNumber<location.columnNumber||probe.actualLocation.columnNumber-location.columnNumber>100)throw Error('Boundary probe resolved outside method entry: '+kind);
  probes.push({kind,requestedLocation:location,actualLocation:probe.actualLocation});
 }
 timing.totalProbeSetupMs=Date.now()-setupStart;
 return probes;
}
const forbidden=h=>['deals.beautyco.example','amazon.beautyco.example'].includes(h)||h==='intelligems.io'||h.endsWith('.intelligems.io');
const tracking=h=>['googletagmanager.com','google-analytics.com','clarity.ms','facebook.net','tiktok.com','postscript.io','alia-prod.com','hotjar.com','posthog.com'].some(x=>h===x||h.endsWith('.'+x));
export async function run(t,runDir){
 t={...t,history:t.history??'settled'};
 if(!['settled','reused','rapid','boundary'].includes(t.history))throw Error('Invalid history');
 if(!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(t.id)||!/^eg41-[a-z0-9-]+$/.test(t.slug)||![1,2].includes(t.box)||typeof t.mobile!=='boolean'||typeof t.address!=='boolean'||! /^[123][so]$/.test(t.target))throw Error('Invalid caseSpec');
 if(t.history==='rapid'&&(t.target!=='1o'||t.address!==false||!(t.slug==='eg41-bof'||enginePage(t.slug))||t.delay!==900))throw Error('Rapid requires eg41-bof or an engine page, 1o, delay 900, address false');
 if(t.history==='boundary'&&(!enginePage(t.slug)?.buyboxes.includes(t.box)||t.target!=='1o'||t.address!==false||!Number.isInteger(t.gapMs)||t.gapMs<0||!Number.isInteger(t.returnToCtaMs)||t.returnToCtaMs<0))throw Error('Boundary requires a listed engine page/buybox, 1o, address false and nonnegative integer gapMs/returnToCtaMs');
 if((t.history==='boundary'||t.cartCreateCap!=null)&&(!Number.isInteger(t.cartCreateCap??24)||(t.cartCreateCap??24)<1||(t.cartCreateCap??24)>24))throw Error('Boundary/budgeted cartCreate cap must be 1..24');
 const runRoot=path.resolve(runDir);
 const registryFile=t.registryFile||`${runRoot}/source/live-intents.json`;
 const registryBytes=await fs.readFile(registryFile);
 const registry=JSON.parse(registryBytes);
 const catalogInput=await loadCatalog(t.catalogFile),catalog=catalogInput.catalog;
 const expected=expectedForCase(t.history==='boundary'?{...t,history:'rapid',delay:900}:t,catalog,registry);
 await fs.mkdir(`${runRoot}/cases`,{recursive:true});
 const dir=`${runRoot}/cases/${t.id}`;await fs.mkdir(dir); // fail on reuse; immutable case outputs
 const out=dir; // Route capture keeps exclusive writes, now within this immutable case.
 await fs.mkdir(`${dir}/source`);
 const catalogProvenance=await captureCatalog(catalogInput,dir);
 await fs.writeFile(`${dir}/source/live-intents.json`,registryBytes,{flag:'wx'});
 t={...t,registryFile:path.relative(workspaceRoot,`${dir}/source/live-intents.json`)};
 await fs.writeFile(`${dir}/expected.json`,JSON.stringify(expected,null,2),{flag:'wx'});
 const browser=await launchBrowser();
 const start=Date.now(),log={caseId:t.id,test:t,sourceDirectory:`cases/${t.id}/source`,harnessFeatures:{addressReadback:true,orderSummaryDisclosure:true},startedAt:new Date().toISOString(),registry:{version:registry.version,updatedAt:registry.updatedAt},pageUrl:`https://beauty-co-funnels.webflow.io/offers/${t.slug||'eg41-bof'}?nc=${Date.now()}`,expected:enginePage(t.slug)?.packages??catalog.pages.find(p=>p.slug===(t.slug||'eg41-bof')).offers[0].packages,steps:[],blockedRequests:[],requests:[],graphql:[],scriptUrls:[],offerBundles:[],errors:[],safety:{emailEntered:false,phoneEntered:false,paymentEntered:false,orderSubmitClicked:false}};
 log.catalogProvenance=catalogProvenance;
 const ctx=await browser.newContext({viewport:t.mobile?{width:390,height:844}:{width:1440,height:1000},isMobile:!!t.mobile,hasTouch:!!t.mobile,serviceWorkers:'block'});
 let api,active=0,closing=false,checkoutHost,productionRedirect=false;const ids=new Set(),pending=[];const modesByRoot={};
 const stamp=()=>({at:new Date().toISOString(),ms:Date.now()-start});
 await ctx.exposeBinding('__qaEvent',(_,event)=>log.steps.push({...stamp(),...event}));
 // Independent evidence observers: inherited routing/guards above stay byte-identical.
 const rapidRequests=new Map(),rapidPending=[];
 if(t.history==='rapid'){
  log.rapid={requests:[],clicks:[]};
  ctx.on('request',request=>{
   const u=new URL(request.url());
   if(u.hostname!=='beautyco.myshopify.com'||!/\/api\/[^/]+\/graphql/.test(u.pathname))return;
   const body=JSON.parse(request.postData()||'{}');
   const entry={id:`sf-${log.rapid.requests.length+1}`,sentEpochMs:Date.now(),body,operations:storefrontOperations(body),cartCreateCount:countCartCreates(body)};
   rapidRequests.set(request,entry);log.rapid.requests.push(entry);
  });
  ctx.on('response',response=>{const entry=rapidRequests.get(response.request());if(entry){entry.arrivedEpochMs=Date.now();rapidPending.push(response.json().then(body=>{entry.response=body;}).catch(e=>{entry.responseCaptureError=e.message;}));}});
  ctx.on('requestfinished',request=>{const entry=rapidRequests.get(request);if(entry)entry.finishedEpochMs=Date.now();});
  ctx.on('requestfailed',request=>{const entry=rapidRequests.get(request);if(entry){entry.finishedEpochMs=Date.now();entry.error=request.failure()?.errorText;}});
  if(enginePage(t.slug)){await pinEnginePages(`${dir}/source`,log,`cases/${t.id}/source`);attachEngineBundleCapture(ctx,enginePage(t.slug),`${dir}/source`,log,rapidPending);}
  await ctx.exposeBinding('__qaRapidClick',(_,event)=>{log.rapid.clicks.push(event);});
  await ctx.addInitScript(()=>{
   window.addEventListener('click',e=>{
    if(location.hostname!=='beauty-co-funnels.webflow.io'||!location.pathname.startsWith('/offers/'))return;
    const el=e.target.closest('[os-option],[data-action="submit"]');if(!el)return;
    window.__qaRapidClick({epochMs:Date.now(),option:el.getAttribute('os-option'),action:el.getAttribute('data-action'),box:el.closest('#main-offer,#main-offer-2')?.id});
   },true);
  });
 }
 const boundaryRequests=new Map(),boundaryPending=[];
 if(t.history==='boundary'){
  log.boundary={requests:[],clicks:[]};
  ctx.on('request',request=>{
   const u=new URL(request.url());
   if(u.hostname!=='beautyco.myshopify.com'||!/\/api\/[^/]+\/graphql/.test(u.pathname))return;
   const body=JSON.parse(request.postData()||'{}');
   const entry={id:`sf-${log.boundary.requests.length+1}`,sentEpochMs:Date.now(),body,operations:storefrontOperations(body),cartCreateCount:countCartCreates(body)};
   boundaryRequests.set(request,entry);log.boundary.requests.push(entry);
  });
  ctx.on('response',response=>{const entry=boundaryRequests.get(response.request());if(entry){entry.arrivedEpochMs=Date.now();boundaryPending.push(response.json().then(body=>{entry.response=body;}).catch(e=>{entry.responseCaptureError=e.message;}));}});
  ctx.on('requestfinished',request=>{const entry=boundaryRequests.get(request);if(entry)entry.finishedEpochMs=Date.now();});
  ctx.on('requestfailed',request=>{const entry=boundaryRequests.get(request);if(entry){entry.finishedEpochMs=Date.now();entry.error=request.failure()?.errorText;}});
  if(enginePage(t.slug)){await pinEnginePages(`${dir}/source`,log,`cases/${t.id}/source`);attachEngineBundleCapture(ctx,enginePage(t.slug),`${dir}/source`,log,boundaryPending);}
  await ctx.exposeBinding('__qaBoundaryClick',(_,event)=>{log.boundary.clicks.push(event);});
  await ctx.addInitScript(()=>{
   window.addEventListener('click',e=>{
    if(location.hostname!=='beauty-co-funnels.webflow.io'||!location.pathname.startsWith('/offers/'))return;
    const el=e.target.closest('[os-option],[data-action="submit"]');if(!el)return;
    window.__qaBoundaryLastClick=Date.now();window.__qaBoundaryClick({epochMs:window.__qaBoundaryLastClick,option:el.getAttribute('os-option'),action:el.getAttribute('data-action'),box:el.closest('#main-offer,#main-offer-2')?.id});
   },true);
  });
 }
 await ctx.addInitScript(()=>{
  const original=window.setTimeout;window.setTimeout=function(fn,delay,...args){if(delay===1000&&String(fn).includes('preloadCart'))window.__qaPreloadScheduled=Date.now();return original.call(this,fn,delay,...args);};
  window.__qaIsOrderSummaryDisclosure=el=>{
   if(!['shop.beautyco.example','beautyco.myshopify.com'].includes(location.hostname)||!el?.matches('button,summary'))return false;
   const accessible=e=>[e.getAttribute('aria-label'),...(e.getAttribute('aria-labelledby')||'').split(/\s+/).filter(Boolean).map(id=>document.getElementById(id)?.textContent),e.innerText].filter(Boolean).join(' ').trim();
   const name=accessible(el);
   if((el.tagName==='BUTTON'&&el.type==='submit')||/pay|payment|submit|continue|complete|finalize/i.test(name))return false;
   const controls=(el.getAttribute('aria-controls')||'').split(/\s+/).filter(Boolean);
   return /order summary/i.test(name)||controls.some(id=>{const region=document.getElementById(id);return region&&(/order[-_ ]?summary/i.test(id)||/order summary/i.test(accessible(region)));});
  };
  document.addEventListener('click',e=>{const el=e.target.closest('button,summary,a,[os-option],[data-qz-mode-toggle],[data-qz-concern]');if(!el)return;const isOffer=location.hostname==='beauty-co-funnels.webflow.io'&&location.pathname.startsWith('/offers/');if(!isOffer){if(window.__qaIsOrderSummaryDisclosure(el)){window.__qaEvent({type:'allowed order-summary disclosure click',text:el.getAttribute('aria-label')||el.innerText,tag:el.tagName,buttonType:el.type||null,controls:el.getAttribute('aria-controls'),host:location.hostname});return;}e.preventDefault();e.stopImmediatePropagation();window.__qaEvent({type:'BLOCKED checkout click',text:el.innerText});return;}window.__qaEvent({type:'dom-click',epochMs:Date.now(),text:el.innerText?.slice(0,150),option:el.getAttribute('os-option'),action:el.getAttribute('data-action'),box:el.closest('#main-offer,#main-offer-2')?.id});},true);
  document.addEventListener('submit',e=>{if(location.hostname!=='beauty-co-funnels.webflow.io'){e.preventDefault();e.stopImmediatePropagation();window.__qaEvent({type:'BLOCKED form submit'});}},true);
  document.addEventListener('beforeinput',e=>{if(location.hostname!=='beauty-co-funnels.webflow.io'&&/email|phone|tel|card|credit|security|payment/i.test([e.target.name,e.target.id,e.target.type,e.target.autocomplete].join(' '))){e.preventDefault();window.__qaEvent({type:'BLOCKED sensitive input'});}},true);
 });
 await ctx.route('**/*',async route=>{
  const r=route.request(),u=new URL(r.url()),body=r.postData()||'',nav=r.isNavigationRequest();
  const block=async reason=>{log.blockedRequests.push({...stamp(),url:r.url(),method:r.method(),reason,status:'BLOCKED'});await route.abort('blockedbyclient').catch(()=>{});};
  if(forbidden(u.hostname)){if(nav&&['deals.beautyco.example','amazon.beautyco.example'].includes(u.hostname))productionRedirect=true;return block('forbidden production/Intelligems host');}
  if(tracking(u.hostname))return block('tracking host');
  if(nav && r.frame()===r.frame().page().mainFrame()){
   if(u.hostname==='beauty-co-funnels.webflow.io'&&!u.pathname.startsWith('/offers/'))return block('outside staging offers');
   if(u.hostname!=='beauty-co-funnels.webflow.io'){
    if(!['shop.beautyco.example','beautyco.myshopify.com'].includes(u.hostname))return block('unexpected checkout host');
    checkoutHost=u.hostname;log.destinationUrl??=r.url();log.navigationAt??=stamp();
   }
  }
  if(/(?:SubmitForCompletion|CompleteCheckout|PaymentSession|paymentCreate|orderCreate)/i.test(body)||(/\/(?:payments|orders)(?:\/|$)/i.test(u.pathname)&&!['GET','HEAD'].includes(r.method())))return block('order/payment operation denied');
  if(u.hostname==='shop.beautyco.example'&&!['GET','HEAD','OPTIONS'].includes(r.method())){
   let op;try{op=JSON.parse(body).operationName;}catch{}
   if(!u.pathname.startsWith('/checkouts/internal/graphql')||!['Proposal','Negotiate','ActivatedExtensionMetafields','PostPurchaseData'].includes(op))return block('checkout write outside rate/read operation allowlist');
  }
  const commerce=u.hostname==='beautyco.myshopify.com'&&/\/api\/[^/]+\/graphql/.test(u.pathname);
  if(!['GET','HEAD','OPTIONS'].includes(r.method())&&!commerce&&u.hostname!=='shop.beautyco.example')return block('non-commerce write');
  if(u.hostname==='shop.beautyco.example'&&r.method()==='POST'){try{const b=JSON.parse(body);(log.checkoutOperations??=[]).push({...stamp(),url:r.url(),operationName:b.operationName||null});}catch{}}
  if(commerce){api={url:r.url(),headers:{'content-type':'application/json','x-shopify-storefront-access-token':r.headers()['x-shopify-storefront-access-token']}};active++;log.graphql.push({...stamp(),direction:'request',body:JSON.parse(body)});}
  log.requests.push({...stamp(),url:r.url(),method:r.method(),kind:r.resourceType(),status:'ALLOWED'});
  try{
   // Never follow an HTTP redirect inside the API request client. Inspect each Location first.
   const response=await route.fetch({maxRedirects:0,timeout:25000});
   const location=response.headers().location;
   if(location){const next=new URL(location,r.url());if(forbidden(next.hostname)){if(nav)productionRedirect=true;log.blockedRequests.push({...stamp(),url:next.href,method:'GET',status:'BLOCKED',reason:'forbidden HTTP redirect Location'});return route.abort('blockedbyclient');}}
   if(r.resourceType()==='script')log.scriptUrls.push(r.url());
   if(/\/offers\/eg41-quiz-gift-pack[^/]*\.js(?:\?|$)/.test(r.url())){const bytes=await response.body(),hash=createHash('sha256').update(bytes).digest('hex');log.offerBundles.push({url:r.url(),sha256:hash,status:response.status()});try{await fs.writeFile(`${out}/source/offer-${hash}.js`,bytes,{flag:'wx'});}catch(e){if(e.code!=='EEXIST')throw e;}}
   if(commerce){try{const data=await response.json();log.graphql.push({...stamp(),direction:'response',body:data});for(const v of Object.values(data.data||{})){const c=v?.cart||v;if(c?.id?.startsWith('gid://shopify/Cart/'))ids.add(c.id);}}catch{}}
   await route.fulfill({response});
  }catch(e){if(!closing)log.errors.push('request: '+u.origin+u.pathname+' '+e.message.slice(0,180));await route.abort().catch(()=>{});}finally{if(commerce)active--;}
 });
 const page=await ctx.newPage();page.setDefaultTimeout(12000);page.on('pageerror',e=>log.errors.push(e.message));page.on('dialog',d=>d.dismiss());
 await attachCartCreateBudget(ctx,runRoot,t,log,stamp);
 async function shot(path,fullPage=false){try{await page.screenshot({path,fullPage,timeout:10000});}catch(e){log.errors.push('Screenshot font/render timeout; CDP fallback: '+e.message.slice(0,120));const client=await ctx.newCDPSession(page);const metrics=await client.send('Page.getLayoutMetrics');const clip=fullPage?{x:0,y:0,width:Math.min(metrics.cssContentSize.width,2000),height:Math.min(metrics.cssContentSize.height,20000),scale:1}:undefined;const result=await client.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:fullPage,...(clip?{clip}:{})});await fs.writeFile(path,Buffer.from(result.data,'base64'),{flag:'wx'});await client.detach();}}
 const root=t.box===2?'#main-offer-2':'#main-offer';
 async function safeOffer(){if(productionRedirect)throw Error('blocked: production redirect');const u=new URL(page.url());if(u.hostname!=='beauty-co-funnels.webflow.io'||!u.pathname.startsWith('/offers/'))throw Error('not staging offer');}
 async function state(){return page.evaluate(()=>{const k=Object.keys(sessionStorage).find(k=>k.endsWith('_PRELOAD'));return k?JSON.parse(sessionStorage.getItem(k)):null;});}
 async function detail(id){log.graphql.push({...stamp(),direction:'request',source:'harness-read',body:{query,variables:{id}}});if(!api||forbidden(new URL(api.url).hostname))throw Error('unsafe API');const response=await ctx.request.post(api.url,{headers:api.headers,data:{query,variables:{id}},maxRedirects:0,timeout:25000});const data=await response.json();log.graphql.push({...stamp(),direction:'response',source:'harness-read',body:data});log.steps.push({...stamp(),type:'read-only destination/cart query',id});return data;}
 async function settle(code){let stable=0;for(let i=0;i<225;i++){await safeOffer();const s=await state();if(s?.packageType===({'1':'1-jar','2':'2-jars','3':'3-jars'}[code[0]])&&s?.purchaseMode===(code[1]==='s'?'subscription':'buy-once')&&active===0){if(++stable>=5){ids.add(s.cartId);const cart=await detail(s.cartId);log.steps.push({...stamp(),type:'settled',code,state:s,cart});return s;}}else stable=0;await sleep(200);}throw Error('cart did not settle '+code);}
 async function settleAny(){
  let previous='',stable=0;const began=Date.now();
  for(let i=0;i<225;i++){
   await safeOffer();const s=await state(),signature=JSON.stringify(s);
   if(s?.cartId&&s?.packageType&&s?.purchaseMode&&active===0&&signature===previous){stable++;}else stable=0;
   previous=signature;
   if(stable>=10&&Date.now()-began>=3000){ids.add(s.cartId);log.steps.push({...stamp(),type:'settledAny',state:s,activeStorefront:active,stableSamples:stable});return s;}
   await sleep(200);
  }throw Error('quiz cart did not settle');
 }
 async function modeAtRoot(){
  const mode=await page.locator(root).evaluate(el=>{
   const selected=el.querySelector('[data-mode][aria-checked="true"],[data-mode].os--selected');
   if(selected)return selected.getAttribute('data-mode');
   const shown=selector=>[...el.querySelectorAll(selector)].some(x=>getComputedStyle(x).display!=='none'&&getComputedStyle(x).visibility!=='hidden');
   const sub=shown('[data-qz-toggle-sub]'),otp=shown('[data-qz-toggle-otp]');
   return sub&&!otp?'subscription':otp&&!sub?'buy-once':null;
  });
  if(!['subscription','buy-once'].includes(mode))throw Error('Cannot determine purchase mode in '+root);
  modesByRoot[root]=mode;log.steps.push({...stamp(),type:'observed buybox mode',root,mode});return mode;
 }
 async function select(code){
  await safeOffer();await page.locator(`${root} [os-element="card"][os-option="${code[0]}"]`).click();
  const desired=code[1]==='s'?'subscription':'buy-once';
  if(await modeAtRoot()!==desired)await page.locator(`${root} [data-qz-mode-toggle]`).click();
  if(await modeAtRoot()!==desired)throw Error('Purchase mode did not update in '+root);
  log.steps.push({...stamp(),type:'select',code,root,mode:modesByRoot[root]});
 }
 async function quiz(){if(await page.locator('[data-qz-concern]').first().isVisible()){await page.locator('[data-qz-concern]').first().click();await page.locator('[data-qz-submit]').click();return true;}return false;}
 async function snapshot(){log.beforeCheckout={...stamp(),state:await state(),ui:await page.locator(root).evaluate(el=>({text:el.innerText,cards:[...el.querySelectorAll('[os-element="card"]')].map(x=>({option:x.getAttribute('os-option'),class:x.className,aria:x.getAttribute('aria-checked'),text:x.innerText})),toggles:[...el.querySelectorAll('[data-qz-mode-toggle]')].map(x=>({text:x.innerText,class:x.className}))}))};await shot(`${dir}/before-checkout.png`);log.beforeCheckout.screenshotAt=stamp();}
 async function rapidFlow(){
  await select('1o');const initial=await settle('1o');
  const cart=log.steps.findLast(s=>s.type==='settled'&&s.code==='1o').cart;
  const c=cart?.data?.cart,lines=c?.lines?.nodes||[],want=expected.lines[0];
  const verified=!cart.errors&&c?.id===initial.cartId&&lines.length===1&&lines[0].merchandise?.id?.endsWith('/'+want.variantId)&&lines[0].quantity===1&&!lines[0].sellingPlanAllocation&&Number(lines[0].cost?.totalAmount?.amount)===want.total&&Number(c.cost?.subtotalAmount?.amount)===expected.subtotal;
  log.rapid.initial={state:initial,cart,verified};if(!verified)throw Error('Rapid initial 1-pack OTP verification failed');
  const two=page.locator(`${root} [os-element="card"][os-option="2"]`),one=page.locator(`${root} [os-element="card"][os-option="1"]`),cta=page.locator(`${root} [data-action="submit"]`);
  // Prepare CDP before the sequence; screenshot work never gates the CTA click.
  const client=await ctx.newCDPSession(page);
  await safeOffer();await two.click();await sleep(t.delay);await one.click();
  log.beforeCheckout={...stamp(),ui:await page.locator(root).evaluate(el=>{
   const cards=[...el.querySelectorAll('[os-element="card"]')].map(x=>({option:x.getAttribute('os-option'),class:x.className,aria:x.getAttribute('aria-checked'),text:x.innerText}));
   const shown=selector=>[...el.querySelectorAll(selector)].some(x=>getComputedStyle(x).display!=='none'&&getComputedStyle(x).visibility!=='hidden');
   return {text:el.innerText,cards,displayedMode:shown('[data-qz-toggle-otp]')&&!shown('[data-qz-toggle-sub]')?'buy-once':null};
  })};
  log.rapid.screenshot={requestedEpochMs:Date.now(),method:'CDP Page.captureScreenshot started after return; awaited only after CTA'};
  const capture=client.send('Page.captureScreenshot',{format:'png'}).then(async r=>{log.rapid.screenshot.completedEpochMs=Date.now();await fs.writeFile(`${dir}/before-checkout.png`,Buffer.from(r.data,'base64'),{flag:'wx'});}).catch(e=>{log.rapid.screenshot.error=e.message;});
  await sleep(80);await safeOffer();log.checkoutClick=stamp();await cta.click();
  await capture;await client.detach();
  for(let i=0;i<300&&!log.destinationUrl&&!productionRedirect;i++)await sleep(100);
  if(productionRedirect)throw Error('blocked: production redirect');if(!log.destinationUrl)throw Error('no checkout destination');
  await sleep(2500);
  const token=new URL(log.destinationUrl).pathname.match(/\/(?:cart\/c|checkouts\/cn)\/([^/]+)/)?.[1];
  const id=[...ids].find(id=>id.split('/Cart/')[1]?.split('?')[0]===token);
  if(!id)throw Error('cannot identify actual destination cart from URL');
  log.destinationCart=await detail(id);await sleep(2500);log.destinationCartLater=await detail(id);log.checkoutHost=checkoutHost;
  log.checkoutStatus='rapid stopped after destination reads; no fields entered';
  log.result={target:t.target,subtotal:log.destinationCartLater?.data?.cart?.cost?.subtotalAmount,lineCount:log.destinationCartLater?.data?.cart?.lines?.nodes?.length,checkoutStatus:log.checkoutStatus};
 }
 async function boundaryFlow(){
  await select('1o');const initial=await settle('1o');
  const cart=log.steps.findLast(s=>s.type==='settled'&&s.code==='1o').cart;
  const c=cart?.data?.cart,lines=c?.lines?.nodes||[],want=expected.lines[0];
  const verified=!cart.errors&&c?.id===initial.cartId&&lines.length===1&&lines[0].merchandise?.id?.endsWith('/'+want.variantId)&&lines[0].quantity===1&&!lines[0].sellingPlanAllocation&&Number(lines[0].cost?.totalAmount?.amount)===want.total&&Number(c.cost?.subtotalAmount?.amount)===expected.subtotal;
  log.boundary.initial={state:initial,cart,verified};if(!verified)throw Error('Boundary initial 1-pack OTP verification failed');
  const two=page.locator(`${root} [os-element="card"][os-option="2"]`),one=page.locator(`${root} [os-element="card"][os-option="1"]`),cta=page.locator(`${root} [data-action="submit"]`);
  // Prepare CDP before the sequence; screenshot work never gates the CTA click.
  const client=await ctx.newCDPSession(page);
  await ctx.exposeBinding('__qaBoundaryEvent',(_,event)=>log.boundary.events.push(event));
  log.boundary.events=[];
  log.boundary.debuggerPauseCount=0;
  client.on('Debugger.paused',()=>{log.boundary.debuggerPauseCount++;client.send('Debugger.resume').catch(()=>{});});
  log.boundary.probeTiming={startedEpochMs:Date.now()};
  log.boundary.probes=await attachBoundaryProbes(client,enginePage(t.slug).bundleUrl,log.boundary.probeTiming);
  log.boundary.probeTiming.finishedEpochMs=Date.now();
  await page.evaluate(()=>{
   const sample=()=>{const key=Object.keys(sessionStorage).find(k=>k.endsWith('_PRELOAD'));const state=key?JSON.parse(sessionStorage.getItem(key)):null;window.__qaBoundaryEvent({kind:'sample',epochMs:Date.now(),state});};
   sample();window.__qaBoundarySampler=setInterval(sample,50);
  });
  page.on('framenavigated',frame=>{if(frame===page.mainFrame())log.boundary.events.push({kind:'navigation',epochMs:Date.now(),url:frame.url()});});
  await safeOffer();await two.click();
  const twoEpoch=await page.evaluate(()=>window.__qaBoundaryLastClick);
  await sleep(Math.max(0,t.gapMs-(Date.now()-twoEpoch)));await one.click();
  const returnEpoch=await page.evaluate(()=>window.__qaBoundaryLastClick);
  log.beforeCheckout={...stamp(),ui:await page.locator(root).evaluate(el=>{
   const cards=[...el.querySelectorAll('[os-element="card"]')].map(x=>({option:x.getAttribute('os-option'),class:x.className,aria:x.getAttribute('aria-checked'),text:x.innerText}));
   const shown=selector=>[...el.querySelectorAll(selector)].some(x=>getComputedStyle(x).display!=='none'&&getComputedStyle(x).visibility!=='hidden');
   return {text:el.innerText,cards,displayedMode:shown('[data-qz-toggle-otp]')&&!shown('[data-qz-toggle-sub]')?'buy-once':null};
  })};
  log.boundary.screenshot={requestedEpochMs:Date.now(),method:'CDP Page.captureScreenshot started after return; awaited only after CTA'};
  const capture=client.send('Page.captureScreenshot',{format:'png'}).then(async r=>{log.boundary.screenshot.completedEpochMs=Date.now();await fs.writeFile(`${dir}/before-checkout.png`,Buffer.from(r.data,'base64'),{flag:'wx'});}).catch(e=>{log.boundary.screenshot.error=e.message;});
  await sleep(Math.max(0,t.returnToCtaMs-(Date.now()-returnEpoch)));await safeOffer();log.checkoutClick=stamp();await cta.click();
  await capture;
  for(let i=0;i<300&&!log.destinationUrl&&!productionRedirect;i++)await sleep(100);
  if(productionRedirect)throw Error('blocked: production redirect');if(!log.destinationUrl)throw Error('no checkout destination');
  await sleep(2500);
  const token=new URL(log.destinationUrl).pathname.match(/\/(?:cart\/c|checkouts\/cn)\/([^/]+)/)?.[1];
  const id=[...ids].find(id=>id.split('/Cart/')[1]?.split('?')[0]===token);
  if(!id)throw Error('cannot identify actual destination cart from URL');
  log.destinationCart=await detail(id);await sleep(2500);log.destinationCartLater=await detail(id);log.checkoutHost=checkoutHost;
  await client.detach().catch(()=>{});
  log.checkoutStatus='boundary stopped after destination reads; no fields entered';
  log.result={target:t.target,subtotal:log.destinationCartLater?.data?.cart?.cost?.subtotalAmount,lineCount:log.destinationCartLater?.data?.cart?.lines?.nodes?.length,checkoutStatus:log.checkoutStatus};
 }
 try{
  await page.goto(log.pageUrl,{waitUntil:'domcontentloaded',timeout:45000});
  await settleAny();log.didQuiz=await quiz();await settleAny();
  if(t.history==='reused'){
   const code=expected.history.decoyTarget;
   await select(code);const decoyState=await settle(code);
   const cart=log.steps.findLast(s=>s.type==='settled'&&s.code===code).cart;
   const decoyExpected=expectedFor({...t,target:code,history:'settled'},catalog,registry);
   const c=cart?.data?.cart,lines=c?.lines?.nodes||[],pack=decoyExpected.lines[0];
   const line=lines.find(l=>l.merchandise?.id?.split('/').pop()===pack.variantId);
   const verified=!cart.errors&&c?.id===decoyState.cartId&&line?.quantity===1&&(line.sellingPlanAllocation?.sellingPlan?.id?.split('/').pop()||null)===pack.plan&&Number(line.cost?.totalAmount?.amount)===pack.total&&Number(c.cost?.subtotalAmount?.amount)===decoyExpected.subtotal;
   log.historyDecoy={...stamp(),target:code,state:decoyState,cart,verified};
   if(!verified)throw Error('Decoy state/cart verification failed');
   log.historyTargetSelection=stamp();
  }
  if(t.history==='rapid')await rapidFlow();
  else if(t.history==='boundary')await boundaryFlow();
  else {
  await select(t.target);await settle(t.target);
  await snapshot();await safeOffer();log.checkoutClick=stamp();await page.locator(`${root} [data-action="submit"]`).click();
  for(let i=0;i<300&&!log.destinationUrl&&!productionRedirect;i++)await sleep(100);
  if(productionRedirect)throw Error('blocked: production redirect');if(!log.destinationUrl)throw Error('no checkout destination');
  await sleep(2500);
  const token=new URL(log.destinationUrl).pathname.match(/\/(?:cart\/c|checkouts\/cn)\/([^/]+)/)?.[1];const id=[...ids].find(id=>id.split('/Cart/')[1]?.split('?')[0]===token);
  if(!id)throw Error('cannot identify actual destination cart from URL');
  log.destinationCart=await detail(id);await sleep(2500);log.destinationCartLater=await detail(id);log.checkoutHost=checkoutHost;
  await page.waitForLoadState('domcontentloaded',{timeout:15000}).catch(()=>{});await sleep(3000);
  for(let i=0;i<60;i++){const text=await page.locator('body').innerText().catch(()=> '');if(/connection verification|verify (?:you are|you're)|verify your connection|captcha|checking your browser|security verification/i.test(text))break;if(await page.locator('input[name=address1]:visible').count())break;await sleep(500);}
  log.finalCheckoutUrl=page.url();log.checkoutText=await page.locator('body').innerText({timeout:10000});await shot(`${dir}/checkout.png`,true);
  log.checkoutInputs=await page.locator('input,select,button').evaluateAll(els=>els.map(e=>({tag:e.tagName,type:e.type,name:e.name,id:e.id,autocomplete:e.autocomplete,text:e.tagName==='BUTTON'?e.innerText:undefined,placeholder:e.placeholder,required:e.required})));
  if(/connection verification|verify (?:you are|you're)|verify your connection|captcha|checking your browser|security verification/i.test(log.checkoutText))log.checkoutStatus='monitor blocked';
  else log.checkoutStatus='rendered; address not yet entered';
  if(t.address&&log.checkoutStatus!=='monitor blocked'){
   if(!await page.locator('input[name=address1]:visible').count()){log.checkoutStatus='blocked: checkout/address form did not render';}
   else {
    const fill=async(name,value)=>{if(!['firstName','lastName','address1','city','postalCode'].includes(name))throw Error('input not on shipping allowlist');if(new URL(page.url()).hostname!==checkoutHost)throw Error('checkout host changed');await page.locator(`input[name="${name}"]:not([aria-hidden="true"]):visible`).fill(value);log.steps.push({...stamp(),type:'shipping-address fill',name,value});};
    await page.locator('select[name=countryCode]:visible').selectOption('US');log.steps.push({...stamp(),type:'shipping-address select',name:'countryCode',value:'US'});
    await fill('firstName','QA');await fill('lastName','Test');await fill('address1','100 Example Ave');await fill('city','Gray');await page.locator('select[name=zone]:visible').selectOption('ME');log.steps.push({...stamp(),type:'shipping-address select',name:'zone',value:'ME'});await fill('postalCode','04039');await page.locator('input[name=postalCode]:not([aria-hidden=true]):visible').press('Tab');
    const intendedAddress={countryCode:'US',zone:'ME',address1:'100 Example Ave',city:'Gray',postalCode:'04039'};
    const readAddress=async()=>{
     if(new URL(page.url()).hostname!==checkoutHost)throw Error('checkout host changed');
     return page.locator('input:not([aria-hidden="true"]):visible,select:visible').evaluateAll(els=>Object.fromEntries(els.filter(e=>['countryCode','zone','address1','city','postalCode'].includes(e.name)).map(e=>[e.name,e.value])));
    };
    const addressMatches=observed=>Object.entries(intendedAddress).every(([name,value])=>observed[name]===value);
    log.addressVerificationHistory=[];
    const observeAddress=async phase=>{const observed=await readAddress();log.addressVerificationHistory.push({...stamp(),phase,observed});return observed;};
    let observed,repairs=0;
    while(true){
     await sleep(1500);observed=await observeAddress('after ZIP Tab / repair');
     if(addressMatches(observed)){await sleep(1500);observed=await observeAddress('stability confirmation');if(addressMatches(observed))break;}
     if(repairs===3)break;
     repairs++;
     // Repair only the same allowlisted fields and exact QA address, never contact/payment.
     if(new URL(page.url()).hostname!==checkoutHost)throw Error('checkout host changed');
     for(const name of ['countryCode','zone']){
      if(observed[name]!==intendedAddress[name]){await page.locator(`select[name="${name}"]:visible`).selectOption(intendedAddress[name]);log.steps.push({...stamp(),type:'shipping-address select',name,value:intendedAddress[name],repair:repairs});}
     }
     for(const name of ['address1','city','postalCode'])if(observed[name]!==intendedAddress[name])await fill(name,intendedAddress[name]);
     await page.locator('input[name=postalCode]:not([aria-hidden=true]):visible').press('Tab');
    }
    log.addressVerified={ok:addressMatches(observed),observed,repairs};
    if(log.addressVerified.ok){
     await sleep(12000);
     observed=await observeAddress('after 12-second address wait');
     log.addressVerified={ok:addressMatches(observed),observed,repairs};
    }

    log.afterAddressText=await page.locator('body').innerText();
    log.shippingOptions=await page.locator('input[type=radio]').evaluateAll(els=>els.map(e=>({name:e.name,value:e.value,checked:e.checked,label:e.labels?[...e.labels].map(x=>x.innerText).join(' '):'',parent:e.parentElement?.parentElement?.innerText}))); 
    log.checkoutFieldAudit=await page.locator('input').evaluateAll(els=>els.filter(e=>/email|phone|tel|card|credit|security|payment|marketing/i.test([e.name,e.id,e.type,e.autocomplete].join(' '))).map(e=>({name:e.name,type:e.type,value:e.value,checked:e.checked})));
    log.checkoutStatus=/connection verification|verify (?:you are|you're)|verify your connection|captcha|checking your browser|security verification/i.test(log.afterAddressText)?'monitor blocked':'address entered; inspect rates';
    const extractOrderSummary=async()=>page.evaluate(titles=>{
     const body=document.body.innerText;
     const rawCart=body.split('Shopping cart')[1]?.split('Cost summary')[0]||'';
     const rawCost=body.split('Cost summary')[1]?.split('Secure Checkout')[0]||'';
     const prices=text=>[...text.matchAll(/\$[\d,]+\.\d{2}|\bFREE\b/g)].map(m=>m[0]);
     const parsed=text=>({priceTexts:prices(text),originalPrice:text.match(/Original price\s*(\$[\d,]+\.\d{2})/i)?.[1]||null,discountedPrice:text.match(/Discounted price\s*(FREE|\$[\d,]+\.\d{2})/i)?.[1]||null});
     const candidates=[...document.querySelectorAll('tr,[role="row"]')].filter(e=>e.getClientRects().length).map(e=>e.innerText);
     const ordered=titles.map(title=>({title,index:rawCart.indexOf(title)})).filter(x=>x.index>=0).sort((a,b)=>a.index-b.index);
     const items=ordered.map((item,i)=>{
      const dom=candidates.filter(text=>text.includes(item.title)&&prices(text).length&&titles.filter(t=>text.includes(t)).length===1).sort((a,b)=>a.length-b.length)[0];
      const raw=dom||rawCart.slice(item.index,ordered[i+1]?.index??rawCart.indexOf('Scroll for more items')).split('Discount code or gift card')[0];
      const tail=raw.slice(raw.indexOf(item.title)+item.title.length);
      const quantity=Number(raw.match(/Quantity\s*(\d+)/)?.[1]||tail.match(/(?:^|\n)\s*(\d+)\s*(?:\n|$)/)?.[1])||null;
      return {title:item.title,quantity,source:dom?'DOM row':'body innerText fallback',raw,...parsed(raw)};
     });
     const labels=['Subtotal','Shipping','Estimated taxes','Total'];
     const costRows=labels.map((label,i)=>{
      const start=rawCost.indexOf(label),next=i+1<labels.length?rawCost.indexOf(labels[i+1],start+label.length):rawCost.indexOf('SHIPPING & COUPON SAVINGS',start);
      const raw=start<0?'':rawCost.slice(start,next<0?undefined:next).trim();
      return {label,raw,...parsed(raw)};
     });
     return {items,costRows,rawCart,rawCost,domRowCandidates:candidates};
    },log.destinationCartLater.data.cart.lines.nodes.map(l=>l.merchandise.product.title));
    log.orderSummary=await extractOrderSummary();
    if(!log.orderSummary.items.length){
     const disclosures=page.locator('button:visible,summary:visible');
     const index=await disclosures.evaluateAll(els=>els.findIndex(el=>window.__qaIsOrderSummaryDisclosure(el)));
     if(index>=0){
      await disclosures.nth(index).click();await sleep(2000);
      log.orderSummary=await extractOrderSummary();log.afterAddressText=await page.locator('body').innerText();
     }
    }
    log.addressVerified.observed=await observeAddress('final summary capture');
    log.addressVerified.ok=log.addressVerified.ok&&addressMatches(log.addressVerified.observed);
    if(!log.addressVerified.ok)log.checkoutStatus='address mismatch';

    log.checkoutFrameFieldAudits=[];
    for(const frame of page.frames()){
     try{log.checkoutFrameFieldAudits.push({url:frame.url(),fields:await frame.locator('input').evaluateAll(els=>els.filter(e=>/email|phone|tel|card|credit|security|payment/i.test([e.name,e.id,e.type,e.autocomplete].join(' '))&&!['checkbox','radio','hidden','submit','button'].includes(e.type)).map(e=>({name:e.name,type:e.type,value:e.value})))});}
     catch(e){log.checkoutFrameFieldAudits.push({url:frame.url(),error:e.message});}
    }
    await shot(`${dir}/after-address.png`,true);log.destinationCartAfterAddress=await detail(id);
   }
  }
  const c=log.destinationCartLater?.data?.cart;if(!c)throw Error('destination cart query empty');const lines=c.lines.nodes;
  log.result={target:t.target,subtotal:c.cost.subtotalAmount,lineCount:lines.length,discountCodes:c.discountCodes,checkoutStatus:log.checkoutStatus};
  }
 }catch(e){log.fatal=e.message;log.errors.push(e.stack);await shot(`${dir}/error.png`,true).catch(()=>{});}
 if(t.history==='rapid'){
  await Promise.allSettled(rapidPending);
  const clicks=log.rapid.clicks.filter(c=>c.box===root.slice(1));
  const checkout=clicks.findLast(c=>c.action==='submit'),ret=clicks.filter(c=>c.option==='1').at(-1),two=clicks.findLast(c=>c.option==='2');
  const inFlight=click=>click?log.rapid.requests.filter(r=>r.sentEpochMs<=click.epochMs&&(r.finishedEpochMs==null||r.finishedEpochMs>click.epochMs)).map(r=>r.id):[];
  log.rapid.timing={two,return:ret,checkout,gapMs:ret&&two?ret.epochMs-two.epochMs:null,returnToCheckoutMs:checkout&&ret?checkout.epochMs-ret.epochMs:null,inFlightAtReturn:inFlight(ret),inFlightAtCheckout:inFlight(checkout)};
  const destinationId=log.destinationCart?.data?.cart?.id||null;
  log.rapid.cartReuse={preSwitchCartId:log.rapid.initial?.state?.cartId||null,destinationCartId:destinationId,sameCart:destinationId?destinationId===log.rapid.initial?.state?.cartId:null};
  log.rapid.cartCreateCount=log.rapid.requests.reduce((total,r)=>total+countCartCreates(r.body),0);
  if(enginePage(t.slug))await annotateEngineCase(log,enginePage(t.slug),`${dir}/source`);
 }
 if(t.history==='boundary'){
  await Promise.allSettled(boundaryPending);
  const clicks=log.boundary.clicks.filter(c=>c.box===root.slice(1));
  const checkout=clicks.findLast(c=>c.action==='submit'),ret=clicks.filter(c=>c.option==='1').at(-1),two=clicks.findLast(c=>c.option==='2');
  const inFlight=click=>click?log.boundary.requests.filter(r=>r.sentEpochMs<=click.epochMs&&(r.finishedEpochMs==null||r.finishedEpochMs>click.epochMs)).map(r=>r.id):[];
  log.boundary.timing={two,return:ret,checkout,gapMs:ret&&two?ret.epochMs-two.epochMs:null,returnToCheckoutMs:checkout&&ret?checkout.epochMs-ret.epochMs:null,inFlightAtReturn:inFlight(ret),inFlightAtCheckout:inFlight(checkout)};
  const destinationId=log.destinationCart?.data?.cart?.id||null;
  log.boundary.cartReuse={preSwitchCartId:log.boundary.initial?.state?.cartId||null,destinationCartId:destinationId,sameCart:destinationId?destinationId===log.boundary.initial?.state?.cartId:null};
  log.boundary.cartCreateCount=log.boundary.requests.reduce((total,r)=>total+countCartCreates(r.body),0);
  const readEvents=log.graphql.filter(g=>g.source==='harness-read');
  log.boundary.harnessReads=[];
  for(let i=0;i<readEvents.length;i+=2){const request=readEvents[i],response=readEvents[i+1];log.boundary.harnessReads.push({id:`read-${i/2+1}`,source:'harness-read',body:request.body,response:response?.body,sentEpochMs:start+request.ms,arrivedEpochMs:response?start+response.ms:null,finishedEpochMs:response?start+response.ms:null,operations:['cart']});}

  if(enginePage(t.slug))await annotateEngineCase(log,enginePage(t.slug),`${dir}/source`);
 }
 if(t.history==='reused'){
  const destinationId=log.destinationCart?.data?.cart?.id||null;
  log.historyCartReuse={decoyCartId:log.historyDecoy?.state?.cartId||null,destinationCartId:destinationId,sameCart:destinationId?destinationId===log.historyDecoy?.state?.cartId:null};
  log.historyUpdateOperations=log.graphql.flatMap((g,index)=>{
   if(g.direction!=='request'||g.source==='harness-read'||g.ms<(log.historyTargetSelection?.ms??Infinity)||g.ms>(log.checkoutClick?.ms??Infinity))return [];
   // Keep this update-operation regex aligned with analyze.py; duplication avoids runtime coupling.
   return [...new Set([...(g.body?.query||'').matchAll(/\b(cart[A-Z]\w*(?:Update|Add|Remove))\s*\(/g)].map(m=>m[1]))].map(operation=>({graphqlIndex:index,ms:g.ms,operation,cartId:g.body?.variables?.cartId||null}));
  });
 }
 if(t.address&&log.afterAddressText){
  const part=log.afterAddressText.split('Shipping method')[1]?.split('Payment')[0]?.trim();
  log.shippingSection=part||null;
  log.shippingOutcome=/\bFREE\b|\$0\.00/i.test(part||'')?'free rate shown':/email|phone/i.test(part||'')?'blocked: requires contact info':'no rate revealed; contact fields required, not supplied';
 }
 log.safetyCounters={allowedOrderSummaryDisclosureClicks:log.steps.filter(s=>s.type==='allowed order-summary disclosure click').length,forbiddenHostAllowed:log.requests.filter(r=>forbidden(new URL(r.url).hostname)).length,checkoutClickSubmitAttempts:log.steps.filter(s=>['BLOCKED checkout click','BLOCKED form submit'].includes(s.type)).length,sensitiveInputAttempts:log.steps.filter(s=>s.type==='BLOCKED sensitive input').length};log.finishedAt=new Date().toISOString();closing=true;await ctx.close();await browser.close();await fs.writeFile(`${dir}/case.json`,JSON.stringify(log,null,2),{flag:'wx'});console.log(JSON.stringify({id:t.id,result:log.result,fatal:log.fatal,bundle:log.offerBundles,actualPauseMs:log.actualPauseMs}));return log;
}
