const {test}=require('node:test'), assert=require('node:assert/strict');
const mod=require('../android-updates.js');
test('first launch does not opt in to GitHub checks; preference is exact',()=>{
 const map=new Map(), s={getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v)};
 assert.equal(mod.optIn(s),false);assert.equal(mod.saveOptIn(s,true),true);assert.equal(mod.optIn(s),true);
 assert.equal(mod.saveOptIn(s,false),true);assert.equal(mod.optIn(s),false);
 assert.equal(mod.optIn({getItem:()=>{throw Error('unavailable')}}),false);
 assert.equal(mod.saveOptIn({getItem:()=>null,setItem:()=>{}},true),false);
});
test('no optional native bridge means no UI or actual check',()=>{assert.doesNotThrow(()=>mod.mount(null,null,null));});

test('manual check starts a native call and opens only an available update',()=>{
 class E {constructor(tag){this.tag=tag;this.children=[];this.style={};this.events={};} appendChild(x){this.children.push(x);return x;}setAttribute(){}addEventListener(k,f){this.events[k]=f;}}
 const root=new E('settings'),doc={createElement:t=>new E(t),createTextNode:t=>t,getElementById:()=>root};
 const store=new Map(),storage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)};let checks=0,opens=0,state='idle';
 const bridge={check(){checks++;state='available';return true;},status(){return JSON.stringify({state,current_version:'1.0.3',latest_version:'1.0.4',detail:'test'});},openUpdate(){opens++;return true;}};
 mod.mount(doc,storage,bridge);const card=root.children[0],row=card.children.find(x=>x.className==='row'),[check,open]=row.children;
 assert.equal(checks,0);assert.equal(open.hidden,true);assert.equal(open.disabled,true);
 check.events.click();assert.equal(checks,1);assert.equal(open.hidden,false);assert.equal(open.disabled,false);open.events.click();assert.equal(opens,1);
});
