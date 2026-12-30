const test=require('node:test'),assert=require('node:assert/strict'),R=require('../rewards.js');
const six=21600000;
const fresh=()=>R.setEnabled(R.fresh(),true);
function run(id,date,n=30,right=n,mode='practice',dataset='alberta',offset=0){
 return {id,date,mode,dataset,size:n,passMark:n===30?25:Math.ceil(n*.8),passed:right>=(n===30?25:Math.ceil(n*.8)),difficulty:'standard',questions:Array.from({length:n},(_,i)=>({id:offset+i+1,topic:'Road rules',correct:i<right}))};
}
test('practice-only complete assessed benchmark unlocks a deterministic cosmetic, not a purchase',()=>{
 let s=fresh(), l=R.awardSession(s,run('learn',1000,30,30,'learner'));assert.ok(!l.state.unlocked.includes('mock-pass'));
 const partial=run('partial',1001);partial.questions.pop();assert.ok(!R.awardSession(l.state,partial).state.unlocked.includes('mock-pass'));
 const bad=run('bad',1002,30,24);bad.passed=true;assert.ok(!R.awardSession(l.state,bad).state.unlocked.includes('mock-pass'));
 let a=R.awardSession(l.state,run('pass',1003,30,25)); assert.ok(a.state.unlocked.includes('mock-pass'));assert.ok(a.state.owned.includes('car-roadster'));assert.equal(R.equip(a.state,'car-roadster').ok,true);
 assert.equal(R.buy(fresh(),'car-roadster').ok,false);assert.equal(R.awardSession(a.state,run('pass',1003,30,25)).achievements.length,0);
});
test('topic mastery needs unique volume, current correctness and spaced evidence; retained earned cosmetics survive mistakes',()=>{
 let s=R.awardSession(fresh(),run('first',1000,10)).state;assert.equal(R.progress(s).topics[0].mastered,false);
 s=R.awardSession(s,run('repeat',1001,10)).state;assert.equal(R.progress(s).topics[0].mastered,false);
 s=R.awardSession(s,run('spaced',1001+six,10)).state;assert.equal(R.progress(s).topics[0].mastered,true);assert.ok(s.owned.includes('theme-alpine'));
 s=R.awardSession(s,run('miss',1002+six,10,7)).state;assert.equal(R.progress(s).topics[0].mastered,false);assert.ok(s.owned.includes('theme-alpine'));
 assert.ok(R.restore(JSON.parse(JSON.stringify(s))).owned.includes('theme-alpine'));
});
test('cross-dataset isolated IDs, spaced and explorer milestones, no repeated single-question repair farming',()=>{
 let s=fresh();s=R.awardSession(s,run('a',1000,30,30)).state;s=R.awardSession(s,run('b',1000,30,30,'learner','ontario')).state;
 s=R.awardSession(s,run('c',1000,15,15,'learner','alberta',30)).state;assert.equal(R.progress(s).correct,75);assert.ok(s.owned.includes('card-roadmap'));
 s=R.awardSession(s,run('spaced',1000+six,30,30)).state;assert.equal(R.progress(s).spaced,30);assert.ok(s.owned.includes('sticker-compass'));
 for(let i=0;i<12;i++){s=R.awardSession(s,run('wrong'+i,1001+six+i*2,1,0)).state;s=R.awardSession(s,run('repair'+i,1002+six+i*2,1,1)).state;}
 assert.equal(R.progress(s).repaired,1);assert.ok(!s.owned.includes('card-comeback'));
 s=R.awardSession(s,run('miss10',1100+six,10,0)).state;s=R.awardSession(s,run('batch-repair10',1101+six,10,10)).state;assert.equal(R.progress(s).repaired,10);assert.ok(s.owned.includes('card-comeback'));
});
test('only comparable assessed practice improvement unlocks, old saves and opt-out remain intact',()=>{
 let s=R.awardSession(fresh(),run('start',1000,30,21)).state;let b=run('different',1001,30,26);b.difficulty='hard';s=R.awardSession(s,b).state;assert.equal(s.improved,false);
 s=R.awardSession(s,run('learner',1002,30,30,'learner')).state;assert.equal(s.improved,false);
 s=R.awardSession(s,run('improve',1003,30,26)).state;assert.equal(s.improved,true);assert.ok(s.owned.includes('theme-nightfall'));
 const old=R.restore({version:1,enabled:true,coins:42,earned:80,popups:false,owned:['car-coral'],selected:{car:'car-coral'},unlocked:['mirror']});assert.equal(old.coins,42);assert.equal(old.selected.car,'car-coral');assert.ok(old.unlocked.includes('mirror'));assert.equal(old.popups,false);
 const off=R.setEnabled(s,false);assert.deepEqual(R.awardSession(off,run('off',1004)).state,off);
});

