/* Device-only conversation snapshots. Old receipts are read-only and cannot trigger actions. */
const transcripts=(()=>{
 const ttl=7*86400000,temporary=new Map(),memoryOnly=new Set();
 const key=()=> 'campus-conversations-v3-'+uid+(state?.rehearsal?'-demo':'');
 const legacyKey=()=> 'campus-query-v2-'+uid;
 const newId=()=>Array.from(crypto.getRandomValues(new Uint32Array(3)),n=>n.toString(36)).join('');
 const copy=(obj,keys)=>Object.fromEntries(keys.filter(k=>obj?.[k]!=null).map(k=>[k,obj[k]]));
 const time=t=>new Date(+t).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false});
 function commit(items){
  const k=key();
  temporary.set(k,items);
  let v=items.slice();
  while(true){
   try{localStorage.setItem(k,JSON.stringify(v));memoryOnly.delete(k);return true}catch{
    if(v.length<2){memoryOnly.add(k);try{localStorage.removeItem(k)}catch{}return false}
    v=v.slice(0,-1)
   }
  }
 }
 function read(){
  const now=Date.now(),k=key();
  let records=temporary.get(k)||[];
  try{
   const v=JSON.parse(localStorage.getItem(k)||'null');
   if(!memoryOnly.has(k)&&Array.isArray(v))records=v
  }catch{}
  const valid=records.filter(t=>t&&typeof t.id==='string'&&Array.isArray(t.turns)&&t.time>=now-ttl);
  let changed=valid.length!==records.length;
  for(const item of valid){
   const fresh=item.turns.filter(t=>t.time>=now-ttl);
   if(fresh.length!==item.turns.length){item.turns=fresh;changed=true}
  }
  if(!state?.rehearsal)try{
   const old=JSON.parse(sessionStorage.getItem(legacyKey())||'[]');
   if(Array.isArray(old)&&old.length){
    for(const v of old){
     if(!v.q||v.time<now-86400000||valid.some(t=>t.turns.some(s=>s.run===v.run)))continue;
     valid.push({id:newId(),time:v.time,source:v.source,watch:v.watch,item:v.id,turns:[{time:v.time,q:v.q,headline:v.summary,run:v.run,token:v.token}]})
    }
    changed=true
   }
  }catch{}
  const kept=valid.filter(x=>x.turns.length).sort((a,b)=>b.time-a.time).slice(0,24);
  if(changed&&commit(kept))try{sessionStorage.removeItem(legacyKey())}catch{}
  return kept
 }
 function wrap(r,scope,q,info={}){
  const d=r.result||{};
  const item={run:r.run,q,time:Date.now(),pending:!r.done,...copy(d,['headline','question','verdict','reminder','mode','token','subject','scopeTopic','actions','seenKeys','coverage']),error:r.error||'',...info};
  item.cards=(d.cards||[]).slice(0,12).map(c=>copy(c,['title','url','source','when','keyPoint','label','level','why','next','audience','requirements','needs','where','materials','materialGroups','placeNote','placeState','signup','fee','upload']));
  item.citations=(d.evidence||[]).slice(0,8).map(c=>({title:c.title,url:c.url,quote:(c.quote||'').slice(0,160)}));
  return item
 }
 function save(r,scope,q,info={}){
  if(!r.run||!scope.thread||scope.uid!==uid)return;
  const list=read();
  const old=list.find(x=>x.id===scope.thread);
  if(scope.deleted)return;
  const turn=wrap(r,scope,q,info);
  const turns=(old?.turns||[]).filter(x=>x.run!==turn.run);
  turns.push(turn);
  const record={id:scope.thread,time:turn.time,turns:turns.slice(-40),item:scope.item||'',source:scope.source||'',watch:scope.watch||''};
  const done=commit([record,...list.filter(x=>x.id!==record.id)].slice(0,24));
  if(!done&&r.done)toast('浏览器空间不足，对话仅保留在本页。')
 }
 function clear(id){
  const records=read();
  if(!id||session.thread===id){
    session.deleted=true;
    if($('#transcript'))$('#transcript').innerHTML='';
  }
  commit(id?records.filter(t=>t.id!==id):[]);
  try{sessionStorage.removeItem(legacyKey())}catch{}
 }
 function menu(compact=false){
  const items=read();
  if(compact&&!items.length)return '';
  return '<section class="thread-menu'+(compact?' compact':'')+'"><div class="thread-line"><strong>'+(compact?'最近对话':'历史对话')+'</strong>'+
    (compact?cmd('historyMenu','查看全部'+icon('right',13),'subtle'):cmd('historyBack',icon('left',16)+'返回对话','subtle'))+'</div>'+
    (compact?'':'<p class="history-note">仅保存在此浏览器，最多 7 天、24 个对话，每个保留最近 40 轮。历史答复只供回看，办理前请重新查证。</p>')+
    list(items.slice(0,compact?3:24),t=>{
      const recent=t.turns.at(-1);
      return '<div class="thread-entry">'+cmd('resumeQuery','<span>'+esc(t.turns[0].q)+'</span><small>'+esc(time(t.time))+' · '+t.turns.length+' 轮'+(recent.pending?' · 处理中':'')+(t.id===session.thread?' · 当前':'')+'</small>','thread-open',t.id)+
       (compact?'':ic('deleteQuery','close','删除这次对话',t.id))+'</div>'
    })+(!items.length?'<p class="muted">这里还没有对话。</p>':compact?'':cmd('clearQueries','清空本机对话','subtle clear-history'))+'</section>'
 }
 function display(t){
  const title=t.verdict||t.headline||t.question||t.error||(t.pending?'查证尚未完成':'此条仅保留了提问');
  const cards=t.cards||[],links=t.citations||[];
  return '<article class="past-turn"><div class="question-line">'+esc(t.q)+'</div><div class="prior-reply">'+
    '<small class="past-label">'+esc(time(t.time))+' · 当时的答复</small><h4>'+esc(title)+'</h4>'+
    coverageLine(t)+(t.reminder?'<p>'+esc(t.reminder)+'</p>':'')+
    list(t.actions,x=>'<small>'+esc(x)+'</small>')+
    (cards.length||links.length?'<details class="past-sources"><summary>查看当时的结果和依据'+(cards.length?' · '+cards.length+' 项':'')+'</summary>'+
     list(cards,x=>'<div class="prior-item"><b>'+esc(x.label)+' · '+esc(x.title)+'</b>'+
       list([...new Set([x.keyPoint,x.when,x.placeState?x.where||x.placeNote:x.where?'旧版地点未核验，请重新查证':'',x.signup,x.fee,x.audience,x.requirements,x.materialGroups?.length?x.materialGroups.map(g=>g.stage+' · '+g.items.join('、')).join(' / '):x.materials?.join('、'),x.upload,x.why,x.next].filter(Boolean))],s=>'<p>'+esc(s)+'</p>')+docLink(x.url,x.source||'原文')+'</div>')+
     list(links,x=>'<div class="prior-item"><p>'+esc(x.quote)+'</p>'+docLink(x.url,x.title)+'</div>')+'</details>':'')+'</div></article>'
 }
 function paint(scope,except=''){
  const el=$('#transcript');if(!el)return;
  const turns=read().find(t=>t.id===scope.thread)?.turns||[];
  el.innerHTML=list(turns.filter(t=>t.run!==except),display)
 }
 function pending(scope,run){
   return !scope.deleted&&scope.uid===uid&&!!read().find(t=>t.id===scope.thread)?.turns.some(t=>t.run===run&&t.pending)
 }
 async function finishInBackground(scope,run,q){
   // The server already owns this job. Poll that opaque ID only, never send
   // the question or its actions a second time when a chat is switched.
   for(let i=0;i<95&&pending(scope,run);i++){
    try{
     const r=await api('progress',{run});
     if(!pending(scope,run))return;
     if(r.done){
       save(r,scope,q,{context:r.result?.followContext||q});
       if($('#recentThreads')&&!$('#conversation')?.hidden)$('#recentThreads').innerHTML=menu(true);
       if($('#chatArchive')&&!$('#chatArchive').hidden&&!$('#chatArchive [data-act^=confirm]'))$('#chatArchive').innerHTML=menu();
       if(r.result?.actions?.length)await sync();
       return
     }
    }catch{return}
    await new Promise(resolve=>setTimeout(resolve,1700))
   }
 }
 return {newId,read,menu,save,clear,paint,pending,finishInBackground}
})();
function pastQueries(){return '<div id="recentThreads">'+transcripts.menu(true)+'</div>'}
function archiveMode(open){
 const panel=$('#chatArchive');if(!panel)return;
 if(open)panel.innerHTML=transcripts.menu();
 panel.hidden=!open;
 $('#conversation').hidden=open;
 $('.compose-wrap',drawer).hidden=open;
 if(open)clearCitation();
 if(!open&&$('#recentThreads'))$('#recentThreads').innerHTML=transcripts.menu(true)
}
function scrollToTurn(){
 const pane=$('#conversation'),answer=$('#answer');
 if(!pane||!answer)return;
 const active=answer.getBoundingClientRect().top-pane.getBoundingClientRect().top+pane.scrollTop;
 pane.scrollTop=Math.max(0,active-24)
}
nextActs.historyMenu=()=>archiveMode(true);
nextActs.historyBack=()=>archiveMode(false);
nextActs.deleteQuery=id=>{
 const el=$('#chatArchive .thread-open[data-id="'+CSS.escape(id)+'"]')?.parentElement;
 if(el)el.innerHTML='<span>删除这次对话？</span>'+cmd('confirmDeleteQuery','删除','subtle clear-history',id)+cmd('historyMenu','保留','subtle')
};
nextActs.confirmDeleteQuery=id=>{
 const current=session.thread===id;
 transcripts.clear(id);
 if(current)askDialog('',false,'','',{});
 archiveMode(true)
};
nextActs.clearQueries=()=>{
 const el=$('#chatArchive .clear-history');
 if(el)el.outerHTML='<div class="thread-line"><span>清空当前档案在此浏览器的全部对话？</span>'+cmd('confirmClearQueries','清空','subtle clear-history')+cmd('historyMenu','保留','subtle')+'</div>'
};
nextActs.confirmClearQueries=()=>{transcripts.clear();askDialog('',false,'','',{});toast('本机对话已清空')};
nextActs.resumeQuery=async id=>{
 const item=transcripts.read().find(t=>t.id===id);if(!item)return;
 const last=item.turns.at(-1);resumeId=item.id;
 askDialog('',false,'',item.item||'',{source:item.source||'',watch:item.watch||'',thread:item.id});
 const scope=session, area=$('#answer');
 const live=()=>area.isConnected&&drawer.open&&session===scope;
 const restore=turn=>{
   asked=turn.q;previousQ=turn.context||turn.q;scope.previous=turn.token||'';
   scope.seen=turn.seenKeys||[];scope.topic=turn.scopeTopic||'';
 };
 restore(last);
 transcripts.paint(scope);
 area.innerHTML='<p class="resume-note">已恢复对话。可接着提问，或重新查证最新情况。</p>';
 scrollToTurn();$('#question textarea').placeholder='接着上次的话题…';
 if(!last.pending)return;
 area.innerHTML='<p class="runline spin">正在取回原任务…</p>';
 scope.busy=true;
 try{
  while(live()){
   const r=await api('progress',{run:last.run});
   if(!live())return;
   if(r.done){
    if(transcripts.pending(scope,last.run))transcripts.save(r,scope,last.q,{context:r.result?.followContext||last.q});
    restore(transcripts.read().find(t=>t.id===scope.thread)?.turns.at(-1)||last);
    transcripts.paint(scope);
    area.innerHTML='<p class="resume-note">已恢复这次查证。</p>';
    if(r.result?.actions?.length)await sync();
    scrollToTurn();return
   }
   await new Promise(resolve=>setTimeout(resolve,1200))
  }
 }catch{
  if(live()){
   if(transcripts.pending(scope,last.run))transcripts.save({run:last.run,done:true,error:'任务记录已失效，请核查操作结果后再提问。'},scope,last.q);
   transcripts.paint(scope);area.innerHTML='';scrollToTurn()
  }
 }finally{scope.busy=false}
};
