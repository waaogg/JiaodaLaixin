'use strict';
const $ = (s,root=document)=>root.querySelector(s);
const main=$('#view'), modal=$('#overlay');
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const field=(obj,k,def='')=>obj?.[k]??def;
const docLink=(url,label)=>/^https?:\/\//i.test(url||'')?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+icon('link',14)+'</a>':'';
const cmd=(a,t,cl='',id='',attr='')=>'<button type="button" class="'+cl+'" data-act="'+a+'" data-id="'+esc(id)+'" '+attr+'>'+t+'</button>';
const ic=(a,i,name,id='',cl='')=>cmd(a,icon(i),'ico '+cl,id,'aria-label="'+name+'" title="'+name+'"');
const list=(xs,fn)=>(xs||[]).map(fn).join('');
const blank=(head,desc,extra='')=>'<div class="empty">'+icon('inbox',32)+'<h3>'+head+'</h3><p>'+desc+'</p>'+extra+'</div>';
const chip=(s,cl='')=>'<span class="chip '+cl+'">'+esc(s)+'</span>';
const heading=(name,other='',i='')=>'<div class="section-title"><h2>'+(i?icon(i,20):'')+name+'</h2>'+other+'</div>';
const opt=(xs,current)=>list(xs,x=>'<option '+(x===current?'selected':'')+' value="'+esc(x)+'">'+esc(x||'暂不确定')+'</option>');
const M=d=>Number(d?.slice(5,7)), D=d=>Number(d?.slice(8,10)), md=d=>d?M(d)+'月'+D(d)+'日':'待核实';
const dateStr=t=>t?t.slice(5,16).replace('T',' '):'尚未检查';
const datetime=d=>d?new Date(d+'T12:00:00+08:00'):new Date();
const dayAfter=(d,x)=>new Date(+datetime(d)+x*86400000).toISOString().slice(0,10);
const clockText=s=>s?.clock==='24:00'?'24:00（即'+md(dayAfter(s.date,1))+' 00:00）':s?.clock||'';
const week=d=>'日一二三四五六'[new Date(+datetime(d)).getUTCDay()];
const tagFor=(a)=>
 ({'竞赛':['cup','gold'],'保研':['cap','violet'],'考研':['book','blue'],'奖助':['cap','teal'],'实习':['bag','teal'],'教务':['book','blue'],'交流':['compass','violet'],'讲座':['file','blue']})[a.category]||['bell','gold'];
