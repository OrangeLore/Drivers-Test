/* Offline study remains the default; optional native checks contact the official GitHub release. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.RoadTripUpdates=factory();})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';var KEY='rt_device_update_opt_in';
 function optIn(storage){try{return storage.getItem(KEY)==='true';}catch(e){return false;}}
 function saveOptIn(storage,on){try{var expected=on?'true':'false';storage.setItem(KEY,expected);return storage.getItem(KEY)===expected;}catch(e){return false;}}
 function mount(doc,storage,bridge){
  if(!bridge||typeof bridge.check!=='function'||typeof bridge.status!=='function'||typeof bridge.openUpdate!=='function')return;
  var parent=doc.getElementById('screen-settings');if(!parent)return;
  var card=doc.createElement('div');card.className='card';card.id='rtUpdateSettings';
  var heading=doc.createElement('h2');heading.textContent='App updates';card.appendChild(heading);
  var explanation=doc.createElement('p');explanation.className='muted';explanation.textContent='Study always works offline. Checking for an update contacts only the official public GitHub release. GitHub sees ordinary connection metadata such as your IP address and a fixed app user-agent, but no learner information. An update opens in your browser. Android asks you to confirm installation. Install over the existing app; if Android offers a new app or requires uninstalling, stop.';card.appendChild(explanation);
  var status=doc.createElement('p');status.setAttribute('role','status');status.setAttribute('aria-live','polite');card.appendChild(status);
  var row=doc.createElement('div');row.className='row';row.style.flexWrap='wrap';row.style.gap='8px';card.appendChild(row);
  function button(text,fn){var b=doc.createElement('button');b.type='button';b.className='btn secondary';b.textContent=text;b.addEventListener('click',fn);row.appendChild(b);return b;}
  var timer=null, ticks=0;
  function show(){var s;try{s=JSON.parse(bridge.status());}catch(e){s={state:'unavailable'};} var states=['idle','checking','current','available','unavailable'];if(!s||!states.includes(s.state))s={state:'unavailable'};
   var version=typeof s.current_version==='string'?s.current_version:'unknown';status.textContent='Installed '+version+'. '+(typeof s.detail==='string'?s.detail:'Update status unavailable.');
   if(s.state==='available'&&typeof s.latest_version==='string')status.textContent+=' Release '+s.latest_version+'.';
   check.disabled=s.state==='checking';open.hidden=s.state!=='available';open.disabled=s.state!=='available';return s.state;
  }
  function poll(){ticks++;if(show()==='checking'&&ticks<60){timer=setTimeout(poll,500);}else timer=null;}
  function start(){if(timer!==null)clearTimeout(timer);ticks=0;try{bridge.check();}catch(e){}poll();}
  var check=button('Check for updates',start),open=button('Open official update',function(){try{if(!bridge.openUpdate())status.textContent='Could not open update. Check again.';}catch(e){status.textContent='Could not open update.';}});open.hidden=true;
  var label=doc.createElement('label'), auto=doc.createElement('input');auto.type='checkbox';auto.checked=optIn(storage);label.appendChild(auto);label.appendChild(doc.createTextNode(' Check automatically when opening the app (optional)'));card.appendChild(label);
  auto.addEventListener('change',function(){if(!saveOptIn(storage,auto.checked)){auto.checked=false;status.textContent='Could not save this setting.';}else if(auto.checked)start();});
  parent.appendChild(card);if(optIn(storage))start();else show();
 }
 return {mount:mount,optIn:optIn,saveOptIn:saveOptIn};
});
