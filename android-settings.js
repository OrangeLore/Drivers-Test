/* Device-local Android UI scale. No networking or learner-data access. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.RoadTripDevice=factory();})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';var KEY='rt_device_ui_scale';
 function valid(n){return typeof n==='number'&&Number.isInteger(n)&&n>=80&&n<=125&&n%5===0;}
 function load(storage){try{var raw=storage.getItem(KEY);if(raw===null)return 100;var n=JSON.parse(raw);return valid(n)?n:100;}catch(e){return 100;}}
 function save(storage,n){if(!valid(n))return false;try{var raw=JSON.stringify(n);storage.setItem(KEY,raw);return storage.getItem(KEY)===raw;}catch(e){return false;}}
 function apply(doc,n){if(!valid(n))n=100;doc.documentElement.style.zoom=String(n/100);return n;}
 function mount(doc,storage){
  var card=doc.createElement('div');card.className='card';card.id='rtScaleSettings';
  var heading=doc.createElement('h2');heading.textContent='Whole-interface scale';card.appendChild(heading);
  var description=doc.createElement('p');description.className='muted';description.textContent='Scales the entire interface, including controls, pictures and text. Saved for this device, across nickname profiles. Text-size settings still work separately.';card.appendChild(description);
  var label=doc.createElement('label');label.htmlFor='rtUIScale';label.textContent='Interface size';card.appendChild(label);
  var output=doc.createElement('p');output.id='rtUIScaleValue';output.setAttribute('aria-live','polite');card.appendChild(output);
  var slider=doc.createElement('input');slider.type='range';slider.id='rtUIScale';slider.min='80';slider.max='125';slider.step='5';slider.style.width='100%';slider.style.minHeight='44px';card.appendChild(slider);
  var status=doc.createElement('p');status.className='muted';status.setAttribute('role','status');
  var value=load(storage);function render(){apply(doc,value);slider.value=String(value);slider.setAttribute('aria-valuetext',value+' percent');output.textContent='Interface scale: '+value+'%';smaller.disabled=value===80;larger.disabled=value===125;}
  function change(n){if(!valid(n))return;value=n;status.textContent=save(storage,value)?'':'This setting could not be saved; it will reset after closing the app.';render();}
  function button(text,fn){var b=doc.createElement('button');b.type='button';b.className='btn secondary';b.textContent=text;b.addEventListener('click',fn);return b;}
  var row=doc.createElement('div');row.className='row';row.style.flexWrap='wrap';row.style.gap='8px';
  var smaller=button('Smaller interface',function(){change(Math.max(80,value-5));}),larger=button('Larger interface',function(){change(Math.min(125,value+5));});
  row.appendChild(smaller);row.appendChild(larger);row.appendChild(button('Reset interface to 100%',function(){change(100);}));card.appendChild(row);card.appendChild(status);
  slider.addEventListener('input',function(){change(Number(slider.value));});
  doc.getElementById('screen-settings').prepend(card);render();return {getScale:function(){return value;}};
 }
 return {valid:valid,load:load,save:save,apply:apply,mount:mount};
});