const tile=a=>{let [i,cl]=tagFor(a);return '<span class="tile '+cl+'">'+icon(i,24)+'</span>'};
let uid=['lin','yu','me'].includes(localStorage.radarUser)?localStorage.radarUser:'me', state, entries={}, view='today', category='', mode='全部', selection='', profileTab='profile', activeDay='', slide=0;
let catalog={q:'',cat:'',offset:0}, sources=[], sourcesState, sourceFilters={}, dialogSeq=0, loading=0, flashTimer,weekOffset=0,lastJobs='';
let inboxTab='全部',asked='', askResult, watchTab='', pageSerial=0, lastScroll=0;
const titles={today:'我的日报',explore:'发现通知',watch:'我的追踪',messages:'消息中心',saved:'我的收藏',sources:'信息源',profile:'个人偏好'};
const navIcons={today:'today',explore:'compass',watch:'watch',messages:'msg',saved:'saved',sources:'sources',profile:'tune'};
const get=id=>entries[id]||state.data[id];
const slideIn=(el,content)=>{el.innerHTML=content};
const err=x=>x instanceof Error?x.message:String(x);
function toast(s){const el=$('#toast');el.textContent=s;el.classList.add('show');clearTimeout(flashTimer);flashTimer=setTimeout(()=>el.classList.remove('show'),3300)}
async function api(path,body={},actor=uid){
 let r;
 try{r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Campus':'1'},body:JSON.stringify({...body,uid:actor}),signal:AbortSignal.timeout(65000)})}
 catch{throw Error('暂时无法连接，请检查网络或稍后重试')}
 const d=await r.json();if(!r.ok)throw Error(d.error||'读取失败');return d
}
function remember(rows){for(const x of rows)entries[x.id]=x}
function close(){dialogSeq++;modal.close();document.body.classList.remove('locked')}
function dialog(title,html,cls=''){
 dialogSeq++;modal.className=cls;modal.innerHTML='<section class="modal-shell"><div class="d-head"><h2 id="dialog-title">'+esc(title)+'</h2>'+ic('close','close','关闭')+'</div><div class="d-body">'+html+'</div></section>';
 if(!modal.open){modal.showModal();document.body.classList.add('locked')}
 $('.d-body',modal).scrollTop=0;
 setTimeout(()=>{const el=$('[autofocus]',modal);if(el&&modal.open)el.focus()},15)
}
function go(next,params={}){
 close();if(!titles[next])return;
 if(drawer.open&&compactChat.matches)closeDrawer(false);
 clearCitation();
 if(next==='explore')catalog={q:'',cat:'',offset:0,...params};
 if(next==='profile')profileTab=params.tab||'profile';
 if(next==='sources')sourceFilters=params;
 if(next==='messages')inboxTab='全部';
 view=next;history.replaceState(null,'','#'+next);window.scrollTo(0,0);render()
}
async function sync(paint=true){
 const id=++loading,u=uid,s=await api('dashboard');
 if(id!==loading||u!==uid)return;
 state=s;entries={...entries,...s.data};if(paint)render()
}
async function change(op,args={},message=''){
 await api(op,args);await sync();if(message)toast(message)
}
function render(){
 if(!state)return;
 if(campusWelcome.required()){campusWelcome.open();return}
 document.body.classList.remove('onboarding');
 let serial=++pageSerial;shell();
 if(view==='today')home();
 if(view==='explore'||view==='saved')explore();
 if(view==='messages')messages();
 if(view==='watch')watchView();
 if(view==='sources')sourceView(serial).catch(e=>toast(err(e)));
 if(view==='profile')profileView()
}
function saveButton(a,where='story'){
 const saved=!!a.fav, label=saved?'已收藏，点击取消收藏':'收藏';
 const cls=({story:'au-save bookmark-inline',list:'ico bookmark',detail:'secondary',result:'subtle'})[where];
 const words=where==='detail'||where==='result'||(where==='story'&&saved);
 return cmd(where==='result'?'resultStar':'star',icon('saved',where==='story'||where==='list'?18:16,saved?'currentColor':'none')+(words?'<span>'+(saved?'已收藏':'收藏')+'</span>':''),cls+' save-control '+(saved?'fav':''),a.id,'data-placement="'+where+'" aria-label="'+label+'" title="'+label+'" aria-pressed="'+saved+'"')
}
function updateSavedButtons(id,value){
 for(const el of document.querySelectorAll('.save-control'))if(el.dataset.id===id)el.outerHTML=saveButton({id,fav:value},el.dataset.placement)
}
function fmt(a){
 let n=a.nextSlot; if(!n?.date)return a.status;
 let day=n.date;
 if(n.kind==='event'&&a.occurs&&a.eventEnd&&a.occurs<a.eventEnd)return md(a.occurs)+' 至 '+md(a.eventEnd)+' '+n.label;
 const clock=n.clock?' '+clockText(n):'';
 return md(day)+clock+(n.before?' 前':'')+(n.kind==='event'?' '+n.label:' '+n.label+'截止')
}
const srcName=a=>a.owner?'手动补充':state.sites[a.sites?.[0]]||'往届原文';
function subject(a){return (a.short||a.title||'').replace(/报名工作$/,'').replace(/^(关于|通知公告)/,'').slice(0,90)}
function brief(a){return a.impact||a.aiReason||''}
function row(a,rich=false){
 if(!a)return '';
 let soon=a.remain!==null&&a.remain<=7&&!['expired','stale'].includes(a.validity);
 return '<article class="notice '+(rich?'rich':'')+'">'+
 cmd('detail',coverTiny(a)+'<span class="rowtext"><span class="line1"><span class="tag '+tagFor(a)[1]+'">'+esc(a.subsection||a.category)+'</span><span class="source">'+esc(srcName(a))+'</span>'+(a.sites.length>1?'<span class="src-count">'+a.sites.length+' 个来源</span>':'')+'</span><strong>'+esc(subject(a))+'</strong>'+
 (a.suit?.label?'<span class="row-match '+esc(a.suit.tone)+'">'+esc([a.suit.label,a.suit.reason].filter(Boolean).join(' · '))+'</span>':'')+
 (rich&&brief(a)?'<span class="desc">'+esc(brief(a))+'</span>':'')+
 '<span class="line3"><span class="due '+(soon?'soon':'')+'">'+icon(a.deadline?'clock':'file',14)+esc(fmt(a))+'</span>'+
 (rich&&a.reasons?.length?'<span class="reason">'+icon('ai',13)+esc(a.reasons[a.reasons.length-1])+'</span>':a.date?'<span>'+a.date+'</span>':'')+(a.active?chip('追踪中','teal'):'')+(a.done?chip('已报名','teal'):'')+'</span></span>','rowbtn',a.id)+
 saveButton(a,'list')+'</article>'
}
function smartPanel(){
 const p=state.profile;
 const basic=[p.identity,p.grade,p.campus,p.major].filter(Boolean).join(' · ');
 const prefs=[['基本情况',basic],['关注内容',(p.topics||[]).join('、')],['发展方向',p.goals.join('、')],['兴趣',p.interests]].filter(v=>v[1]);
 dialog('AI 精选','<div class="info-top">'+icon('ai',20)+'<strong>从当前通知中精选最多三条</strong></div><div class="hint">'+(prefs.map(([k,v])=>k+'　'+esc(v)).join('<br>')||'暂未设置偏好，将优先看近期的重要通知。')+'</div>'+
 '<p class="muted">仅发送上述偏好与候选公开机会，不发送昵称、学院、手动补充或私人消息。相同输入可复用已有解读。</p><div id="smartChoices">'+cmd('getSmart','生成我的精选','primary')+'</div>')
}
async function smartLoad(){
 const area=$('#smartChoices');area.innerHTML='<div class="empty spin">正在比较你可能感兴趣的机会…</div>';
 try{
 const d=await api('recommend');
 if(!area.isConnected)return;
 remember(d.items.map(x=>x.article));
 area.innerHTML='<div class="info-top">'+icon('ai',16)+'<small>'+esc(d.model)+(d.cached?' · 已保存的分析':' · 本次分析')+'</small></div>'+
 list(d.items,x=>'<div class="smartitem">'+row(x.article)+'<p>'+esc(x.reason)+'</p></div>')
 }catch(e){area.innerHTML='<p class="hint">'+esc(err(e))+'</p>'+cmd('getSmart','再试一次','secondary')}
}
function calendarFile(a){
 const slot=a.nextSlot;
 const ymd=d=>d.replaceAll('-','');
 const timed=!!slot.clock;

 let start="DTSTART;VALUE=DATE:"+ymd(slot.date),end='DTEND;VALUE=DATE:'+ymd(dayAfter(slot.date,1));
 if(timed){
 const ts=Date.parse((slot.clock==='24:00'?dayAfter(slot.date,1)+'T00:00':slot.date+'T'+slot.clock)+':00+08:00');
 const tz=t=>new Date(t).toISOString().replaceAll('-','').replaceAll(':','').slice(0,15)+'Z';
 start='DTSTART:'+tz(ts-1800000);end='DTEND:'+tz(ts)
 }
 const protect=t=>t.replaceAll('\\','\\\\').replaceAll(',','\\,').replaceAll(';','\\;').replace(/[\r\n]+/g,' ');
 const data=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//CampusRadar//XJTU//ZH','BEGIN:VEVENT','UID:'+a.id+'-'+slot.kind+'@campusradar.local','DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').slice(0,15)+'Z',start,end,
 'SUMMARY:'+protect(subject(a)+' · '+fmt(a)),'DESCRIPTION:'+protect(slot.evidence+' '+(a.url||'')),'BEGIN:VALARM','TRIGGER:-P1D','ACTION:DISPLAY','DESCRIPTION:请提前核实并办理','END:VALARM','END:VEVENT','END:VCALENDAR',''].join('\r\n');
 let file=document.createElement('a');file.href=URL.createObjectURL(new Blob([data],{type:'text/calendar;charset=utf-8'}));file.download=a.topic+'.ics';file.click();setTimeout(()=>URL.revokeObjectURL(file.href),3000);
 toast(timed?'已导出截止前 30 分钟的日历事项':'已按原文日期导出全天提醒，请提前办理')
}

