// Rapid-switch support for pages built on the shared buybox engine
// (headless-cdn/src/js/offers/engine). Page facts live in engine-pages.json.
// The harness keeps its inherited routes, guards and rapid click sequence; this
// module supplies expectations, loaded-bundle capture and engine provenance.
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {expectedFor} from './expectations.mjs';
// The exact bytes the harness used are pinned into each new engine case (pinEnginePages).
export const enginePagesBytes=fs.readFileSync(new URL('./engine-pages.json',import.meta.url));
const pages=JSON.parse(enginePagesBytes);

export function enginePage(slug){return Object.hasOwn(pages,slug)?pages[slug]:null;}

// Same shape as expectedFor(); the wrong-pack variant is explicit because the
// saved catalog has no packages for these pages.
// pinned: a case's saved engine-pages.json content; the working-tree file otherwise.
export function engineExpectedFor(t,registry,pinned=null){
 const source=pinned??pages,page=Object.hasOwn(source,t.slug)?source[t.slug]:null;
 if(!page)throw Error('Not an engine page: '+t.slug);
 if(t.history!=='rapid'||t.target!=='1o'||t.address!==false||t.delay!==900||!page.buyboxes.includes(t.box))throw Error('Engine pages support only rapid 1o, delay 900, address false, on a listed buybox');
 const one=page.packages['1'];
 return {history:{mode:'rapid',decoyTarget:null},registryVersion:registry.version,lines:[{variantId:one.variantId,title:one.name,quantity:1,plan:null,total:one.oneTimePrice,list:one.comparePrice}],optionalGifts:[],giftScope:'required lines exact',codes:one.otpCodes,codeApplicabilityException:[],subtotal:one.oneTimePrice,shipping:null,currency:'USD',totalRule:'not asserted: the rapid branch stops before checkout rendering',giftDisplay:'none: one-time purchases carry no gifts (g4)',wrongPackVariantId:page.packages['2'].variantId,numericSource:page.numericSource};
}

export function expectedForCase(t,catalog,registry){return enginePage(t.slug)?engineExpectedFor(t,registry):expectedFor(t,catalog,registry);}

// Saves the engine-pages.json bytes used for this case's expectations, with their SHA-256.
export async function pinEnginePages(sourceDir,log,relativeSourceDir){
 await fs.promises.writeFile(`${sourceDir}/engine-pages.json`,enginePagesBytes,{flag:'wx'});
 log.enginePages={file:`${relativeSourceDir}/engine-pages.json`,sha256:createHash('sha256').update(enginePagesBytes).digest('hex')};
}

// Independent observer: the inherited route only saves eg41-quiz-gift-pack bytes.
// Saves the actual engine bundle bytes once per SHA-256 in the case source directory.
export function attachEngineBundleCapture(ctx,page,sourceDir,log,pending){
 const want=new URL(page.bundleUrl);
 ctx.on('response',response=>{
  let u;try{u=new URL(response.url());}catch{return;}
  if(u.origin!==want.origin||u.pathname!==want.pathname)return;
  pending.push(response.body().then(async bytes=>{
   const sha256=createHash('sha256').update(bytes).digest('hex');
   log.offerBundles.push({url:response.url(),sha256,status:response.status(),capture:'engine response observer'});
   try{await fs.promises.writeFile(`${sourceDir}/offer-${sha256}.js`,bytes,{flag:'wx'});}catch(e){if(e.code!=='EEXIST')throw e;}
  }).catch(e=>{log.errors.push('engine bundle capture: '+e.message);}));
 });
}

// Classifies the CartPreloader.isSynced body in a minified engine bundle.
export function classifyIsSynced(text){
 const bodies=[...text.matchAll(/isSynced\((\w+)\)\{return([^}]*)\}/g)].map(m=>m[2]);
 return {definitions:bodies.length,bodies,checksIsUpdating:bodies.length?bodies.every(b=>/!this\.isUpdating\b/.test(b)):null};
}

// Provenance only. A blocked staging navigation outside /offers/ (for example
// a /bridge/ hop) is recorded here; the inherited route has already refused it.
export async function annotateEngineCase(log,page,sourceDir){
 const bundles=[];
 for(const b of log.offerBundles){
  try{bundles.push({sha256:b.sha256,isSynced:classifyIsSynced(await fs.promises.readFile(`${sourceDir}/offer-${b.sha256}.js`,'utf8'))});}
  catch(e){bundles.push({sha256:b.sha256,error:e.message});}
 }
 log.engine={offerCode:page.offerCode,bundleUrl:page.bundleUrl,numericSource:page.numericSource,loadedBundles:bundles,blockedStagingNavigations:log.blockedRequests.filter(r=>r.reason==='outside staging offers').map(r=>({at:r.at,ms:r.ms,url:r.url})),destinationEvidence:log.destinationUrl?'checkout URL token matched to an observed cart ID':'none'};
}
