const test=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');
test('Android whole-interface scaling has an offline settings module',()=>assert.ok(fs.existsSync(path.join(__dirname,'..','android-settings.js')),'UI scaling is missing'));
const S=require('../android-settings.js');
test('UI scale values are bounded, stepped and never accepted from malformed saved data',()=>{
 for(const v of [80,85,100,120,125])assert.equal(S.valid(v),true);
 for(const v of [0,79,126,150,95.5,'100',NaN,Infinity,null])assert.equal(S.valid(v),false);
 for(const raw of ['null','"100"','999','bad','100.5'])assert.equal(S.load({getItem:()=>raw}),100);
});
test('device-wide scale persists and reset restores exactly 100 percent',()=>{
 const memory={},storage={getItem:k=>memory[k]??null,setItem:(k,v)=>memory[k]=v};
 assert.equal(S.load(storage),100);assert.ok(S.save(storage,85));assert.equal(S.load(storage),85);
 const doc={documentElement:{style:{}}};assert.equal(S.apply(doc,125),125);assert.equal(doc.documentElement.style.zoom,'1.25');
 S.save(storage,100);S.apply(doc,S.load(storage));assert.equal(doc.documentElement.style.zoom,'1');
 assert.equal(S.save(storage,300),false);assert.equal(S.load(storage),100);
});
test('blocked storage does not crash scaling or reset',()=>{
 const storage={getItem(){throw new Error('blocked');},setItem(){throw new Error('full');}};
 assert.equal(S.load(storage),100);assert.equal(S.save(storage,90),false);
 const doc={documentElement:{style:{}}};S.apply(doc,-1);assert.equal(doc.documentElement.style.zoom,'1');
});

test('silent no-op device storage does not report a successful scale save',()=>{const storage={getItem:()=>null,setItem:()=>{}};assert.equal(S.save(storage,90),false);});