function fullCalendar(){
 let events=state.calendar.map(get).sort((a,b)=>a.deadline.localeCompare(b.deadline));
 dialog('全部日程','<p class="hint">包含个人追踪和推荐机会。日期以官方通知为准。</p>'+list(events,a=>row(a))||'暂无日程')
}

function aiPoints(result){
 return '<div class="info-top">'+icon('ai',17)+'<b>AI 解读</b><small>'+esc(result.model)+'</small></div>'+
 list(result.points,p=>'<details class="point"><summary>'+esc(p.label)+'</summary><p>'+esc(p.quote)+'</p></details>')+
 '<small class="muted">模型选择证据段落，展开查看原句。'+(result.cached||result.at?'模型缓存':'本次实时解读')+(result.at?' · '+dateStr(result.at):'')+'</small>'
}

async function detail(id){
 const n=++dialogSeq,a=await api('detail',{id});if(n!==dialogSeq)return;
 entries[id]=a;
 const theme=coverOf(a),ink=detailInk(a);
 let docs=[{url:a.url,title:a.title,body:a.body},...a.others];
 let info='<div class="line1">'+chip(a.category,tagFor(a)[1])+chip(a.status,a.status==='已截止'?'':'gold')+'<span>'+esc(a.date||'发布时间未标明')+'</span></div>'+coverHeader(a)+(theme?'':'<h2 class="doc-title">'+esc(a.title)+'</h2>')+
 detailControls(a)+detailFacts(a)+personalDetails(a)+(a.conflict?'<p class="warn">同一事项有不同时间，已暂停提醒。请逐一核对原文。</p>':'')+
 (a.done?'<p class="success">已记录报名，停止催报名。'+(a.nextSlot?.kind==='submit'?'请继续准备作品或材料。':'')+'</p>':'')+
 (a.gaps.length?'<div class="noticebox"><b>你还需要确认</b>'+list(a.gaps,t=>'<p>'+esc(t)+'</p>')+'</div>':'')+
 (a.hasBody?'':cmd('loadMore',icon('reload',16)+'尝试读取正文','secondary',a.id))+'<h3>时间与行动</h3>'+(list(a.slots,s=>'<details class="point deadline '+(s.status==='已截止'?'past':'')+'"><summary><span><b>'+esc(s.date.replaceAll('-','.')+' '+clockText(s)+(s.before?'前':''))+'</b> '+esc(s.label)+' '+chip(s.status)+'<small>'+esc(s.track)+'</small></span></summary><p>'+esc(s.evidence)+'</p></details>')||
 (a.occurs?'<p>'+esc(a.occurs+' · '+(a.impact||'核对当日安排'))+'</p>':a.must?'<p class="muted">请按原文中的时段和适用范围执行。</p>':'<p class="muted">暂未读到明确的办理期限，请核对原文。</p>'))+
 (a.how?'<h3>办理方式</h3><p>'+esc(a.how)+'</p>':'')+
 (a.conditions.length?'<details class="point"><summary>资格与条件原文</summary>'+list(a.conditions,l=>'<p>'+esc(l)+'</p>')+'</details>':'')+
 (!a.owner&&a.body&&!['expired','stale'].includes(a.validity)?'<div id="ai-section">'+(a.analysis?aiPoints(a.analysis):cmd('explain',icon('ai',17)+'AI 提取关键条款','ai-btn',a.id)+'<small>仅分析公开通知，使用 DeepSeek V4.1 Flash</small>')+'</div>':'')+
 enhancedDetail(a)+'<h3>信息来源</h3>'+list(a.refs,r=>'<div class="ref">'+docLink(r.url,state.sites[r.site]||'原文')+docLink(r.page,'所在栏目')+'</div>')+
 (!a.refs.length?(a.owner?'本档案手动补充':docLink(a.url,'查看往届原文')):'')+
 '<p class="muted">最近读取于 '+esc(a.seen?.slice(0,16).replace('T',' '))+'</p>';
 let evidence='<div class="original-head"><h3>原文对照</h3>'+docLink(a.url,'打开原文')+'</div>'+
 list(docs,(d,i)=>'<details class="original" '+(i===0?'open':'')+'><summary>'+esc(i?'相关原文 · '+d.title:srcName(a))+'</summary>'+(i?docLink(d.url,'查看来源'):'')+
 (i===0&&theme?'<p class="cf-original">'+esc(d.title)+'</p>':'')+'<div class="text">'+(d.body?list(d.body.split('\n'),l=>'<p class="'+(a.slots.some(s=>l.includes(s.evidence))?'highlight':'')+'">'+esc(l)+'</p>'):'仅获取了标题，正文可能为附件、图片或受限内容。请前往来源确认。')+'</div></details>')+
 (a.files.length?'<h3>附件</h3>'+list(a.files,f=>'<p>'+docLink(f.url,f.title||'打开附件')+'</p>'):'')+
 (a.versions.length>1?'<h3>历史版本</h3>'+list(a.versions.slice(1),v=>'<details class="point"><summary>'+dateStr(v.ts)+' · '+esc(v.title)+'</summary><p class="text">'+esc(v.body)+'</p></details>'):'');
 dialog('通知详情','<div class="detail-grid nf-themed" style="'+wsCover(ink)+'"><div class="facts">'+detailWatermark(ink)+info+'</div><div class="proof">'+evidence+'</div></div>','detail')
}
function expResult(d){
 const rows=d.rows;remember(rows);
 return '<div class="list-head"><span>'+d.total+' 条'+(d.total?' · 第 '+(Math.floor(catalog.offset/24)+1)+' 页':'')+'</span>'+
 '<div class="side-buttons">'+(catalog.offset?cmd('prevList',icon('left',14)+'上一页','subtle'):'')+(catalog.offset+24<d.total?cmd('nextList','下一页'+icon('right',14),'subtle'):'')+'</div></div>'+
 (list(rows,a=>row(a))||blank(view==='saved'?'还没有收藏':'暂时没有匹配的通知',view==='saved'?'点通知右上角的书签，就能留在这里。':'换个关键词，或者把它设为追踪目标。',view==='saved'?cmd('nav','发现通知','secondary','explore'):cmd('add','添加追踪','secondary',catalog.q)))+
 (catalog.offset+24<d.total?cmd('nextList','下一页'+icon('right',16),'footlink'):'')
}
function explore(){
 const save=view==='saved';if(save)catalog={fav:true,offset:catalog.fav?catalog.offset:0};
 main.innerHTML='<section class="panel listing">'+(save?'<div class="shelf-tip">'+icon('saved',17)+'<span>保留收藏时的原文快照。过期内容只供回看，不会作为当前的 AI 依据。</span></div>':filterBar())+'<div id="results">正在筛选…</div></section>';
 if(!save)$('#filter').onchange=e=>{if(e.target.name!=='q')filterCatalog()};
 queryCatalog().catch(fail)
}
function filterCatalog(){
 const f=new FormData($('#filter'));
 catalog={...catalog,q:f.get('q').trim(),open:!!f.get('open'),body:!!f.get('body'),order:f.get('order'),history:!!f.get('history'),proof:f.get('proof')||'',companyGroup:f.get('companyGroup')||'',offset:0};
 explore()
}
async function queryCatalog(){
 const el=$('#results'),d=await api('catalog',catalog);
 if(el.isConnected)el.innerHTML=expResult(d)
}

