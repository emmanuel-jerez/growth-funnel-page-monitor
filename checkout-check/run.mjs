import fs from 'node:fs/promises';
import path from 'node:path';
import {run} from './harness.mjs';
const args=process.argv.slice(2),file=args.shift(),runArg=args.shift();
if(!file||!runArg)throw Error('usage: node checkout-check/run.mjs <cases.json> <runDir> [--max-sessions N] [--only id,...]');
let cap=12,only;
while(args.length){const flag=args.shift(),value=args.shift();if(flag==='--max-sessions')cap=Number(value);else if(flag==='--only')only=value?.split(',');else throw Error('Unknown argument '+flag);}
if(!Number.isInteger(cap)||cap<1||cap>12)throw Error('Session cap must be 1..12');
const out=path.resolve(runArg),config=JSON.parse(await fs.readFile(file));
if(config.budget?.maxSessions!=null)cap=Math.min(cap,config.budget.maxSessions);
if(!Number.isInteger(cap)||cap<1||cap>12)throw Error('Configured session cap must be 1..12');
const cartCreateCap=config.budget?.maxCartCreates??24;
const budgeted=config.budget?.maxCartCreates!=null;
if(!Number.isInteger(cartCreateCap)||cartCreateCap<1||cartCreateCap>24)throw Error('cartCreate cap must be 1..24');
const all=(Array.isArray(config)?config:config.cases).filter(t=>t.enabled!==false);
const selected=all.filter(t=>!only||only.includes(t.id));
if(!selected.length||new Set(selected.map(t=>t.id)).size!==selected.length||only?.some(id=>!selected.some(t=>t.id===id)))throw Error('Empty, duplicate or unknown selection');
await fs.mkdir(`${out}/cases`,{recursive:true});await fs.mkdir(`${out}/sessions`,{recursive:true});
// Atomic reservation directories remain forever, including crashes. Each permits <=1 CTA.
// Counting reservations also caps unfinished/failed attempts across invocations.
for(const t of selected){if(!/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(t.id))throw Error('Invalid id');try{await fs.stat(`${out}/cases/${t.id}`);throw Error('Refusing existing case '+t.id);}catch(e){if(e.code!=='ENOENT')throw e;}}
const existing=(await fs.readdir(`${out}/sessions`)).filter(n=>/^session-\d+$/.test(n));
// Exported run() may also be invoked by a bounded operator script. Count those immutable
// case directories too, so they cannot silently leave additional CLI budget available.
const reservedIds=new Set(await Promise.all(existing.map(n=>fs.readFile(`${out}/sessions/${n}/case-id.txt`,'utf8').then(s=>s.trim()).catch(()=>null))));
const unreserved=(await fs.readdir(`${out}/cases`,{withFileTypes:true})).filter(d=>d.isDirectory()&&!reservedIds.has(d.name));
const reservationLimit=cap-unreserved.length;
if(existing.length+unreserved.length+selected.length>cap)throw Error('Run would exceed session cap');
const runLog=await fs.open(`${out}/run-${Date.now()}-${process.pid}.log`,'wx');
const record=async entry=>{const text=JSON.stringify({at:new Date().toISOString(),...entry});await runLog.write(text+'\n');console.log(text);};
try{
 for(const t of selected){
  let reserved=false;
  for(let i=1;i<=reservationLimit;i++){try{await fs.mkdir(`${out}/sessions/session-${i}`);await fs.writeFile(`${out}/sessions/session-${i}/case-id.txt`,t.id+'\n',{flag:'wx'});reserved=true;break;}catch(e){if(e.code!=='EEXIST')throw e;}}
  if(!reserved)throw Error('Session cap exhausted');
  if(t.history==='boundary'||budgeted){
   const cases=await fs.readdir(`${out}/cases`,{withFileTypes:true});
   for(const prior of cases.filter(d=>d.isDirectory())){
    const saved=JSON.parse(await fs.readFile(`${out}/cases/${prior.name}/case.json`));
    // Uncapped prior cases have no cartCreate reservations, so their usage is uncounted.
    if(saved.test&&typeof saved.test.cartCreateCap!=='number')throw Error('cartCreate budget requires a separate run directory: prior case '+prior.name+' has no numeric test.cartCreateCap');
   }
   const used=await fs.readdir(`${out}/cart-create-operations`).catch(e=>{if(e.code==='ENOENT')return [];throw e;});
   if(used.filter(n=>/^op-\d+$/.test(n)).length>=cartCreateCap)throw Error('cartCreate cap exhausted');
  }
  await record({event:'start',case:t.id});
  const log=await run({...t,...(t.history==='boundary'||budgeted?{cartCreateCap}:{}),registryFile:t.registryFile||config.registryFile||`${out}/source/live-intents.json`,catalogFile:t.catalogFile||config.catalogFile},out);
  await record({event:'finish',case:t.id,fatal:log.fatal||null,result:log.result,safety:log.safetyCounters});
  if(log.fatal){process.exitCode=1;break;} // no automatic retry; operator chooses new id
 }
}finally{await runLog.close();}
