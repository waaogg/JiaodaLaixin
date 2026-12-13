'use strict';
// The same source/verification view is used in answers and the notice sheet.
function factProof(data,more=[]){
 const proof=data?.fieldProof||[],groups=[];
 for(const item of proof){
  let g=groups.find(g=>g.field===item.field&&g.url===item.url);
  if(!g){g={field:item.field,url:item.url,source:item.source,quotes:[]};groups.push(g)}
  if(!g.quotes.includes(item.quote))g.quotes.push(item.quote)
 }
 return list(groups,x=>'<div class="nf-proof"><b>'+esc(x.field)+'</b>'+list(x.quotes,q=>'<p>'+esc(q)+'</p>')+docLink(x.url,x.source||'核对原文')+'</div>')+
 list(more,x=>'<div class="nf-proof"><b>'+esc(x.source)+' · '+(x.mode==='live'?'本轮回读':'收录快照')+'</b>'+list(x.quotes,q=>'<p>'+esc(q)+'</p>')+docLink(x.url,x.title)+'</div>')
}
const factNotes=x=>list(x?.fieldNotes||[],n=>'<p class="nf-caution">'+icon('file',14)+esc(n)+'</p>');
function materialRows(x){
 return x.materialGroups?.length?x.materialGroups.map(g=>[g.stage,g.items.join('、')]):[['材料',x.materials?.join('、')]]
}
function detailFacts(a){
 const x=a.verified;
 if(!x)return '';
 const fields=[['地点',x.where||x.placeNote],['报名',x.signup],['费用',x.fee],...materialRows(x),['提交',x.upload]].filter(pair=>pair[1]);
 const links=factProof(x,a.relatedSources);
 if(!fields.length&&!x.fieldNotes?.length&&!links)return '';
 return '<div class="nf-check">'+(fields.length?quickFields(fields):'')+factNotes(x)+
 (links?'<details class="nf-sources"><summary>逐项核对原文'+(a.relatedSources?.length?' · 含 '+a.relatedSources.length+' 份相关通知':'')+'</summary>'+links+'</details>':'')+'</div>'
}
function singleWatch(a){
 return state.watches.find(w=>w.target&&(w.target===a.id||a.copies?.includes(w.target)||w.items?.includes(a.id)))
}
nextActs.trackDoc=async id=>{
 const a=get(id), user=uid, existing=a&&singleWatch(a), seq=dialogSeq;
 if(!a)throw Error('通知有更新，请刷新后重试');
 if(existing)return watchItem(existing.id);
 const result=await api('trackNotice',{id,rev:a.revKey||''});
 if(user!==uid)return;
 if(modal.open&&seq===dialogSeq&&modal.classList.contains('detail'))close();
 await sync();
 if(user!==uid)return;
 if(result.existing)return watchItem(result.id);
 toastUndo('已置顶追踪，变更时站内提醒','undoTrack',result.undo)
};
nextActs.undoTrack=async token=>{
 await api('undoPlan',{token});
 await sync();
 toast('已撤销本次追踪')
};
const pinPosition=new Map();
const currentPins=()=>state.watches.filter(w=>!w.paused&&(!w.until||w.until>=state.today));
function pinnedNotices(tracked){
 if(!tracked.length)return '';
 const last=pinPosition.get(uid), pages=Math.ceil(tracked.length/2);
 const page=last?.first===tracked[0].id?Math.min(pages-1,last.page):0;
 const body=list(tracked.slice(page*2,page*2+2),w=>{
  const a=w.target?get(w.items[0])||get(w.target):null;
  const label=a?coverTitle(a):w.q;
  const note=a?.nextSlot?.date?fmt(a).replace(/（即[^）]*）/g,''):w.target?'更正和时间变化会提醒你':w.items.length?'匹配 '+w.items.length+' 条通知':'有新通知时提醒你';
  return cmd(a?'detail':'watchItem','<span class="nf-pinIcon">'+(a?coverTiny(a):icon('watch',19))+'</span><span class="nf-pinCopy"><b>'+esc(label)+'</b><small>'+esc(w.target?'单条':'主题')+' · '+esc(note)+'</small></span>'+icon('right',14),'nf-pin',a?a.id:w.id,'title="'+esc(label+'，'+note)+'"')
 });
 const turns=pages===1?'':'<span class="nf-pinNav">'+cmd('pinTurn',icon('left',15),'',String((page+pages-1)%pages),'aria-label="上一组追踪"')+
   '<span aria-live="polite">'+(page+1)+' / '+pages+'</span>'+cmd('pinTurn',icon('right',15),'',String((page+1)%pages),'aria-label="下一组追踪"')+'</span>';
 return '<section class="nf-pins" aria-label="置顶追踪"><div class="nf-pinHead"><h2>正在追踪 <small>'+tracked.length+'</small></h2>'+turns+cmd('nav','管理追踪'+icon('right',14),'text-btn','watch')+'</div><div class="nf-pinGrid">'+body+'</div></section>'
}
nextActs.pinTurn=id=>{
 const pins=currentPins(),page=Number(id),el=$('.nf-pins');
 if(!el||!Number.isInteger(page)||page<0||page*2>=pins.length)return;
 const direction=document.activeElement?.getAttribute('aria-label');
 pinPosition.set(uid,{first:pins[0].id,page});
 el.outerHTML=pinnedNotices(pins);
 const buttons=document.querySelectorAll('.nf-pinNav button');
 (buttons[direction==='上一组追踪'?0:1])?.focus({preventScroll:true})
};
function detailInk(a){
 return coverOf(a)||backgroundOf(a)
}
function detailWatermark(c){
 return '<span class="nf-watermark'+paperClass(c)+'" aria-hidden="true">'+coverImage(c,true)+'</span>'
}
function summarySuit(a){
 const s=a.suit;
 if(!s?.label)return '';
 const tone={direct:'direct',near:'near',required:'required',pending:'pending',low:'low'}[s.tone]||'pending';
 return '<div class="match-strip '+tone+'"><b>'+icon(tone==='direct'?'mark':tone==='near'?'arrow':'clock',15)+esc(s.label)+'</b><span>'+esc(s.reason)+'</span></div>'
}
function detailControls(a){
 const stale=['expired','stale'].includes(a.validity)||a.archived||a.replacedBy;
 const w=singleWatch(a);
 const signup=a.slots.some(s=>s.kind==='signup'&&s.status!=='已截止');
 const handled=state.profile.handled.includes(a.id);
 const ask=!a.owner&&!stale?'<form id="noticeCommand" class="nf-ask" data-notice="'+esc(a.id)+'">'+icon('ai',19)+
 '<input maxlength="310" name="q" aria-label="问这条通知或直接交代任务" placeholder="'+(signup?'帮我收藏，截止前 3 天提醒我':'查关键变化，或帮我收藏并追踪')+'"><button type="submit" aria-label="发送给交大来信">'+messagePlane+'</button></form>':'';
 const more=(stale?'':w?cmd('watchItem',icon('watch',16)+(w.paused?'追踪已暂停':'管理这条追踪'),'subtle',w.id):cmd('trackDoc',icon('watch',16)+'追踪这条','subtle',a.id))+
   (!stale&&!a.owner?cmd('impact',icon('ai',16)+'详细分析对我的影响','subtle',a.id):'')+
   ((signup||a.done)&&!stale?cmd('done',icon('mark',16)+(a.done?'撤销报名标记':'我已报名'),'subtle',a.id):'')+
   (!stale&&!a.owner?cmd('handle',icon('mark',16)+(handled?'撤销已处理':'标为已处理'),'subtle',a.id):'')+
   (a.nextSlot?.date&&a.validity==='active'?cmd('ical',icon('calendar',16)+'导出到日历','subtle',a.id):'')+
   (a.owner?cmd('remove',icon('trash',16)+'删除我的补充','subtle',a.id):!stale?cmd('hide',icon('close',16)+(a.hidden?'恢复推荐':'不感兴趣'),'subtle',a.id):'')+
   (a.canAdjustCover?cmd('coverManage',icon('photo',16)+'调整配图','subtle',a.id):'');
 return '<div class="nf-suit">'+summarySuit(a)+'</div><div class="detail-controls nf-controls">'+ask+
 '<div class="nf-quick">'+saveButton(a,'detail')+(more?'<details class="nf-more"><summary aria-label="更多操作">'+icon('more',18)+'<span>更多</span></summary><div>'+more+'</div></details>':'')+'</div></div>'+
 (ask?'<small class="nf-caption">'+esc([a.active?'有追踪在关注这条':'',a.fav?'已收藏':'',handled?'已处理':''].filter(Boolean).join(' · ')||'能解释通知，也能收藏、跟进和设置提醒')+'</small>':'')
}
forms.noticeCommand=(f,a)=>{
 const id=f.dataset.notice, q=a.q.trim();
 if(!id||!get(id))throw Error('通知已更新，请重新打开');
 askDialog(q,false,'',id,{});
 if(q)$('#question').requestSubmit()
};
document.addEventListener('click',e=>{
 document.querySelectorAll('.nf-more[open]').forEach(el=>{if(!el.querySelector('summary').contains(e.target))el.open=false})
});
document.addEventListener('keydown',e=>{
 const more=$('.nf-more[open]');
 if(e.key==='Escape'&&more){e.preventDefault();more.open=false;$('summary',more).focus()}
});
// A file selection stays in the browser until the student chooses how to read it.
function importForm(){
 const model=state.AI&&!state.offline;
 dialog('补充通知','<form id="importForm" class="form nf-import"><p class="muted">'+
 (model?'选择「AI 识别」会将所选截图，或文档提取的文字、粘贴的正文，发送给 '+esc(state.AI)+'。本地提取只在当前服务内处理。':'当前未连接模型，可以在当前服务内提取文字或粘贴正文。')+
 '请先遮挡个人信息。保存后，共享档案的使用者都能看到正文。</p>'+
 '<label class="pick-file">'+icon('photo',20)+'选择通知截图或附件<input name="shot" type="file" accept="image/jpeg,image/png,.pdf,.docx,.xlsx"><small>JPG / PNG / PDF / DOCX / XLSX · 最大 6 MB</small></label>'+
 '<div class="nf-read">'+(model?cmd('readNotice',icon('ai',17)+'AI 识别','primary','ai'):'')+
 cmd('readNotice','本地提取','secondary','local','disabled')+'<span id="ocrStatus" role="status" aria-live="polite"></span></div>'+
 '<div id="noticePreview"></div>'+txtField('标题','title','','识别后填入，可自行修正','required maxlength="160"')+
 '<label>通知正文<textarea name="body" required rows="5" placeholder="也可以粘贴通知，点击 AI 识别整理要点" maxlength="12000"></textarea></label><div id="recognizedFacts"></div><div id="compareBox"></div>'+
 '<label class="check"><input name="watch" type="checkbox">追踪这条，按已核实的时间提醒我</label><div class="actions">'+cmd('compare','核对校内原文','secondary')+submit('确认保存')+'</div></form>');
 const f=$('#importForm'), field=f.elements.shot;
 field.onchange=()=>{
  const file=field.files[0],valid=!!file&&file.size<=6*1024*1024;
  $('#ocrStatus',f).textContent=!file?'':valid?'已选文件，尚未发送':'文件超过 6 MB，请压缩后重新选择';
  $('#noticePreview',f).replaceChildren();
  $('[data-id=local]',f).disabled=!valid;
  if(!valid||!/^image\/(png|jpeg)$/.test(file.type))return;
  const reader=new FileReader();
  const failed=()=>{if(f.isConnected&&field.files[0]===file)$('#ocrStatus',f).textContent='无法预览，请重新选择清晰的 JPG 或 PNG 图片'};
  reader.onload=()=>{
   if(!f.isConnected||field.files[0]!==file)return;
   const picture=document.createElement('img');picture.alt='所选通知截图，供核对';
   picture.onerror=failed;picture.src=reader.result;
   $('#noticePreview',f).append(picture)
  };
  reader.onerror=failed;reader.readAsDataURL(file)
 };
 f.oninput=e=>{
  if(e.target.name==='watch')return;
  $('#compareBox',f).replaceChildren();$('#recognizedFacts',f).replaceChildren();
  if(e.target.name==='body'||e.target.name==='title')$('#ocrStatus',f).textContent=''
 }
}
async function uploadPayload(file,ai){
 if(file.size>6*1024*1024)throw Error('请将文件压缩至 6 MB 以内');
 // Re-encode on device for AI vision, discarding EXIF and limiting transfer size.
 if(ai&&/^image\/(png|jpeg)$/.test(file.type)&&window.createImageBitmap){
  const bitmap=await createImageBitmap(file);
  try{
   const ratio=Math.min(1,2900/Math.max(bitmap.width,bitmap.height),Math.sqrt(4600000/(bitmap.width*bitmap.height)));
   const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*ratio));canvas.height=Math.max(1,Math.round(bitmap.height*ratio));
   const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
   return canvas.toDataURL('image/jpeg',.92).split(',')[1]
  }finally{bitmap.close()}
 }
 return new Promise((ok,no)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=()=>no(Error('无法读取文件，请重新选择'));reader.readAsDataURL(file)})
}
nextActs.readNotice=async mode=>{
 const f=$('#importForm');if(!f||f.dataset.busy)return;
 const status=$('#ocrStatus',f), file=f.elements.shot.files[0], ai=mode==='ai', text=f.elements.body.value;
 if(!file&&(!ai||text.trim().length<5)){status.textContent='请先选择文件或粘贴通知正文';f.elements.body.focus();return}
 const controls=Array.from(f.elements).filter(x=>!x.disabled);
 const originalTitle=f.elements.title.value;
 controls.forEach(n=>n.disabled=true);f.dataset.busy='1';status.className='spin';
 status.textContent=ai?(file&&/^image/.test(file.type)?'模型正在读图并核对要点…':'模型正在核对通知原文…'):'正在提取文字…';
 try{
  const data=file?{file:await uploadPayload(file,ai)}:{text};
  if(!f.isConnected)return;
  const r=await api(ai?'recognizeNotice':/\.(pdf|docx|xlsx)$/i.test(file.name)?'fileText':'ocr',ai?{...data,consent:true}:data);
  if(!f.isConnected)return;
  if(file)f.elements.body.value=r.text;
  if(!originalTitle||f.dataset.lastTitle===originalTitle)f.elements.title.value=r.title||(r.text.split(/\r?\n/).filter(Boolean)[0]||'').slice(0,120);
  f.dataset.lastTitle=r.title||'';
  $('#recognizedFacts',f).innerHTML=ai?'<div class="nf-recognized"><b>AI 提取的原句 · 保存前请核对</b>'+
   quickFields(r.points.map(x=>[x.field,x.quote]))+list(r.notes,s=>'<p class="nf-caution">'+esc(s)+'</p>')+'</div>':'';
  status.textContent=(ai?(r.kind==='image'?'AI 已读图':'AI 已整理'):'本地已提取')+'，请核对后保存。'+(r.truncated?'仅保留前 12000 字。':'');
  try{await nextActs.compare()}catch{if(f.isConnected)$('#compareBox',f).textContent='校内原文对照暂时不可用，可稍后重试。'}
 }catch(e){status.textContent=err(e)+(ai?' 可重新识别，或选择本地提取。':'')}
 finally{controls.forEach(n=>n.disabled=false);status.className='';delete f.dataset.busy}
};