function watchBlock(w,all=false){
 let a=get(w.items[0]);
 return '<section class="panel watchcard"><div class="watch-head"><div><div class="info-top"><h2>'+esc(w.q)+'</h2>'+chip(w.until&&w.until<state.today?'已到期':w.paused?'已暂停':!a?'等待通知':w.target?'原文追踪':'持续追踪',w.paused?'':'teal')+'</div>'+
 '<p>'+esc([w.next?'只看新发布':'',w.team>1?w.team+' 人':'',w.mentor?'指导老师'+w.mentor:'',watchLabel(w),w.until?'至 '+w.until:'',w.items.length+' 条匹配'].filter(Boolean).join(' · '))+'</p></div>'+ 
 '<div class="side-buttons">'+ic('edit','edit','修改目标',w.id)+ic('pause',w.paused?'play':'pause',w.paused?'恢复':'暂停',w.id)+ic('cancel','trash','取消追踪',w.id)+'</div></div>'+
 watchStatus(w)+pendingInfo(w)+(!a?'<div class="hint">暂未发现新通知，仍会保留这个目标。<br>当前通知库覆盖 '+state.summary.success+' 个已读入口。'+cmd('nav','查看覆盖范围','text-btn','sources')+'</div>'+
 (w.history.length?'<h3>以往发布，仅供参考</h3>'+list(w.history,id=>row(get(id))):''):
 list(w.items.slice(0,all?16:1),id=>row(get(id),!all))+
 (a.done?'<p class="success">已报名，继续留意作品提交或后续通知。</p>':w.mentor==='缺少'&&a.gaps?.some(t=>t.includes('指导老师'))?'<p class="warn">还缺指导老师，请先联系老师并确认书院安排。</p>':'')+
 (!all&&w.items.length>1?cmd('watchItem','查看全部 '+w.items.length+' 条匹配'+icon('right',14),'footlink',w.id):''))+'</section>'
}

