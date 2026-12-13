/* 一句话办事 · the source, result order and one-time permissions have distinct lifetimes. */
const effortNames={auto:'智能选择',low:'轻思考',high:'深度思考',off:'关闭思考'};
const taskNames={agent:'查找与选来源',resolve:'复杂问题查证',cards:'匹配与复核',impact:'个人提醒',plan:'一句话操作',ai:'通知解读',notice:'补充通知识别',onboard:'偏好提取',rank:'AI 精选',automation:'后台分析与日报',q:'快捷问答'};
const groupNames=['大厂','1.5 线','中大厂','初创企业','国企央企','科研院所'];
const thinkingOptions=(value='auto')=>list(Object.entries(effortNames),([k,v])=>'<option value="'+k+'" '+(k===value?'selected':'')+'>'+v+(k==='high'?' · high':k==='low'?' · low':'')+'</option>');
const onlineDefault=()=>!state.offline&&localStorage.campusOnline!=='no';
const aiPrivacy=()=>state.offline?'离线浏览，使用已收录的公开快照。':'问答仅发送你的问题、必要偏好与公开资料。只有你在补充通知中选择 AI 识别时，才会发送指定图片或文字。请勿填写个人身份信息。';
function morePrefs(p){
 return '<div class="formpair">'+txtField('技能或细分方向','skills',p.skills,'例如交互设计、Python','maxlength="25"')+txtField('常用空闲时段','freeTime',p.freeTime,'例如 18:00-21:00','maxlength="11"')+'</div>'+
 '<details class="pref-fold"><summary>我的企业分组</summary><small>用顿号分隔企业名。分组只反映你的选择，未填写的企业显示为未分组。</small><div class="formpair">'+list(groupNames,(n,i)=>txtField(n,'co'+i,(p.companies?.[n]||[]).join('、'),'填写企业名称','maxlength="900"'))+'</div></details>'
}
function prefData(data){return {companies:Object.fromEntries(groupNames.map((v,i)=>[v,data.get('co'+i)]))}}
nextActs.thinkPrefs=()=>{
 dialog('AI 思考档位','<form id="thinkingForm" class="form"><p class="muted">自动按任务选择。轻思考适合快速整理，深度思考适合多条件查证，等待时间可能更长。</p>'+
 '<div class="think-grid">'+list(Object.entries(taskNames),([k,label])=>'<label>'+esc(label)+'<select name="'+k+'">'+thinkingOptions(state.profile.thinking?.[k]).replace('智能选择','自动 · '+(effortNames[state.aiDefaults?.[k]]||'按任务选择'))+'</select></label>')+'</div>'+
 '<small>'+esc(state.AI||'未连接模型')+' · 后台任务合并处理，采用主档案的设置。关闭思考仍可使用 AI。</small><div class="actions">'+submit('保存设置')+cmd('autoThink','全部恢复自动','subtle')+'</div></form>')
};
nextActs.autoThink=()=>{for(const e of $('#thinkingForm').querySelectorAll('select'))e.value='auto'};
forms.thinkingForm=async(f,a)=>{await change('profile',{thinking:a},'AI 思考设置已保存');close()};
function storyStrip(a){return summarySuit(a)}
const queries=['找与我的专业对口、还能报名的竞赛','帮我盯着有集体活动证明的社会实践','这周末兴庆有哪些免费讲座？','校园卡丢了要怎么补办？'];
const trackPrompts=['帮我盯着学院发布的奖学金通知','有新的社会实践招募就提醒我','帮我追踪能个人参加的专业竞赛，截止前三天提醒我'];
let session={},impactKeys={},watchDraft={},isStrict=false;
function scopeHtml(){
 const parts=[[session.source&&state.sites[session.source],'来源'],[questionId&&get(questionId)?.title,'通知'],[session.watch&&state.watches.find(x=>x.id===session.watch)?.q,'追踪']];
 return list(parts.filter(([v])=>v),([v,label])=>'<span class="scope-pill">'+esc(label)+' · '+esc(v.length>22?v.slice(0,22)+'…':v)+ic('clearScope','close','清除当前范围')+'</span>')
}
function scopeFromPage(){
 if(view==='explore'&&catalog.source)return {source:catalog.source};
 return {}
}
function askDialog(q='',search=false,kind='',id='',scope=null){
 questionId=id;previousQ='';autoForm=kind==='watch';asked=q;askResult=null;lastRun=null;isStrict=false;
 session={thread:transcripts.newId(),uid,item:id,...(scope||(!id?scopeFromPage():{})),kind,previous:'',busy:false,seen:[],topic:''};
 const title=search?'搜索通知库':autoForm?'一句话追踪':id?'问这条通知':'交大来信';
 const choices=autoForm?trackPrompts:queries;
 const welcome=search?'<h3>查找通知</h3><p>输入标题、栏目或关键词。</p>':'<div class="au-chatMark">'+planeMark+'</div>'+
 '<h2>'+(session.source?'想在这个渠道查什么？':id?'想了解哪一项？':autoForm?'想让我帮你留意什么？':'有什么想了解的？')+'</h2>'+
 '<p>'+(autoForm?'说出目标、条件和提醒时间，追踪后可随时撤销。':'可以查公开通知，也可以直接说“帮我收藏、设提醒”。')+'</p>'+
 '<div class="suggest-grid">'+list(id?['我具体要做什么？','时间和地点有变动吗？','帮我收藏这条，提前三天提醒我']:session.source?['查一下这个渠道的通知','这个渠道有社会实践就提醒我']:choices,t=>cmd('prompt',esc(t)+icon('arrow',16),'suggestion',t))+'</div>'+
 (autoForm?cmd('manualWatch','手动设置条件','text-btn'):'')+pastQueries();
 const useAI=onlineDefault();
 openDrawer(title,'<section id="chatArchive" hidden></section><div class="conversation" id="conversation"><div id="transcript"></div><section id="answer" aria-live="polite"><div class="ask-intro">'+welcome+'</div></section></div>'+
 '<div class="compose-wrap"><div class="current-scope" id="currentScope">'+scopeHtml()+'</div>'+
 '<form id="question" class="agent-form" data-search="'+(search?'yes':'no')+'"><div class="ask-field">'+
 '<textarea name="q" rows="1" maxlength="310" required autofocus aria-label="问题" placeholder="'+(search?'通知关键词':autoForm?'例如，帮我盯着创新港的志愿招募':'说说你想查什么，或想让我做什么')+'">'+esc(q)+'</textarea><button type="submit" class="sendit" aria-label="'+(search?'搜索':'发送')+'">'+(search?icon('search',18):messagePlane)+'</button></div>'+
 (search?'':'<div class="compose-tools"><label class="ai-toggle"><input type="checkbox" name="ai" '+(useAI?'checked':'')+(state.offline?' disabled':'')+'> '+(state.offline?'离线查找':'AI 联网查证')+'</label>'+
 (state.AI?'<select name="effort" aria-label="本次思考档位">'+thinkingOptions()+'</select>':'')+cmd('privacy','数据说明','subtle')+'</div>')+
 '</form><div id="askPrivacy" class="ask-privacy" '+(localStorage.campusPrivacy==='seen'||search?'hidden':'')+'>'+esc(aiPrivacy())+'</div></div>',search);
 fitText($('#question textarea'));
}
function fitText(input){if(input){input.style.height='auto';input.style.height=Math.min(input.scrollHeight+3,118)+'px'}}
document.addEventListener('input',e=>{if(e.target.matches('#question textarea'))fitText(e.target)});
document.addEventListener('keydown',e=>{if(e.target.matches('#question textarea')&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();e.target.form.requestSubmit()}});
nextActs.newChat=()=>askDialog('',false,'','',{});
nextActs.clearScope=()=>{session.source='';session.watch='';session.previous='';session.seen=[];session.topic='';session.item='';previousQ='';questionId='';$('#currentScope').innerHTML=''};
nextActs.privacy=()=>{const p=$('#askPrivacy');p.hidden=!p.hidden};
nextActs.requery=q=>{$('#question textarea').value=q;$('#question').requestSubmit()};
nextActs.prompt=q=>{const e=$('#question textarea');e.value=q;fitText(e);e.form.requestSubmit()};
nextActs.askSite=id=>{askDialog('查一下这个渠道的通知',false,'','',{source:id});$('#question').requestSubmit()};
nextActs.askDoc=id=>askDialog('',false,'',id,{});
nextActs.askWatch=id=>askDialog('',false,'watch','',{watch:id});
nextActs.askFilter=()=>{const q=$('#filter input[name=q]')?.value.trim()||catalog.q||(catalog.source?'查一下这个渠道的通知':catalog.subsection||catalog.section||'');askDialog(q,false,'','',{source:catalog.source||''});if(q)$('#question').requestSubmit()};
nextActs.manualWatch=()=>watchForm({q:$('#question')?.elements.q.value||'',sourceId:session.source||''});
function traceHTML(r){
 const d=r.result||{};
 const models=(d.thinking||[]).map(x=>(taskNames[x.scene]||x.scene)+' · '+(effortNames[x.effort]||'')+(x.mode==='cached'?' · 缓存':x.mode==='error'?' · 暂不可用':x.tokens?' · '+x.tokens+' 推理 token':''));
 return '<details class="trace"><summary>'+icon('sources',15)+' 查看查证过程 · '+(r.ms/1000).toFixed(1)+' 秒</summary>'+
 (d.model?'<p class="trace-model">'+esc(d.model)+' · '+(d.modelCalls||0)+' 次调用 · '+(d.cacheHits||0)+' 次缓存</p>':'')+
 list(models,t=>'<small class="thought-meter">'+esc(t)+'</small>')+
 list(r.events,x=>'<div class="trace-step"><small>'+(x.ms/1000).toFixed(1)+'s · '+esc(modes[x.mode]||x.mode||'执行记录')+'</small><b>'+esc(x.label||x.step)+'</b>'+(x.detail?'<p>'+esc(x.detail)+'</p>':'')+docLink(x.url,'核对页面')+'</div>')+
 (d.error?'<p>'+esc(d.error)+'</p>':'')+(d.gaps?.length?'<h4>未确认的条件</h4>'+list(d.gaps,t=>'<p>'+esc(t)+'</p>'):'')+
 (d.evidence?.length?'<h4>引用的段落</h4>'+list(d.evidence,x=>'<details class="point"><summary>'+esc(x.title)+'</summary><p>'+esc(x.quote)+'</p>'+docLink(x.url,'打开原文')+'</details>'):'')+'</details>'
}
function quickFields(values){
 return '<dl class="result-fields">'+list(values.filter(([,v])=>v),([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>')+'</dl>'
}
function evidence(x){
 return '<details class="card-proof"><summary>'+icon('file',14)+esc(x.source||'查看原文依据')+icon('down',13)+'</summary><div><small>'+esc([x.date?'发布于 '+x.date:'日期待核',x.mode==='live'?'实时回读':x.guide?'官网摘要':'收录快照',x.checked?dateStr(x.checked)+' 核对':'',x.validUntil?'有效至 '+x.validUntil:''].filter(Boolean).join(' · '))+'</small>'+
 factProof(x,x.relatedSources)+(x.reasonQuote?'<p class="exact">'+esc(x.reasonQuote)+'</p>':'')+list(x.quotes,t=>x.summaryQuotes?.includes(t)?'<p class="exact">'+esc(t)+'</p>':'<p>'+esc(t)+'</p>')+docLink(x.url,'打开官方原文')+'</div></details>'
}
function resultCard(x,i,count){
 const lv=x.level||'pending',id=x.id,flag=lv==='direct'?'mark':lv==='near'?'arrow':lv==='pending'?'clock':'file';
 const preview=lv==='pending'?x.needs?.slice(0,2).join('、'):x.requirements||(x.overview?'':x.subsection)||'';
 const body=quickFields([['要点',x.keyPoint===askResult?.headline?.replace(/。$/,'')?'':x.keyPoint],['适合谁',x.audience],['时间',x.when],['地点',x.where||x.placeNote],['报名',x.signup],['费用',x.fee],['要求',preview===x.requirements?'':x.requirements],...materialRows(x),['提交',x.upload],['匹配理由',lv==='pending'?'':x.why],['下一步',x.next]]);
 const item=id&&get(id);
 const starred=item?item.fav:x.fav;
 return '<article class="result-card '+lv+'" data-index="'+i+'"><div class="match-strip '+lv+'"><b>'+icon(flag,16)+esc(x.label)+'</b>'+(preview?'<span>'+esc(preview)+'</span>':'')+'</div>'+
 '<div class="result-core"><div class="result-title">'+(count>1?'<span class="index-num">'+(i+1)+'</span>':'')+'<h3>'+esc(x.title)+'</h3></div>'+body+factNotes(x)+
 '<div class="result-foot">'+evidence(x)+'<div class="result-tools">'+
 (id?cmd('openResult','详情','subtle',id)+saveButton({id,fav:starred},'result')+
 cmd('resultTrack',icon('watch',15)+(item?.active?'已追踪':'追踪'),'subtle',id):docLink(x.url,'查看原文'))+
 '</div></div></div></article>'
}
function verdict(d,inline=false,checking=false){
 const v=d.verdict||'暂无法判断',x=d.cards?.[0],level=d.level||'pending',action=d.reminder||'需要核对更多适用条件。';
 const why=x?.why&&x.why!==action?x.why:'';
 return '<section class="personal-verdict '+level+'"><div class="match-strip '+level+'"><b>'+icon(level==='direct'?'mark':level==='near'?'arrow':'clock',16)+esc(v)+'</b>'+(d.expired?'<span>已截止</span>':checking?'<span>初步判断 · 正在复核</span>':'')+(inline?ic('closeImpact','close','收起判断',inline):'')+'</div>'+
 '<div class="verdict-copy"><p>'+esc(action)+'</p>'+quickFields([['时间',x?.when],['理由',why],['适用',x?.audience],['要求',x?.requirements]])+(x?evidence(x):'')+'</div></section>'
}


function watchLabel(w){
 const f=w?.filters||{};
 return [...new Set([w?.sourceOnly?'':w?.sourceName,f.major,f.grade,...(f.facets||[]),w?.campus,w?.when,w?.conditions,f.maxTeam===2?'1 至 2 人':'',f.proof,f.hours?'志愿时长':'',f.season,f.companyGroup,f.period,f.freeTime,f.endBy?f.endBy+' 前结束':'',f.strict?'只看符合':'',w?.leadDays!=null?'提前 '+w.leadDays+' 天提醒':'',w?.autoStar?'自动收藏新增符合项':''].filter(Boolean))].join(' · ')
}
function askConditions(d){
 if(d.question||!d.canTrack)return '';
 const w=d.intent,sub=watchLabel(w),label=w.target?'这条原文':w.q||'本次条件';
 if(d.saved||d.existing)return '<div class="watch-receipt">'+cmd('watchItem',icon('watch',16)+'查看追踪','subtle',d.saved||d.existing)+cmd('edit','改条件','subtle',d.saved||d.existing)+'</div>';
 return '<section class="save-query"><div><strong>'+esc(label)+'</strong><small>'+esc(sub||'发布或变更时在站内提醒')+'</small></div><div class="save-tools">'+cmd('editIntent','改条件','subtle')+cmd('trackAnswer',icon('plus',15)+'开始追踪','primary')+'</div></section>'
}
function receipts(d){
 const lines=(d.actions||[]).filter(x=>x!==d.headline);
 return lines.length||d.undo||d.failed?.length?'<section class="receipts">'+list(lines,v=>'<p>'+icon('mark',15)+esc(v)+'</p>')+
 (d.failed?.length?list(d.failed,v=>'<small>'+esc(v.message)+'</small>')+cmd('retryAction','仅重试未完成的操作','text-btn',d.token):'')+
 (d.undo?cmd('undoAction','撤销本次操作','text-btn',d.undo):'')+'</section>':''
}
function clarifyHtml(d){
 return '<section class="clarification"><strong>'+esc(d.question)+'</strong>'+
 (d.chooseSource?'<div class="source-search"><label>搜索公开渠道<input type="search" placeholder="输入渠道名称或粘贴已登记的链接" id="sourceKeyword"></label><div id="sourceOptions">'+list(d.suggestions,x=>cmd('chooseSource',esc(x.name)+icon('right',14),'suggestion',x.id))+'</div></div>':
 '<div class="actions">'+list(d.suggestions,x=>cmd('provideInfo',esc(x.name),'filter',x.value))+'</div>')+'</section>'
}
function coverageLine(d,links=false){
 const c=d.coverage;if(!c)return '';
 const parts=[];
 if(c.more&&d.scopeTopic&&(c.materials||c.channels))parts.push('继续查「'+d.scopeTopic+'」');
 if(c.materials>1)parts.push(c.materials+' 份原文 · '+c.sources+' 个来源');
 if(c.materials===1)parts.push('仅查到 1 份可用原文');
 if(c.channels)parts.push('核对了 '+c.channels+' 个公开栏目');
 if(c.rechecked)parts.push('回读 '+c.rechecked+' 份官网原文');
 if(c.materials&&!c.rechecked&&!c.channels)parts.push('依据已收录材料');
 if(!parts.length)return '';
 const materials=links?(d.cards||[]).map((v,i)=>({v,i})).filter(({v})=>v.url&&(v.reasonQuote||v.quotes?.length||v.summaryQuotes?.length)):[];
 const cited=materials.filter(({v})=>d.summaryCites?.includes(v.url));
 const shown=cited.length?cited:materials.filter(({v})=>v.level!=='pending'&&v.level!=='low'&&(!isStrict||v.level==='direct')).slice(0,Math.min(5,c.materials||0));
 const checks=shown.length?'<div class="check-sources"><span>'+(cited.length?'核对依据':'查看原文')+'</span>'+list(shown,({v,i})=>cmd('showCitation',String(i+1),'cite-num',i,'title="'+esc(v.title)+'" aria-label="核对第 '+(i+1)+' 份原文，'+esc(v.title)+'"'))+'</div>':'';
 return '<div class="source-coverage">'+icon('sources',14)+'<span>'+esc(parts.join(' · '))+'</span>'+checks+'</div>'
}
function renderRun(area,r){
 const open=area.querySelector('.trace')?.open, e=r.events?.at(-1),d=r.result;
 const q=r.q||asked;
 const input=q?'<div class="question-line">'+esc(q)+'</div>':'';
 if(!r.done){
  if(r.assessment){
   if(!area.querySelector('.personal-verdict'))area.innerHTML=input+verdict(r.assessment,false,true)+traceHTML(r);
   return
  }
  const sample=r.preview||[];
  area.innerHTML=input+'<div class="runline spin">'+esc(e?.label||'正在读取你的需求')+'…</div>'+
   (r.candidates?.length?'<div class="preview-strip"><small>相关原文 · 正在核对时效和适用范围</small>'+list(r.candidates,v=>'<div class="candidate-row"><b>'+esc(v.title)+'</b><small>'+esc([v.when,v.summary].filter(Boolean).join(' · '))+'</small>'+docLink(v.url,'原文')+'</div>')+'</div>':sample.length?'<div class="preview-strip"><small>已收录的候选 · 正在核对条件</small>'+list(sample.slice(0,3),v=>'<p>'+esc(v)+'</p>')+'</div>':'')+traceHTML(r)
 }else if(!d){
  area.innerHTML=input+'<div class="hint">'+esc(r.error||'任务未完成')+'</div>'+traceHTML(r)+cmd('requery','再试一次','secondary',q);
 }else{
  remember(d.rows||[]);askResult=d;
  const all=d.cards||[], pending=all.filter(x=>x.level==='pending'),others=all.filter(x=>x.level!=='pending'&&(!isStrict||x.level==='direct'));
  const heading='<div class="result-lead"><h3>'+esc(d.headline||'暂未找到有效通知。')+'</h3>'+(all.some(x=>x.level==='near'||x.level==='pending')&&all.some(x=>x.level==='direct')?cmd('strictView',isStrict?'显示全部':'只看符合','mini-switch '+(isStrict?'on':'')):'')+'</div>';
  const show=x=>resultCard(x,all.indexOf(x),all.length);
  const notes=!all.length&&d.gaps?.length&&!d.question&&!d.verdict?'<p class="gap-summary">'+esc((d.gaps.find(x=>!/[0-9]{3}|网页|失败|重试|响应|重复|模型|不可用|缺口/.test(x))||'可调整条件，或保留追踪等待新通知。').slice(0,60))+'</p>':'';
  const results=list(others,show)+(!isStrict&&pending.length?'<details class="pending-fold" '+(!others.length&&(pending.length===1||d.placeQuery)?'open':'')+'><summary>'+icon('clock',15)+pending.length+' 项待核实'+icon('down',14)+'</summary>'+list(pending,show)+'</details>':'');
  const found=state.shared?'':list(d.newSources,(x,i)=>all.some(c=>c.url===x.url&&c.mode==='live'&&['direct','near'].includes(c.level))?
    '<div class="source-found">'+docLink(x.url,x.title||x.url)+cmd('adopt','跟踪此页','text-btn',i)+'</div>':'');
  const headingOrQuestion=d.question?clarifyHtml(d):d.verdict?verdict(d):heading+coverageLine(d,true);
  area.innerHTML=input+headingOrQuestion+receipts(d)+(!d.verdict?results:'')+notes+askConditions(d)+found+traceHTML(r);
 }
 if(open&&area.querySelector('.trace'))area.querySelector('.trace').open=true
}
document.addEventListener('input',e=>{
 if(e.target.id!=='sourceKeyword')return;
 const q=e.target.value.trim().toLowerCase();
 const choices=(state.channels||[]).filter(x=>x.name.toLowerCase().includes(q)||x.url?.toLowerCase()===q).slice(0,12);
 $('#sourceOptions').innerHTML=list(choices,x=>cmd('chooseSource',esc(x.name)+icon('right',14),'suggestion',x.id))||'<p class="muted">暂未找到已登记的公开栏目，换个名称试试。</p>'
});
nextActs.chooseSource=id=>{
 session.source=id;session.previous='';session.topic='';session.seen=[];previousQ='';
 $('#currentScope').innerHTML=scopeHtml();
 nextActs.prompt(asked)
};
nextActs.provideInfo=value=>{previousQ=asked;nextActs.prompt(value)};
nextActs.strictView=()=>{clearCitation();isStrict=!isStrict;renderRun($('#answer'),lastRun)};
async function pollRun(input,active,paint,record,detached){
 const u=uid,{run}=await api('agent',input);
 if(u===uid&&record)record({run,done:false});
 for(;;){
  if(!active()||u!==uid){if(detached&&u===uid)void detached(run);return}
  const r=await api('progress',{run});
  if(!active()||u!==uid){if(detached&&u===uid)void detached(run);return}
  r.q=input.q;paint(r);
  if(r.done)return r;
  await new Promise(resolve=>setTimeout(resolve,r.ms>25000?1000:530))
 }
}
forms.question=async(f,a)=>{
 const area=$('#answer'),q=a.q.trim(),pane=$('#conversation');if(!q||session.busy)return;
 const scope=session;clearCitation();
 if(f.dataset.search!=='yes')resumeId=scope.thread;
 if(scope.deleted){scope.thread=transcripts.newId();scope.deleted=false;scope.previous='';scope.seen=[];scope.topic='';previousQ=''}
 if(f.dataset.search!=='yes')transcripts.paint(scope);
 const live=()=>area.isConnected&&drawer.open&&session===scope;
 area.innerHTML='<div class="question-line">'+esc(q)+'</div><p class="runline spin">正在查找…</p>';asked=q;scrollToTurn();
 if(f.dataset.search==='yes'){
   const d=await api('catalog',{q,source:session.source||''});if(!live())return;remember(d.rows);
   area.innerHTML='<div class="result-lead"><h3>找到 '+d.total+' 条通知</h3>'+cmd('deepAsk','用 AI 查证','secondary',q)+'</div>'+list(d.rows,a=>row(a));return
 }
 if(!state.offline)localStorage.campusOnline=a.ai?'yes':'no';
 localStorage.campusPrivacy='seen';$('#askPrivacy').hidden=true;
 const input={q,online:!!a.ai,id:questionId,sourceId:scope.source||'',watchId:scope.watch||'',context:previousQ,previous:scope.previous,seenKeys:scope.seen||[],topic:scope.topic||'',effort:a.effort||'auto',kind:scope.kind==='impact'?'impact':''};
 scope.busy=true;isStrict=false;
 f.elements.q.value='';f.elements.q.placeholder='可以继续补条件、收藏或设置提醒';fitText(f.elements.q);
 try{
   const r=await pollRun(input,live,r=>{
     lastRun=r;renderRun(area,r)
   },pending=>transcripts.save(pending,scope,q,{context:input.context||q}),run=>transcripts.finishInBackground(scope,run,q));
   if(!r||!live())return;
   if(r.error){transcripts.save(r,scope,q);f.elements.q.value=q;fitText(f.elements.q);return}
   const d=r.result;
   scope.previous=d.token||'';
   scope.seen=d.seenKeys||[];scope.topic=d.scopeTopic||'';
   if(d.question)previousQ=[previousQ,q].filter(Boolean).join(' ').slice(-360);
   else previousQ=/其他不变|也接受|那么|那我|收藏第|改为|帮我盯着它/.test(q)?(previousQ+' '+q).slice(-360):q;
   if(d.followContext)previousQ=d.followContext;
   transcripts.save(r,scope,q,{context:previousQ});
   scope.kind='';
   if(d.calendarId){const a=await api('detail',{id:d.calendarId});if(live()&&a.revKey===d.calendarRev&&a.nextSlot?.date&&a.validity==='active')calendarFile(a);else if(live())toast('时间或原文有更新，请重新核对后再导出')}
   if(d.actions?.length||d.saved||d.undo||/已撤销/.test(d.headline)){
      await sync();if(!live())return;
      for(const x of d.rows||[])if(state.data[x.id])Object.assign(x,state.data[x.id]);
      renderRun(area,r);
   }
 }catch(e){if(live()){f.elements.q.value=q;fitText(f.elements.q);area.innerHTML='<p class="warn">'+esc(err(e))+'</p>'+cmd('requery','再试一次','secondary',q)}}
 finally{scope.busy=false}
};
nextActs.deepAsk=q=>{askDialog(q,false,'','',{source:session.source||''});$('#question').requestSubmit()};
nextActs.followup=()=>$('#question textarea')?.focus();
nextActs.adopt=async i=>{const s=askResult.newSources[i];await api('adopt',{run:lastRun.run,url:s.url});await sync();toast('已加入来源，每 12 小时检查此页')};
nextActs.trackAnswer=async()=>{
 const r=lastRun,area=$('#answer'),d=r.result,scope=session,context=previousQ;
 if(!d.canTrack||d.question||d.saved||d.existing)return;
 const res=await api('watch',d.intent);d.saved=res.id;
 d.actions=[...(d.actions||[]),'已开始追踪 · '+d.intent.q];
 transcripts.save(r,scope,r.q||asked,{context});
 await sync();
 if(area.isConnected&&lastRun===r)renderRun(area,r)
};
nextActs.editIntent=()=>watchForm(askResult.intent);
nextActs.undoAction=async token=>{
 const r=lastRun,area=$('#answer'),scope=session,context=previousQ,d=await api('undoPlan',{token});
 if(!d.ok)return;
 r.result.actions=['已撤销本次新增操作，之前的记录已保留'];r.result.saved='';r.result.undo='';r.result.failed=[];
 transcripts.save(r,scope,r.q||asked,{context});
 await sync();
 if(area.isConnected&&r===lastRun){for(const x of r.result.rows||[]){x.fav=state.profile.star.includes(x.id);x.active=!!state.data[x.id]?.active}renderRun(area,r)}
};
nextActs.retryAction=async token=>{
 const d=await api('retryPlan',{token}),r=lastRun;
 r.result.failed=d.failed;r.result.token=d.token;
 r.result.actions=[...(r.result.actions||[]),...(d.actions||[])];
 if(d.undo)r.result.undo=d.undo;
 if(d.saved)r.result.saved=d.saved;
 await sync();if($('#answer'))renderRun($('#answer'),r)
};
nextActs.openResult=id=>detail(id);
nextActs.resultStar=async id=>{
 const el=$('#answer'),r=lastRun,opened=$('.pending-fold',el)?.open;
 const selected=!get(id)?.fav;
 await api('star',{id,selected});await sync();
 if(entries[id])entries[id].fav=state.data[id]?.fav??selected;
  afterSave(id,state.data[id]?.fav??selected);
 if(!el.isConnected||lastRun!==r)return;
 for(const x of r.result.rows||[])if(x.id===id)x.fav=state.data[id]?.fav??selected;
 renderRun(el,r);
 if(opened&&$('.pending-fold',el))$('.pending-fold',el).open=true
};
nextActs.resultTrack=async id=>{
 const a=get(id),r=lastRun,el=$('#answer');
 if(a.active)return nextActs.openWatch(id);
 await api('watch',{q:a.topic||a.title.slice(0,45),target:id});await sync();
 if(!el.isConnected||lastRun!==r)return;
 for(const x of r.result.rows||[])if(x.id===id)x.active=true;
 renderRun(el,r)
};
nextActs.impact=async id=>{
 const area=!modal.open&&!drawer.open&&document.querySelector('[data-impact="'+CSS.escape(id)+'"]');
 const q='这条通知与我有关吗？结合我的情况给我一句下一步提醒。';
 if(!area){askDialog(q,false,'impact',id,{});$('#question').requestSubmit();return}
 if(area.innerHTML){area.innerHTML='';delete impactKeys[id];return}
 const tag=impactKeys[id]={},live=()=>area.isConnected&&impactKeys[id]===tag;
 area.innerHTML='<div class="runline spin">正在核对适用条件…</div>';
 try{
   await pollRun({q,id,kind:'impact',online:onlineDefault()},live,r=>{
     if(!r.done&&r.assessment){if(!area.querySelector('.personal-verdict'))area.innerHTML=verdict(r.assessment,id,true)}
     else if(!r.done)area.innerHTML='<div class="runline spin">'+esc(r.events.at(-1)?.label||'正在核对适用条件')+'…</div>';
     else area.innerHTML=(r.result?verdict(r.result,id):'<p class="warn">'+esc(r.error)+'</p>')+traceHTML(r)
   })
 }catch(e){if(live())area.innerHTML='<p class="warn">'+esc(err(e))+'</p>'}
};
nextActs.closeImpact=id=>{delete impactKeys[id];const e=document.querySelector('[data-impact="'+CSS.escape(id)+'"]');if(e)e.innerHTML=''};


const sections={
 '竞赛与科研':['学科竞赛','创新创业','科研项目'],
 '实践与志愿':['社会实践','志愿招募','公益服务','集体活动证明'],
 '实习与就业':['实习岗位','校园招聘','宣讲会'],
 '教务与升学':['考试与成绩','选课与教学','学籍学位','升学推免','国际交流','教学事务'],
 '奖助与评优':['奖学金','困难资助','评优评先'],
 '讲座与文体':['讲座论坛','运动健身','社团文化','文体活动'],
 '校园生活':['水电网络','宿舍餐饮','交通出行','图书馆与场馆','校园卡','办事与服务','安全与后勤','其他校务'],
 '全校关注':[]
};
function filterBar(){
 const group=catalog.section||'',sub=catalog.subsection||'',children=sections[group]||[];
 return '<div class="discover-lead"><b>通知库</b>'+cmd('smart',icon('ai',17)+'AI 精选'+icon('right',15),'smart-entry')+'</div><form id="filter"><div class="search-input">'+icon('search')+'<input name="q" aria-label="搜索全部通知" value="'+esc(catalog.q)+'" placeholder="搜索教务、校务、活动或关键词"><button class="primary" type="submit">搜索</button></div>'+
 '<div class="filters category-tabs">'+list(['',...Object.keys(sections)],k=>cmd('section',k||'全部',group===k?'filter on':'filter',k))+'</div>'+
 (children.length?'<div class="filters sub-tabs">'+list(['',...children],k=>cmd('subsection',k||'全部细分',sub===k?'filter on':'filter',k))+'</div>':'')+
 '<div class="filter-bottom"><label><input type="checkbox" name="open" '+(catalog.open?'checked':'')+'> 报名中</label><label><input type="checkbox" name="body" '+(catalog.body?'checked':'')+'> 有正文</label><label><input type="checkbox" name="history" '+(catalog.history?'checked':'')+'> 历史回看</label>'+
 '<select name="order" aria-label="排序"><option value="">综合排序</option><option value="deadline" '+(catalog.order?'selected':'')+'>截止时间</option></select>'+
 (group==='实践与志愿'?'<select name="proof" aria-label="活动证明"><option value="">全部证明状态</option>'+opt(['提供集体活动证明','可提供集体活动证明','有条件提供集体活动证明','仅说明志愿时长','证明未说明'],catalog.proof)+'</select>':'')+
 (group==='实习与就业'?'<select name="companyGroup" aria-label="企业分组"><option value="">全部企业分组</option>'+opt([...groupNames,'未分组'],catalog.companyGroup)+'</select>'+cmd('nav','自定义分组','text-btn','profile'):'')+
 (catalog.source?cmd('removeSource',esc(state.sites[catalog.source])+icon('close',13),'filter on'):'')+
 cmd('askFilter',icon('ai',16)+(catalog.source?'问这个渠道':'交给 AI 查'),'text-btn')+'</div></form>'+
 (catalog.history?'<p class="shelf-tip">已确认结束的事项保留七天。没有可靠截止时间的旧材料只供核对，不用于当前查证。</p>':'')
}
nextActs.section=id=>{catalog.section=id;catalog.subsection='';catalog.cat='';catalog.proof='';catalog.companyGroup='';catalog.offset=0;catalog.q=$('#filter input[name=q]').value;explore()};
nextActs.subsection=id=>{catalog.subsection=id;filterCatalog()};
function watchStatus(w){
 const status=[w.checked?'最近成功 '+dateStr(w.checked):'',w.due&&!w.paused?'下次检查 '+dateStr(w.due):'',w.failures?w.failures+' 个来源未读到':''].filter(Boolean);
 return '<div class="watch-status"><small>'+esc(status.join(' · ')||(w.paused?'已暂停检查':'等待有可核对的公开来源'))+'</small>'+cmd('askWatch',icon('ai',14)+'用一句话调整','text-btn',w.id)+'</div>'
}
function watchOptions(w){
 const f=w.filters||{};
 return '<div class="formpair">'+(!w.target?'<label>指定渠道<select name="sourceId"><option value="">全部可用来源</option>'+list(state.channels,s=>'<option value="'+esc(s.id)+'" '+(s.id===w.sourceId?'selected':'')+'>'+esc(s.name)+'</option>')+'</select></label>':'')+
 txtField('站内提醒 · 提前天数','leadDays',w.leadDays??'','默认 7、3、1 天','type="number" min="0" max="30"')+'</div>'+
 (!w.target?'<div class="formpair">'+txtField('竞赛方向','major',f.major||'','不限')+'<label>实践证明<select name="proof"><option value="">不限</option>'+opt(['集体活动证明','活动证明'],f.proof)+'</select></label></div>'+
 '<label class="check"><input name="autoStar" type="checkbox" '+(w.autoStar?'checked':'')+'>以后新增且确认符合的也自动收藏</label>':'')
}
function enhancedDetail(a){
 const expired=a.validity==='expired';
 const saved=a.saved;
 return (a.replacedBy?'<div class="shelf-tip">已发布新通知'+cmd('detail','查看最新要求','text-btn',a.replacedBy)+'</div>':a.validity==='stale'?'<p class="historic-label">较早发布，未确认仍然有效。请核对原文或向主办方确认。</p>':expired?'<p class="historic-label">历史记录 · 当前阶段已结束，仅供核对。</p>':'')+
 (a.priorUrl?'<div class="shelf-tip">'+esc(a.amendment)+' · '+docLink(a.priorUrl,'核对变更前通知')+'</div>':'')+
 (saved?'<div class="shelf-tip">'+icon('saved',16)+'<span>已留存 '+esc(dateStr(saved.savedAt))+' 的'+(a.hasBody?'原文快照':'标题和链接，未取得正文')+'。</span></div>':'')+
 (saved?.body&&!a.archived?'<details class="point"><summary>对照收藏时的原文</summary><p class="text">'+esc(saved.body)+'</p>'+docLink(saved.url,'原链接')+'</details>':'')+
 (a.proof?'<p class="shelf-tip">'+esc(a.proof)+' · 活动认定以所属单位的要求为准</p>':'')+
 (a.checklist?.length?'<form id="todoList" class="records-panel"><b>材料清单</b><small> · 按原文提及的材料核对</small>'+list(a.checklist,x=>'<label class="todo-item"><input name="item" type="checkbox" value="'+esc(x)+'" '+(a.checked.includes(x)?'checked':'')+'>'+esc(x)+'</label>')+'<input type="hidden" name="id" value="'+esc(a.id)+'">'+submit('保存准备进度')+'</form>':'')+
 ((a.files?.length||a.saved?.attachments?.length)?attachmentPanel(a):'')
}
function attachmentPanel(a){
 const items=[...(a.attachmentText||[]),...(a.saved?.attachments||[])].filter((x,i,all)=>all.findIndex(z=>z.url===x.url)===i);
 return '<section class="records-panel"><b>附件核对</b>'+list(items,x=>'<details class="point"><summary>'+esc(x.name)+'</summary><p class="text">'+esc(x.txt)+'</p>'+docLink(x.url,'原附件')+'</details>')+
 list(a.files.filter(f=>!items.some(x=>x.url===f.url)),f=>'<div class="read-attachment"><small>'+esc(f.title||'附件')+' · 暂无正文快照</small>'+(!a.archived&&!a.owner&&!['expired','stale'].includes(a.validity)&&!state.offline?cmd('readAttachment','读取附件','text-btn',a.id+':'+a.files.indexOf(f)):'')+'</div>')+'</section>'
}
nextActs.readAttachment=async ref=>{const [id,index]=ref.split(':');await api('attachment',{id,index:Number(index)});await detail(id)};
forms.todoList=async(f,a,data)=>{await api('checklist',{id:a.id,checked:data.getAll('item')});toast('准备进度已保存');const b=$('button',f);b.textContent='已保存';setTimeout(()=>b.textContent='保存准备进度',1600)};
