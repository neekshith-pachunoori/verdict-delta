const $ = id => document.getElementById(id);
const make = (tag, value, style) => {
  const el = document.createElement(tag);
  if (value !== undefined) el.textContent = value;
  if (style) el.className = style;
  return el;
};
let initial, archive, report;
async function request(path, options) {
  const res = await fetch('/api/' + path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the input lengths and file formats.');
  return data;
}
function mode(saved) {
  $('saved').classList.toggle('active', saved);
  $('fresh').classList.toggle('active', !saved);
  $('replay').hidden = !saved;
  $('compose').hidden = saved;
  $('results').hidden = true;
  $('status').textContent = '';
}
function showClaim(claim, other) {
  const block = make('p', undefined, 'sentence');
  if (!other) { block.textContent = claim; return block; }
  const a = claim.split(/\s+/), b = other.split(/\s+/);
  let head=0, tail=0;
  while(head<Math.min(a.length,b.length) && a[head]===b[head]) head++;
  while(tail<Math.min(a.length,b.length)-head && a.at(-1-tail)===b.at(-1-tail)) tail++;
  a.forEach((word,i)=>{
    if(i) block.append(' ');
    block.append(i>=head && i<a.length-tail ? make('mark',word) : word);
  });
  return block;
}
function render(data) {
  report=data;
  $('results').hidden=false;
  $('answers').replaceChildren();
  $('ledger').replaceChildren();
  $('change').textContent=data.changed===null ? 'Verdict' : data.changed ? 'Verdict changed' : 'Verdict unchanged';
  data.answers.forEach((a,i)=>{
    const card=make('article',undefined,'card');
    const header=make('div',undefined,'row');
    header.append(make('span',i?'EDITED':'ORIGINAL','overline'),make('span',a.verdict,'tag '+a.verdict));
    card.append(header,showClaim(a.claim,data.answers[1-i]?.claim),make('p',a.reason,'reason'));
    if (a.evidence_id!=='NONE') {
      const link=make('a','View '+a.evidence_id+' ↓','ref');
      link.href='#'+a.evidence_id;
      card.append(link);
    }
    if(a.gold) card.append(make('p','Expected · '+a.gold+(a.gold_id?' / '+a.gold_id:''),'hint'));
    if(a.rule || a.guard || a.raw) {
      const trace=make('details');
      const d=a.raw || a.before_rule;
      trace.append(make('summary',a.rule?'Rule applied · inspect model output':'Validation check · inspect output'));
      trace.append(make('p',d ? d.verdict+' · '+d.evidence_id+' — '+d.reason : a.reason));
      card.append(trace);
    }
    $('answers').append(card);
  });
  $('meta').textContent=[data.model,data.retriever,data.evidence.length+' of '+data.pool_size+' passages',
    data.seconds!==undefined ? data.seconds+'s' : 'recorded'].join(' · ');
  data.evidence.forEach(p=>{
    const row=make('article',undefined,'piece');
    row.id=p.id;
    const body=make('div');
    const cited=data.answers.filter(a=>a.evidence_id===p.id).length;
    body.append(make('p',p.source+'  /  p. '+p.page+(cited?'  ·  cited':''),'hint'),make('p',p.text));
    row.append(make('strong',p.id,'overline'),body);
    $('ledger').append(row);
  });
  if(!data.evidence.length) $('ledger').append(make('div','No matching passages.', 'card'));
}
async function saved() {
  mode(true);
  try {
    if(!archive) {
      const selected=$('probe').value || '4';
      archive=await request('replay?method='+$('record').value);
      $('probe').replaceChildren();
      archive.cases.forEach((entry,i)=>$('probe').add(new Option(entry.edit[0].toUpperCase()+entry.edit.slice(1),i)));
      $('probe').value=selected;
      $('provenance').textContent='Recorded local Qwen run on hand-written cases from three fictional studies. Reference labels are shown for comparison.';
    }
    render(archive.cases[Number($('probe').value)]);
  } catch(e) {mode(false); $('status').textContent=e.message;}
}
$('record').onchange=()=>{archive=null; saved();};
$('fresh').onclick=()=>mode(false);
$('saved').onclick=$('probe').onchange=saved;
$('sample').onclick=()=>{
  $('files').value='';
  $('source').value=initial.text;
  [$('claim').value,$('variant').value]=initial.claims;
  $('results').hidden=true;
};
$('clear').onclick=()=>{
  for(const id of ['source','files','claim','variant']) $(id).value='';
  $('results').hidden=true;
  $('status').textContent='';
};
$('edit').onclick=async()=>{
  const claims=report.answers.map(a=>a.claim);
  mode(false);
  $('files').value='';
  $('source').value=initial.corpus;
  [$('claim').value,$('variant').value]=claims;
  $('form').elements.method.value=report.retriever;
  $('variant').focus();
};
$('form').oninput=()=>{ $('results').hidden=true; $('status').textContent=''; };
$('engine').onchange=()=>{ $('checks').disabled=$('engine').value==='baseline'; };
$('form').onsubmit=async e=>{
  e.preventDefault();
  const payload=new FormData(e.target);
  for (const file of $('files').files) payload.append('files',file);
  payload.set('checks',String($('checks').checked));
  $('results').hidden=true;
  $('status').textContent='Retrieving evidence and checking each claim…';
  const controls=[...e.target.elements,$('saved'),$('fresh')];
  controls.forEach(c=>c.disabled=true);
  try {
    render(await request('audit',{method:'POST',body:payload}));
    $('status').textContent='';
    $('change').scrollIntoView({behavior:'smooth',block:'center'});
  } catch(e) { $('status').textContent=e.message; }
  finally { controls.forEach(c=>c.disabled=false); $('engine').onchange(); }
};
$('export').onclick=()=>{
  const link=make('a');
  link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
  link.download='verdict-delta.json'; link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};
(async()=>{
  try{
    initial=await request('start');
    for(const [key,name] of Object.entries(initial.models)) $('engine').add(new Option(key==='baseline'?name:key+' · '+name,key));
    $('engine').value=initial.engine;
    await saved();
  }catch(e){$('status').textContent=e.message;}
})();