test('educational content revision migrates only 64 Alberta question IDs, one time, and preserves paid rewards',()=>{
 const ids=[7,13,23,27,34,36,50,62,63,64,77,79,80,81,84,89,90,107,206,211,223,224,301,308,313,316,329,330,401,402,408,411,417,419,421,441,450,455,456,460,461,462,463,468,469,470,477,493,497,499,501,513,516,518,530,537,539,549,552,556,557,558,605,618];
 assert.equal(ids.length,64);
 let s=fresh();delete s.contentRevision;s.coins=123;s.earned=300;s.owned.push('car-coral');s.unlocked.push('mirror');s.claims.push('prior');
 const old={first:1000,last:1000+six,missed:true,mastered:true,paidMastery:true,topic:'Rules',repaired:true};
 for(const id of ids)s.questions['alberta:'+id]={...old};
 s.questions['alberta:2']={...old};s.questions['alberta:8']={...old};s.questions['ontario:7']={...old};
 let m=R.restore(s);assert.equal(R.progress(m,'alberta').pending,64);assert.equal(R.progress(m,'alberta').correct,2);assert.equal(R.progress(m,'ontario').pending,0);assert.equal(m.questions['alberta:2'].missed,true);assert.equal(m.questions['alberta:8'].pending,false);assert.equal(m.questions['alberta:8'].mastered,true);assert.equal(m.questions['ontario:7'].mastered,true);assert.equal(m.coins,123);assert.equal(m.earned,300);assert.ok(m.owned.includes('car-coral'));assert.ok(m.unlocked.includes('mirror'));assert.deepEqual(m.claims,['prior']);
 for(const id of ids){const q=m.questions['alberta:'+id];assert.equal(q.pending,true);assert.equal(q.mastered,false);assert.equal(q.missed,false);assert.equal(q.paidMastery,true);assert.equal(q.first,1000);}
 const now=1000+six*3;const sample=(id,date,correct=true)=>({id,date,dataset:'alberta',questions:[7,13,23,27,34].map(n=>({id:n,topic:'Rules',correct}))});
 let a=R.awardSession(m,sample('corrected-current',now));assert.equal(a.coins,0);assert.equal(R.progress(a.state,'alberta').pending,59);assert.equal(a.state.questions['alberta:7'].mastered,false);assert.equal(a.state.questions['alberta:7'].needsSpacing,true);assert.equal(R.progress(a.state,'alberta').spaced,2);
 a=R.awardSession(a.state,sample('too-soon',now+1));assert.equal(a.coins,0);assert.equal(a.state.questions['alberta:7'].mastered,false);
 a=R.awardSession(a.state,sample('actual-spaced',now+1+six));assert.equal(a.coins,0);assert.equal(a.state.questions['alberta:7'].mastered,true);assert.equal(a.state.questions['alberta:7'].needsSpacing,false);assert.equal(R.progress(a.state,'alberta').spaced,7);
 assert.equal(R.restore(JSON.parse(JSON.stringify(a.state))).questions['alberta:7'].pending,false);
});
