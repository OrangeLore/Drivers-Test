/* Validate untrusted imports before rendering; no third-party code or network calls. */
(function(root){
  'use strict';
  var reserved=['__proto__','constructor','prototype'];
  function identifier(value){ return typeof value==='string' && /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(value) && reserved.indexOf(value)<0; }
  function safeImage(value){
    if(typeof value!=='string' || value.length>2000000) return '';
    if(/^images\/[a-zA-Z0-9_-]+\.(svg|png|jpg|jpeg|webp)$/.test(value)) return value;
    if(/^data:image\/(png|jpeg|webp);base64,[a-zA-Z0-9+/]+=*$/.test(value)) return value;
    return '';
  }
  function text(value,max){ return typeof value==='string' && value.length<=max; }
  function positive(value,max){ return Number.isInteger(value) && value>0 && value<=max; }
  function validateDataset(d){
    if(!d || typeof d!=='object' || Array.isArray(d) || !identifier(d.key) || !text(d.name,150) || !d.name.trim()) return 'Invalid test-set key or name.';
    if(!Array.isArray(d.questions) || !d.questions.length || d.questions.length>5000) return 'Test sets need 1–5000 questions.';
    if(d.jurisdiction!==undefined && !text(d.jurisdiction,200)) return 'Invalid jurisdiction.';
    for(var i=0;i<d.questions.length;i++){
      var q=d.questions[i];
      if(!q || typeof q!=='object' || !text(q.q,10000) || !q.q.trim() || !Array.isArray(q.options) || q.options.length<2 || q.options.length>6 || !q.options.every(function(o){return text(o,5000)&&o.trim();}) || !Number.isInteger(q.answer) || q.answer<0 || q.answer>=q.options.length) return 'Question '+(i+1)+' is malformed.';
      if(q.diff===undefined) q.diff='standard';
      if(['easy','standard','hard'].indexOf(q.diff)<0) return 'Invalid difficulty.';
      if(q.topic===undefined) q.topic='General';
      if(!text(q.topic,200) || (q.source!==undefined && !text(q.source,2000)) || (q.alt!==undefined && !text(q.alt,1000))) return 'Invalid question text.';
      if(q.section!==undefined && q.section!==null && !identifier(q.section)) return 'Invalid section key.';
      if(q.image && !safeImage(q.image)) return 'Images must be local sign assets or embedded raster images.';
      q.id=i+1;
    }
    if(d.testSize===undefined) d.testSize=Math.min(30,d.questions.length);
    if(!positive(d.testSize,5000) || d.testSize>d.questions.length) return 'Invalid test size.';
    if(d.passMark===undefined) d.passMark=Math.ceil(d.testSize*0.8);
    if(!positive(d.passMark,d.testSize)) return 'Invalid pass mark.';
    if(d.sections!==undefined && d.sections!==null){
      if(!Array.isArray(d.sections) || !d.sections.length || d.sections.length>20) return 'Invalid sections.';
      var keys=[], total=0;
      for(var s of d.sections){
        if(!s || !identifier(s.key) || keys.indexOf(s.key)>=0 || !text(s.name,150) || !positive(s.size,5000) || !positive(s.pass,s.size) || d.questions.filter(function(q){return q.section===s.key;}).length<s.size) return 'Invalid section format or insufficient questions.';
        keys.push(s.key); total+=s.size;
      }
      if(total!==d.testSize) return 'Section sizes must match test size.';
    }
    return null;
  }
  // Only known study fields cross the portable/import boundary. The caller must
  // validate imported questions first; localGenerated is set by the local
  // generator completion path, never from an uploaded JSON flag.
  function portableDataset(d,localGenerated){
    var generated=localGenerated===true;
    var out={key:d.key,name:d.name,testSize:d.testSize,passMark:d.passMark,builtin:false,
      unreviewed:true,generated:generated,reviewOrigin:generated?'local_generated':'imported'};
    function fields(src,dst,limits){Object.keys(limits).forEach(function(k){if(text(src[k],limits[k]))dst[k]=src[k];});}
    function sections(value){return Array.isArray(value)?value.map(function(s){return {key:s.key,name:s.name,size:s.size,pass:s.pass};}):null;}
    fields(d,out,{jurisdiction:200,source:2000});
    if(d.sections!==undefined)out.sections=sections(d.sections);
    out.questions=d.questions.map(function(q){
      var row={id:q.id,q:q.q,options:q.options.slice(),answer:q.answer,diff:q.diff,topic:q.topic};
      fields(q,row,{source:2000,alt:1000,explanation:4000,grounding:2000});
      if(q.section!==undefined)row.section=q.section;
      if(safeImage(q.image))row.image=q.image;
      if(generated&&q.imageProvenance&&typeof q.imageProvenance==='object'){
        var a=q.imageProvenance,b={};
        fields(a,b,{status:50,asset:120,asset_id:120,artwork_kind:50,source_pdf_sha256:64,source_url:2000,png_sha256:64});
        ['pdf_page','printed_page'].forEach(function(k){if(positive(a[k],10000))b[k]=a[k];});
        row.imageProvenance=b;
      }
      return row;
    });
    if(generated){
      if(['reviewed_source','explicit_text','user_selected','unverified'].includes(d.formatConfidence))out.formatConfidence=d.formatConfidence;
      var a=d.imageAudit;
      if(a&&typeof a==='object'){
        var b={};fields(a,b,{status:50,source_title:500,source_url:2000,jurisdiction:200,attribution:1000,licence_url:2000,message:2000});
        ['images_count','available_images'].forEach(function(k){if(Number.isInteger(a[k])&&a[k]>=0&&a[k]<=5000)b[k]=a[k];});
        if(a.test_format&&positive(a.test_format.testSize,5000)&&positive(a.test_format.passMark,a.test_format.testSize)){
          b.test_format={testSize:a.test_format.testSize,passMark:a.test_format.passMark};
          if(a.test_format.sections===null)b.test_format.sections=null;
          // Retain only section fields from the validated dataset when the format agrees.
          else if(Array.isArray(d.sections)&&Array.isArray(a.test_format.sections)&&a.test_format.sections.length===d.sections.length&&
            d.sections.every(function(s,i){var t=a.test_format.sections[i];return t&&t.key===s.key&&t.name===s.name&&t.size===s.size&&t.pass===s.pass;}))b.test_format.sections=sections(d.sections);
        }
        out.imageAudit=b;
      }
    }
    return out;
  }
  var api={identifier:identifier,safeImage:safeImage,validateDataset:validateDataset,portableDataset:portableDataset};
  if(typeof module==='object' && module.exports) module.exports=api;
  else root.PracticeSecurity=api;
})(typeof window==='object'?window:globalThis);
