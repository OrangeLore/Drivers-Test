'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const ROOT=path.resolve(__dirname,'..');
const src=fs.readFileSync(path.join(ROOT,'index.html'),'utf8');
const script=[...src.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
function harness(seed={},storageMode="normal",native=false){
  const storage=new Map(Object.entries(seed).map(([k,v])=>[k,JSON.stringify(v)]));
  const localStorage={getItem:k=>{if(storageMode==='blocked')throw Error('blocked');return storage.has(k)?storage.get(k):null;},setItem:(k,v)=>{if(storageMode==='blocked')throw Error('blocked');if(storageMode!=='noop')storage.set(k,v);},removeItem:k=>storage.delete(k)};
  const voiceSelect={options:[],replaceChildren(){this.options=[];},appendChild(o){this.options.push(o);},disabled:false};const notice={textContent:'',classList:{remove(){}}};
  const window={localStorage,speechSynthesis:native?{getVoices(){throw Error('browser voices must not be read in native app');}}:null};if(native)window.NativeSpeech={speak(){return true},stop(){}};
  const document={addEventListener(){},getElementById(id){return id==='storageNotice'?notice:id==='voiceSel'?voiceSelect:null;},querySelectorAll(){return[];},createElement(){return {};}};
  const c={window,document,PracticeSecurity:require('../security.js'),console,Math,Date,setTimeout,clearTimeout,alert(){},confirm(){return true},localStorage};vm.createContext(c);
  for(const n of ['ontario.js','questions_more.js','questions.js'])vm.runInContext(fs.readFileSync(path.join(ROOT,n),'utf8'),c,{filename:n});
  const end=script.indexOf('  // ---------- wire up');assert.ok(end>0);
  vm.runInContext(script.slice(0,end)+`\nsettings=getSettings();globalThis.quiz={activeDataset,builtinDatasets,allDatasets,importedDatasets,storedImports,buildPractice,buildLearner,eligibleQuestions,shuffledQuestion,scoreQuiz,weightMaps,getHistory,getFlags,toggleFlag,save,load,datasetKeyAvailable,activeProfileId,fallbackAfterProfileRemoval,loadVoices,get storageIssue(){return storageIssue;},getSettings,setDifficulty:function(v){settings.difficulty=v;}};})();`,c);
  c.quiz.voiceSelect=voiceSelect;c.quiz.notice=notice;return c.quiz;
}
test('imported test set cannot shadow the released Alberta bank',()=>{
  const q={id:1,q:'Synthetic question',options:['Right','Wrong'],answer:0,diff:'standard',topic:'General'};
  const h=harness({ac7_active_dataset:'alberta',ac7_imported:{alberta:{key:'alberta',name:'Unreviewed duplicate',questions:[q],testSize:1,passMark:1}}});
  assert.equal(h.activeDataset().name,h.builtinDatasets().alberta.name);
  assert.equal(h.activeDataset().testSize,30);assert.equal(h.activeDataset().passMark,25);
});

test('Alberta exam/learner always exactly 30 unique, excludes flagged, visual sample preserved',()=>{
  const h=harness();const ds=h.activeDataset();assert.ok(ds.questions.length>=300);const flag=ds.questions[0].id;h.toggleFlag(flag);
  for(const difficulty of ['easy','standard','hard']){h.setDifficulty(difficulty);for(let i=0;i<10;i++){
    const qs=h.buildPractice();assert.equal(qs.length,30);assert.equal(new Set(qs.map(q=>q.id)).size,30);assert.ok(!qs.some(q=>q.id===flag));assert.ok(qs.some(q=>q.image));
    if(difficulty==='standard')assert.equal(qs.filter(q=>q.image).length,8);
  }}
  const learner=h.buildLearner();assert.equal(learner.length,30);assert.equal(new Set(learner.map(q=>q.id)).size,30);assert.ok(!learner.some(q=>q.id===flag));assert.ok(learner.some(q=>q.image));
  for(const q of ds.questions.slice(0,ds.questions.length-29))h.toggleFlag(q.id);
  // The first was already toggled above; preserve 28 other flags plus exact size test.
  h.save('ac7_flags_alberta',ds.questions.slice(0,ds.questions.length-29).map(q=>q.id));assert.equal(h.eligibleQuestions(ds).length,29);assert.equal(h.buildPractice().length,0);assert.equal(h.buildLearner().length,0);
});
test('every shuffled question preserves correct answer text and exact sign asset/description',()=>{
  const h=harness();for(const q of h.activeDataset().questions){for(let i=0;i<3;i++){
    const x=h.shuffledQuestion(q);assert.equal(x.id,q.id);assert.equal(x.options[x.answer],q.options[q.answer]);assert.equal(x.image,q.image||null);assert.equal(x.alt,q.alt||'');assert.deepEqual([...x.options].sort(),[...q.options].sort());
  }}
});
test('scoring 25/30 passes, 24 fails; invalid or image-incomplete test is never scored',()=>{
  const h=harness();const q=h.buildPractice().map(h.shuffledQuestion);const session={size:30,pass:25,sections:null,imageFault:false};
  const choose=n=>q.map((x,i)=>i<n?x.answer:(x.answer+1)%x.options.length);
  assert.equal(h.scoreQuiz(q,choose(25),session).passed,true);assert.equal(h.scoreQuiz(q,choose(24),session).passed,false);
  assert.equal(h.scoreQuiz(q.slice(0,29),choose(25),session),null);
  assert.equal(h.scoreQuiz(q,choose(25),{...session,imageFault:true}),null);
  const bad=choose(25);bad[0]=99;assert.equal(h.scoreQuiz(q,bad,session),null);
  const dup=[...q];dup[29]=dup[0];assert.equal(h.scoreQuiz(dup,choose(25),session),null);
});
test('Ontario keeps separate 20+20 and pass-each-section threshold',()=>{
  const h=harness({ac7_active_dataset:'ontario'});const ds=h.activeDataset();const q=h.buildPractice().map(h.shuffledQuestion);assert.equal(q.length,40);assert.equal(q.filter(x=>x.section==='signs').length,20);assert.equal(q.filter(x=>x.section==='rules').length,20);
  const session={size:40,pass:32,sections:ds.sections,imageFault:false};const answers=(a,b)=>q.map((x,i)=>(i<20?i<a:i-20<b)?x.answer:(x.answer+1)%x.options.length);
  assert.equal(h.scoreQuiz(q,answers(16,16),session).passed,true);assert.equal(h.scoreQuiz(q,answers(15,17),session).passed,false);assert.equal(h.scoreQuiz(q,answers(15,17),session).score,32);
});

test('denied or no-op device storage never claims durable save; in-memory session still works',()=>{
 for(const mode of ['blocked','noop']){const h=harness({},mode);assert.equal(h.save('ac7_synthetic',42),false);assert.equal(h.load('ac7_synthetic',0),42);assert.ok(h.storageIssue);assert.match(h.notice.textContent,/may only last for this open session/);}
 const h=harness();assert.equal(h.save('ac7_synthetic',42),true);assert.equal(h.storageIssue,false);
});
test('removing active nickname selects and persists actual remaining profile without touching scores',()=>{
 const h=harness({ac7_profiles:[{id:'p1',name:'Synthetic 1'},{id:'p2',name:'Synthetic 2'}],ac7_active_profile:'p1',ac7_hist_p2_alberta:[{dummy:'preserve'}]});assert.equal(h.activeProfileId(),'p1');h.save('ac7_profiles',[{id:'p2',name:'Synthetic 2'}]);h.fallbackAfterProfileRemoval('p1',true);assert.equal(h.activeProfileId(),'p2');assert.equal(h.load('ac7_active_profile',''),'p2');assert.equal(h.load('ac7_hist_p2_alberta',[])[0].dummy,'preserve');
});
test('native Android voice label remains disabled and never enumerates browser voices',()=>{
 const h=harness({},'normal',true);h.loadVoices();assert.equal(h.voiceSelect.disabled,true);assert.equal(h.voiceSelect.options[0].textContent,'Android offline English');h.loadVoices();assert.equal(h.voiceSelect.options.length,1);
});
test('known built-in and imported keys cannot be silently overwritten',()=>{
 const q={id:1,q:'Synthetic question',options:['Right','Wrong'],answer:0,diff:'standard',topic:'General'};const h=harness({ac7_imported:{other:{key:'other',name:'Synthetic custom',questions:[q],testSize:1,passMark:1}}});assert.equal(h.datasetKeyAvailable('alberta'),false);assert.equal(h.datasetKeyAvailable('ontario'),false);assert.equal(h.datasetKeyAvailable('other'),false);assert.equal(h.datasetKeyAvailable('new-set'),true);
});

test('untrusted legacy import cannot impersonate a built-in or export hidden fields',()=>{
 const q={q:'Synthetic question',options:['Right','Wrong'],answer:0,extra:{private:'synthetic'},explanation:'Review this sample'};
 const raw={key:'untrusted',name:'Synthetic import',builtin:true,generated:false,hiddenRecord:'synthetic hidden field',questions:[q]};
 const h=harness({ac7_active_dataset:'untrusted',ac7_imported:{untrusted:raw}});
 const projected=h.activeDataset();assert.equal(projected.builtin,false);assert.equal(projected.unreviewed,true);assert.equal(projected.generated,false);
 assert.equal(projected.hiddenRecord,undefined);assert.equal(projected.questions[0].extra,undefined);
 assert.equal(projected.questions[0].explanation,'Review this sample');
 assert.equal(h.storedImports().untrusted.hiddenRecord,'synthetic hidden field'); // no migration or deletion of existing records on read
});
test('portable import/export projects only approved fields and ignores claimed local provenance',()=>{
 const sec=require('../security.js');
 const input={key:'sample',name:'Synthetic import',builtin:true,generated:true,reviewOrigin:'local_generated',hidden:'synthetic secret',questions:[{q:'Synthetic question',options:['A','B'],answer:0,source:'sample reference',explanation:'sample explanation',image:'images/stop.svg',imageProvenance:{status:'reviewed_source',private:'synthetic'},extra:'private'}],imageAudit:{status:'reviewed_source',message:'claimed authority',private:'synthetic'}};
 assert.equal(sec.validateDataset(input),null);
 const out=sec.portableDataset(input,false);
 assert.equal(out.builtin,false);assert.equal(out.unreviewed,true);assert.equal(out.generated,false);assert.equal(out.reviewOrigin,'imported');
 assert.equal(out.hidden,undefined);assert.equal(out.questions[0].extra,undefined);assert.equal(out.questions[0].imageProvenance,undefined);assert.equal(out.imageAudit,undefined);
 assert.equal(out.questions[0].image,'images/stop.svg');assert.equal(out.questions[0].source,'sample reference');
 const generated=sec.portableDataset(input,true);assert.equal(generated.generated,true);assert.equal(generated.builtin,false);assert.equal(generated.unreviewed,true);
 assert.equal(generated.imageAudit.message,'claimed authority');assert.equal(generated.imageAudit.private,undefined);assert.equal(generated.questions[0].imageProvenance.status,'reviewed_source');assert.equal(generated.questions[0].imageProvenance.private,undefined);
 const h=harness();const original=h.activeDataset();const priorIds=original.questions.map(q=>q.id);const exported=sec.portableDataset(original,false);assert.deepEqual(exported.questions.map(q=>q.id),priorIds);assert.deepEqual(original.questions.map(q=>q.id),priorIds);assert.equal(original.builtin,true);assert.equal(exported.builtin,false);assert.equal(exported.unreviewed,true);
});