function watchItem(id){
 const w=state.watches.find(x=>x.id===id);
 if(w)dialog('目标追踪',watchBlock(w,true))
}
async function replay(phase=0){
 const v=await api('replay');
 let from=v[0],to=v[1];
 if(!to){toast('还需要获取两届学校原文');return}
 dialog('腾飞杯 · 历史回放','<div class="hint">历史演示，按公开发布日期回看。不会修改真实消息和当前时间。</div><div class="steps">'+
 [from,to].map((x,i)=>cmd('phase',esc(x.date),phase===i?'filter on':'filter',i)).join('')+'</div>'+
 '<h3>'+(phase?'新一届通知出现，更新报名节点':'仅掌握上届安排，下一届时间待发布')+'</h3>'+
 list(v.slice(0,phase+1),x=>'<div class="timeline"><b>'+esc(x.title)+'</b>'+list(x.slots,s=>'<p>'+esc(s.evidence)+'</p>')+docLink(x.url,'查看学校原文')+'</div>')+
 cmd('phase',phase?'回到上一届':'推进至下一届发布'+icon('arrow',16),'primary',1-phase))
}
function messages(){
 const rows=state.messages.filter(m=>inboxTab==='全部'||(inboxTab==='未读'&&!m.read)||m.kind===inboxTab||inboxTab==='追踪动态'&&['原文变更','待核实'].includes(m.kind));
 main.innerHTML='<div class="toolbar"><div class="filters">'+list(['全部','未读','日报','追踪动态','临近提醒'],x=>cmd('inboxTab',x,'filter '+(x===inboxTab?'on':''),x))+'</div>'+
 cmd('readAll',icon('mark',16)+'全部已读','subtle')+'</div><div class="panel list">'+
 (list(rows,m=>cmd('message','<span class="msgicon">'+icon(m.kind==='日报'?'file':'bell')+'</span><span class="rowtext"><span class="line1">'+chip(m.kind)+' '+dateStr(m.ts)+'</span><strong>'+esc(m.title)+'</strong><span class="desc">'+esc(m.text)+'</span></span>'+(!m.read?'<i></i>':'')+icon('right',16),'msgrow',m.code))||blank('这里暂时没有消息','重要变更和临近截止提醒会出现在这里。'))+'</div>'+
 '<div class="note">'+cmd('makeDigest',icon('reload',16)+'重新整理今日日报','text-btn')+'</div>'
}
async function showMessage(code){
 const m=state.messages.find(x=>x.code===code);
 if(!m)return;
 if(!m.read)await change('read',{id:code});
 dialog(m.title,'<div class="info-top">'+chip(m.kind,'gold')+'<small>'+dateStr(m.ts)+'</small></div><p>'+esc(m.text)+'</p>'+
 (m.snapshot?.length?'<p class="muted">以下为当日公开内容，点标题查看最新原文。</p>'+list(m.snapshot,x=>'<div class="note-box">'+docLink(x.url,x.title)+'<p>'+esc(x.impact)+'</p></div>'):list(m.items,id=>row(get(id))))+(m.code==='daily:'+state.today?cmd('makeDigest',icon('reload',16)+'刷新今日日报','footlink'):''))
}


