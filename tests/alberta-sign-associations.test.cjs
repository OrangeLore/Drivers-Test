'use strict';
// Alberta visuals are exact known associations, not approximate names or generic signs.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const crypto=require('node:crypto');
const ROOT=path.resolve(__dirname,'..');
const read=p=>fs.readFileSync(path.join(ROOT,p),'utf8');
const source=JSON.parse(read('tools/sign_assets.json'));
const ledger=JSON.parse(read('tools/sign_associations.json'));
const ctx=vm.createContext({window:{}});
for(const file of ['questions_more.js','questions.js'])vm.runInContext(read(file),ctx,{timeout:5000});
const actual=Array.from(ctx.window.DATASET_ALBERTA.questions).filter(q=>q.image);
const sha=s=>crypto.createHash('sha256').update(s.replace(/\r\n/g,'\n'),'utf8').digest('hex');

test('every Alberta image/question/answer has a stable reviewed association',()=>{
 assert.equal(actual.length,48);
 assert.equal(ledger.associations.length,actual.length);
 assert.equal(new Set(actual.map(q=>q.id)).size,actual.length);
 assert.equal(new Set(ledger.associations.map(a=>a.asset_id)).size,actual.length);
 assert.equal(source.source_pdf_sha256,ledger.source_pdf_sha256);
 assert.equal(source.licence_url,'https://open.alberta.ca/licence');
 assert.equal(source.source_url,ledger.source_url);
 const byId=new Map(ledger.associations.map(a=>[a.question_id,a]));
 const profileById=new Map(source.assets.map(a=>[a.asset_id,a]));
 assert.equal(source.assets.length,37);
 for(const q of actual){
  const a=byId.get(q.id); assert.ok(a,`Unknown visual question ${q.id}`);
  assert.match(q.image,/^images\/[a-z0-9-]+\.svg$/);
  assert.equal(q.image,a.image,`Wrong picture for ${q.id}`);
  assert.equal(a.asset_id,'ab-2026-'+path.basename(q.image,'.svg'));
  assert.equal(q.q,a.q,`Question changed without review: ${q.id}`);
  assert.equal(q.alt,a.alt,`Alt text changed without review: ${q.id}`);
  assert.equal(q.source,a.source_reference,`Source changed without review: ${q.id}`);
  assert.equal(q.options[q.answer],a.correct_option,`Answer changed without review: ${q.id}`);
  assert.equal(sha(read(a.image)),a.svg_sha256_lf,`Image changed: ${q.id}`);
  if(a.artwork_kind==='project_teaching_schematic'){
   assert.ok(!profileById.has(a.asset_id),`Teaching diagram misrepresented as official ${q.id}`);
  }else{
   const p=profileById.get(a.asset_id); assert.ok(p,`Unapproved source sign ${q.id}`);
   assert.deepEqual(p.builtin_question_ids,[q.id]);
   assert.equal(p.file,path.basename(q.image));
   assert.equal(p.artwork_kind,a.artwork_kind);
   assert.equal(p.png_sha256,a.png_sha256);
   assert.equal(p.svg_sha256_lf,a.svg_sha256_lf);
   assert.equal(p.question.q,q.q);
   assert.equal(p.question.alt,q.alt);
   assert.equal(p.question.options[p.question.answer],q.options[q.answer]);
  }
 }
 assert.equal(ledger.associations.filter(a=>a.artwork_kind==='official_crop').length,36);
 assert.equal(ledger.associations.filter(a=>a.artwork_kind==='reference_adaptation').length,1);
 assert.equal(ledger.associations.filter(a=>a.artwork_kind==='project_teaching_schematic').length,11);
});