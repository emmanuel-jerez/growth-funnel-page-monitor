// Catalog numeric facts plus the explicitly scoped EG41 script rules.
export const ko1Rules=Object.freeze({lipVariantId:'50569884565556',guaranteeVariantId:'48079663792180',code:'FIRSTORDERDISCOUNT-60DAY'});
export function expectedFor(t, catalog, registry) {
 if(!['settled','reused','rapid'].includes(t.history??'settled'))throw Error('Invalid history');
 if(t.history==='rapid'&&(t.target!=='1o'||t.address!==false||t.slug!=='eg41-bof'))throw Error('Rapid requires eg41-bof 1o without address');
 if (!/^[123][so]$/.test(t.target)) throw Error('Invalid target');
 const pack=Number(t.target[0]),sub=t.target[1]==='s';
 const page=catalog.pages.find(p=>p.slug===t.slug);
 const pkg=page?.offers.find(o=>o.offerCode==='EG41QGP')?.packages.find(p=>p.servings===pack);
 if(!pkg) throw Error('No EG41QGP catalog package for '+t.slug+' '+t.target);
 const price=sub?pkg.firstOrderPrice:pkg.oneTimePrice;
 const gifts=[{variantId:ko1Rules.lipVariantId,title:'Plumping Lip Gloss Gift',list:30},{variantId:'48037798346804',title:'Neck Cream',list:39.99},{variantId:'48292386373684',title:'Mystery Gift',list:5}].map(g=>({...g,quantity:1,plan:null,total:0}));
 const lines=[{variantId:pkg.variantId,title:pkg.name,quantity:1,plan:sub?pkg.sellingPlanId:null,total:price,list:pkg.comparePrice}];
 if(sub) lines.push({variantId:ko1Rules.guaranteeVariantId,title:'60-Day Guarantee',quantity:1,plan:'3667198004',total:0});
 if(sub&&pack>=2) lines.push(...gifts);
 const optionalGifts=!sub&&t.slug==='eg41-bof-otp-gifts';
 const shipping=sub||pack>=2||['eg41-bof','eg41-bof-gifts','eg41-redesign'].includes(t.slug)?0:4.99;
 const codes=sub?[`FIRSTORDERDISCOUNT-FP-${pack}PACK`,'FREE-SHIPPING-FIRST-TIME',ko1Rules.code]:[...(pack>=2?[`OTPDISCOUNT-${pack}PACK`]:[]),...(shipping===0?['FREE-SHIPPING-FIRST-TIME']:[])];
 return {...(t.history?{history:{mode:t.history,decoyTarget:t.history==='reused'?(t.target[0]==='2'?'3':'2')+t.target[1]:null}}:{}),registryVersion:registry.version,lines,optionalGifts:optionalGifts?gifts:[],giftScope:optionalGifts?'Merchandise gift scope pending Victor; assert only zero charges for observed gift lines':'required lines exact',codes,codeApplicabilityException:[ko1Rules.code],subtotal:price,shipping,currency:'USD',totalRule:'subtotal + shipping + estimated taxes',giftDisplay:'FREE with struck original; never a 29.99/30.00 lip gloss charge'};
}