function unit(s){
 if(!s.can)return '仅指引';
 if(s.error)return '更新异常';
 if(s.full)return '可读正文';
 return s.n?'可读列表':'待验证'
}
function siteDetail(id){
 const s=sources.find(x=>x.id===id);if(!s)return;
 const worker=sourcesState.worker, pending=worker.pending.includes(id);
 dialog(s.name,'<div class="line1">'+chip(unit(s),'teal')+chip(s.mode)+chip(s.access)+'</div><p>'+esc(s.desc)+'</p>'+docLink(s.url,'打开入口或指引')+'<p class="muted">'+esc(s.note)+'</p>'+
 (s.error?'<div class="warn">'+esc(s.error)+'</div>':'')+
 (s.can?'<div class="sitemeta"><p>最近尝试　'+dateStr(s.checked)+'</p><p>最近成功　'+dateStr(s.success)+'</p><p>上次读取　'+s.n+' 条记录，'+s.full+' 条有正文</p><p>连续成功　'+s.streak+' 轮</p>'+
 (s.pages.length?'<p>检查范围　'+list(s.pages,(p,i)=>docLink(p,'第 '+(i+1)+' 页'))+(s.capped?' 已达到本轮上限':'')+'</p>':'')+
 '</div><div class="actions">'+cmd('askSite',icon('ai',16)+'问这个渠道','primary',id)+cmd('fromSite','查通知','secondary',id)+cmd('preview','预览','secondary',id)+cmd('scan',pending?'检查中…':'立即检查','secondary',id)+cmd('deep','回查历史','subtle',id)+'</div>'+
 (state.shared?'':'<form id="siteSettings" class="form"><input type="hidden" name="id" value="'+id+'"><label>后台检查间隔<select name="period">'+list([30,60,180,240,360,720],v=>'<option value="'+v+'" '+(s.period===v?'selected':'')+'>'+v+' 分钟</option>')+'</select></label><label class="check"><input name="enabled" type="checkbox" '+(s.enabled?'checked':'')+'>启用后台检查</label><button class="primary">保存设置</button></form>'):
 '<div class="hint">此渠道仅展示访问指引，系统不会登录或读取私人内容。</div>'+cmd('import','手动补充','secondary')))
}
async function sourceView(serial){
 let data=await api('sources'); if(serial!==pageSerial)return;
 sourcesState=data;sources=data.sources;
 const s=state.summary;
 main.innerHTML='<div class="toolbar"><div class="actions">'+cmd('core',icon('reload',16)+'刷新重点来源','primary')+(state.shared?'':cmd('newSite',icon('plus',16)+'添加栏目','secondary'))+'</div>'+'<div class="actions">'+(state.shared?'':cmd('coverage',icon('tune',16)+'批量设置','text-btn'))+cmd('logs',icon('clock',15)+'检查记录','text-btn')+'</div>'+'</div>'+
 '<section class="panel directory"><h2>'+sources.length+' 个来源与指引</h2><p>已检查 '+s.checked+' 个入口，'+s.readable+' 个读到过正文。已启用 '+s.enabled+' 个，连续两轮成功且仍启用 '+s.live+' 个。</p><p class="muted" id="jobnote">'+(data.worker.active?'采集进程正常，队列中有 '+data.worker.pending.length+' 项。':'后台未连接，仅使用已保存的快照。')+' 首次试采仅验证少量正文，不代表完整覆盖。</p>'+
 '<div class="search-input">'+icon('search',18)+'<input id="sourceQ" placeholder="按学院、栏目、网址查找" value="'+esc(sourceFilters.q)+'"><select id="sourceType" aria-label="来源状态">'+opt(['全部','已启用','自动更新','可读正文','可读列表','更新异常','待验证','仅指引'],sourceFilters.mode||'全部')+'</select></div><div id="siteRows"></div></section>';
 $('#sourceQ').oninput=$('#sourceType').onchange=()=>{sourceFilters={q:$('#sourceQ').value,mode:$('#sourceType').value};showSites()};showSites()
}
function showSites(){
 const q=(sourceFilters.q||'').trim().toLowerCase(),t=sourceFilters.mode;
 let listData=sources.filter(s=>[s.name,s.url,s.group,s.mode,s.access,s.desc].join(' ').toLowerCase().includes(q)&&(!t||t==='全部'||t==='已启用'&&s.enabled||t==='自动更新'&&s.streak>=2&&s.enabled||unit(s)===t));
 $('#siteRows').innerHTML='<div class="list-head">'+listData.length+' 条匹配</div>'+list(listData,s=>cmd('site','<span class="rowtext"><b>'+esc(s.name)+'</b><small>'+esc(s.group+' · '+s.desc)+'</small></span><span class="desktop">'+(s.enabled?(s.streak>=2?'自动更新':'已启用'):'')+'</span>'+chip(unit(s),s.error?'red':s.full?'teal':'')+icon('right',15),'srow',s.id))
}
function addSource(){
 dialog('添加公开栏目','<form id="newSource" class="form"><p>适用已登记校内域名的公开 HTML 列表。预览前五个标题和两篇正文后才能启用。</p><label>栏目名称<input name="name" required maxlength="36" autofocus></label><label>公开栏目地址<input name="url" required type="url" placeholder="https://…xjtu.edu.cn/…htm"></label><button class="primary">预览采集结果</button></form>')
}
let previewSource={};
async function preview(args){
 let seq=++dialogSeq;toast('正在读取公开栏目…');
 let d=await api('preview',args);if(seq!==dialogSeq)return;
 previewSource=args;
 dialog('试采预览','<p>'+esc(d.source.name)+'</p>'+list(d.rows,r=>'<section class="preview">'+docLink(r.url,r.title)+(r.sample?'<p>'+esc(r.sample)+'</p>':'')+'</section>')+
 (d.passed?cmd('acceptSource','确认启用','primary'):'<div class="hint">未能验证公开正文，请仅使用访问指引。</div>'))
}
function confirmation(title,txt,op,id){
 dialog(title,'<p>'+txt+'</p><div class="actions">'+cmd(op,'确认','primary',id)+cmd('close','返回','secondary')+'</div>')
}
async function click(a,id){
 if(nextActs[a])return nextActs[a](id);
 switch(a){
 case 'nav':return go(id);
 case 'close':return modal.open?close():closeDrawer();
 case 'switch':return switchUser();
 case 'switchUser':campusWelcome.dismiss();closeDrawer(false);quickDraft='';resumeId='';heroEffort='auto';toast('正在切换体验档案');uid=id;localStorage.radarUser=uid;resetLocal();close();slide=0;entries={};activeDay='';weekOffset=0;await sync(false);go('today');return toast('已切换至'+state.profile.name);
 case 'today':return go('today');
 case 'ask':return askDialog();
 case 'smart':return smartPanel();
 case 'getSmart':return smartLoad();
 case 'loadMore':{
   const m=$('[data-act=loadMore]',modal);m.textContent='正在读取原文…';
   try{await api('more',{id});await sync();if(modal.open)await detail(id)}finally{m.textContent='尝试读取正文'}return
 }
 case 'ical':return calendarFile(get(id));
 case 'coverage':return dialog('批量设置','<p>保持已启用的来源不变，额外将试采读到正文的校内公开栏目分批加入自动检查。每个新增栏目每 12 小时检查一次，依次错开 2 分钟。</p><div class="actions">'+cmd('expand','启用已验证的校内栏目','primary')+cmd('reduce','撤销批量启用','secondary')+'</div>');
 case 'expand':case 'reduce':{
  const d=await api(a);close();await sync();toast(a==='expand'?'新增 '+d.count+' 个定时来源':'已撤销批量启用');return
 }
 case 'search':return askDialog('',true);

 case 'detail':return detail(id);
 case 'shuffle':slide=(slide+1)%Math.ceil(state.more.length/3);home();return;
 case 'fullCalendar':return fullCalendar();
 case 'explain':{
   let e=$('#ai-section'),old=e.innerHTML;e.innerHTML='<span class="spin">正在核对公开原文…</span>';
   try{let d=await api('explain',{id});e.innerHTML=aiPoints(d)}catch(x){e.innerHTML=old;throw x}return
 }
 case 'done':case 'star':case 'hide':{
   let op=a==='hide'?'hidden':a, item=get(id), oldD=modal.open&&modal.classList.contains('detail');
   let v=a==='star'?item.fav:a==='hide'?item.hidden:item.done;
   await change(op,a==='star'?{id,selected:!v}:{id},a==='star'?(v?'已取消收藏':'已加入收藏'):a==='hide'?(v?'已恢复推荐':'已隐藏此推荐'):(v?'已撤销报名标记':'已记录报名进度'));
   if(a==='star'){
    const fav=state.data[id]?.fav??!v;
    if(entries[id])entries[id].fav=fav;
    afterSave(id,fav);
    if(!oldD){toastUndo(fav?'已收藏':'已取消收藏','undoStar',(v?'1/':'0/')+id);
     Array.from(main.querySelectorAll('.save-control')).find(b=>b.dataset.id===id)?.focus({preventScroll:true})}
   }
   if(oldD)await detail(id);
   return
 }
 case 'add':return id?watchForm({q:id}):askDialog('',false,'watch');

 case 'trackDoc':return watchForm({q:get(id).topic,target:id});
 case 'watchItem':return watchItem(id);
 case 'edit':return watchForm(state.watches.find(w=>w.id===id));
 case 'pause':await change('pause',{id},'已更新追踪状态');return close();
 case 'cancel':return confirmation('取消追踪','保留原文和已有消息，停止这个目标的后续提醒。','confirmCancel',id);
 case 'confirmCancel':await change('cancel',{id},'已取消追踪');return close();
 case 'remove':return confirmation('删除手动通知','同时移除与这条通知关联的个人追踪和消息。','confirmRemove',id);
 case 'confirmRemove':await change('remove',{id},'已删除');return close();
 case 'replay':return replay();
 case 'phase':return replay(+id);
 case 'cat':catalog.cat=id;return filterCatalog();
 case 'removeSource':return go('explore');
 case 'nextList':case 'prevList':catalog.offset+=a==='nextList'?24:-24;window.scrollTo(0,0);return queryCatalog();
 case 'inboxTab':inboxTab=id;messages();return;
 case 'readAll':return change('read',{},'全部标为已读');
 case 'message':return showMessage(id);
 case 'daily':case 'makeDigest':{
  const code='daily:'+state.today;
  if(a==='makeDigest'||!state.messages.some(m=>m.code===code))await change('digest');
  return showMessage(code)
 }
 case 'pTab':profileTab=id;profileView();return;
 case 'import':return importForm();
 case 'site':return siteDetail(id);
 case 'fromSite':return go('explore',{source:id});
 case 'newSite':return addSource();
 case 'preview':return preview({id});
 case 'acceptSource':await api(previewSource.id?'enable':'new',{...previewSource,enabled:true});close();return sync();
 case 'core':case 'scan':case 'deep':{
   if(!state.worker.active)throw Error('后台采集未运行，请重启 Demo');
   let d=await api(a==='core'?'core':'scan',{id,deep:a==='deep'});close();toast(d.queued?'已加入检查队列，共 '+d.queued+' 项':'已在队列中或未启用');return sync()
 }
 case 'logs':return dialog('最近检查记录',list(sourcesState.checks,r=>'<div class="logitem"><b>'+esc(state.sites[r.site])+'</b><p>'+dateStr(r.ts)+' · '+esc(({auto:'定时',manual:'立即',deep:'回查',pilot:'试采'})[r.trigger])+' · '+esc(r.error||r.pages+' 页，'+r.n+' 条记录，'+r.full+' 条有正文')+'</p></div>'))
 }
}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-act]');
 if(!el){if(e.target===modal)close();return}
 e.preventDefault();if(el.disabled)return;
 el.disabled=true;
 try{await click(el.dataset.act,el.dataset.id)}catch(x){fail(x)}finally{el.disabled=false}
});
function fail(e){
 const msg=err(e);
 if(modal.open){let slot=$('.modal-error',modal);if(!slot){slot=document.createElement('div');slot.className='modal-error';$('.modal-shell',modal).append(slot)}slot.textContent=msg;setTimeout(()=>slot.remove(),4500)}
 else if(drawer.open&&compactChat.matches){const area=$('.modal-shell',drawer);let slot=$('.modal-error',area);if(!slot){slot=document.createElement('div');slot.className='modal-error';area.append(slot)}slot.textContent=msg;setTimeout(()=>slot.remove(),4500)}
 else toast(msg)
}
document.addEventListener('submit',async e=>{
 e.preventDefault();const f=e.target,fields=new FormData(f),a=Object.fromEntries(fields),b=$('button[type=submit],button:not([type])',f);
 if(b?.disabled)return;
 if(b)b.disabled=true;
 try{
  if(forms[f.getAttribute('id')]){await forms[f.getAttribute('id')](f,a,fields);return}
  if(f.getAttribute('id')==='filter')filterCatalog();
  if(f.getAttribute('id')==='watchForm'){a.next=!!a.next;await change('watch',a,'追踪已保存');go('watch')}
  if(f.getAttribute('id')==='profileForm'){slide=0;await change('profile',{...a,goals:fields.getAll('goals'),digest:!!a.digest},'已更新偏好和今日推荐');go('today')}
  if(f.getAttribute('id')==='importForm'){await change('import',a,'已保存在本档案');go('profile',{tab:'personal'})}
  if(f.getAttribute('id')==='newSource')await preview(a);
  if(f.getAttribute('id')==='siteSettings'){await api('enable',{...a,enabled:!!a.enabled});close();await sync();toast('已保存来源设置')}
 }catch(x){fail(x)}finally{if(b)b.disabled=false}
});
modal.addEventListener('cancel',()=>{dialogSeq++;document.body.classList.remove('locked')});
window.addEventListener('hashchange',()=>{let h=location.hash.slice(1);if(h!==view)go(h||'today')});
async function boot(){
 try{
  const hash=location.hash.slice(1);view=titles[hash]?hash:'today';await sync();markVisit();
  setInterval(async()=>{
   if(document.hidden||modal.open||drawer.open||!state||document.body.classList.contains('onboarding'))return;
   try{
    const w=await api('status');
    if((state.changed!==w.changed||w.active!==state.worker.active||w.pending.join()!=state.worker.pending.join())&&
       !['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)&&view!=='profile'&&!modal.open&&!drawer.open&&!$('.impact-here:not(:empty)')){
      await sync()
    }
   }catch{}
  },8000)
 }catch(e){main.innerHTML='<section class="panel">'+blank('服务未连接',esc(err(e)),'<a href="/">重试</a>')+'</section>'}
}
