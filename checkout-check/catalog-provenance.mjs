// Catalog bytes and their origin, independent of browser/checkout behavior.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';

export const defaultCatalogFile=fileURLToPath(new URL('../catalog-snapshots/2026-09-29/qa-targets.json',import.meta.url));

export async function loadCatalog(file=defaultCatalogFile,source={}) {
 const bytes=await fs.readFile(file),catalog=JSON.parse(bytes);
 const provenance={
  sha256:createHash('sha256').update(bytes).digest('hex'),
  generatedAt:catalog.generatedAt??null,intentsVersion:catalog.intentsVersion??null,
  sourceUrl:source.url??(path.resolve(file)===defaultCatalogFile?'https://cdn-wf.beautyco.example/offers-catalog/qa-targets.json':null),
  fetchedAt:source.fetchedAt??null,
  deployBinding:null,deployBindingReason:'Catalog does not publish a deploy/bundle binding'};
 return {bytes,catalog,provenance};
}

export async function captureCatalog(loaded,caseDir) {
 const catalogFile='source/qa-targets.json';
 await fs.writeFile(path.join(caseDir,catalogFile),loaded.bytes,{flag:'wx'});
 return {...loaded.provenance,catalogFile};
}
