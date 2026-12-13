'use strict';
// Campus identity and small editorial illustrations. Content comes from the live dashboard.
Object.assign(paths,{
 reply:'M20 12a8.5 8.5 0 0 1-12.5 7.5L3 21l1.3-4.6A8.5 8.5 0 1 1 20 12ZM8 10h8m-8 4h5',
 history:'M3 11a9 9 0 1 1 2 7M3 4v7h6m3-4v5l3 2',
 saved:'M5 4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v17l-7-4.5L5 21Z'
});
const planeMark='<img src="/logo.svg" width="37" height="37" alt="">';
const messagePlane='<svg width="25" height="25" viewBox="0 0 27 27" aria-hidden="true" fill="none"><path d="m2 11.5 22-8.8-7.5 21.2-5.2-7.2Z" fill="#fff"/><path d="M11.3 16.7 24 2.7 8.5 15 8 21.5Z" fill="#b4d7bc"/><path d="m8 21.5 3.3-4.8 1.6 2.3Z" fill="#efbd62"/></svg>';
const studentPortrait='<svg aria-hidden="true" viewBox="0 0 44 44" width="38" height="38"><defs><clipPath id="face"><circle cx="22" cy="22" r="21.4"/></clipPath></defs><g clip-path="url(#face)"><path fill="#f4dab0" d="M0 0h44v44H0z"/><path fill="#f8e8ce" d="M-3 34 24 0H0z"/><path fill="#125749" d="M4 47c2-11 10-13 15-14l10 1c7 1 10 7 13 13z"/><path fill="#f3ac79" d="M19 27h9l-1 8c-2 2-6 2-8-1z"/><path fill="#fec594" d="M15 13h16l-1 11q-1 8-7 8-7-1-8-8a3.3 3.3 0 1 1-.6-6.4z"/><path fill="#173c35" d="M16 23q-2-4-5-3c-2-5 1-11 6-11 2-5 10-4 13 0 4 1 4 7 1 10l-4-5q-1 3-7 3l2-3q-5 3-6 9"/><path d="M20.5 21.8v1m7-1.4v1.1M22.8 27q1.4 1 2.7-.3M18.5 33q-2 2 4 5m4-5q3 2-1.7 5" stroke="#353e35" stroke-width="1.3" stroke-linecap="round" fill="none"/><path d="m18.2 32.6 5.5 4-4 2-3.7-5zm9.2.2-3.5 3.8 3.1 1.8 2.2-4" fill="#f0f2e8"/></g><circle cx="22" cy="22" r="21.3" stroke="#674110" stroke-opacity=".13" fill="none"/></svg>';
const iconArt={
 cet:'<path d="M4 4h6l3 2 3-2h6v15h-6l-3 1.8-3-1.8H4z" stroke="#355b73" fill="#6295b3"/><path d="M4 2h6l3 2 3-2h6v14h-6l-3 1.6-3-1.6H4z" fill="#fffdf4"/><path d="M13 4v13.5M6 6h4m6 0h4M6 9h3.5m6.5 0h4m-4 3h2" stroke-width="1.25"/><path d="M8.5 12v8.5L10 19l1.5 1.6V12" fill="#d98c42" stroke="none"/>',
 contest:'<path d="M6 5H2l1 5q.8 3 5.6 3M18 5h4l-1 5q-.8 3-5.6 3M12 14v4" fill="none" stroke-width="1.7"/><path d="M5.5 3h13c0 8.2-3 12.2-6.5 12.2S5.5 11 5.5 3Z" fill="#f0b446"/><path d="M8 5.2q0 4 1.9 6" stroke="#fff2b1" fill="none"/><path d="M7 19h10v3H7z" fill="#dda75c"/><path d="M13.5 5.2h3Q16 11 13 13Z" fill="#dd8834" stroke="none"/>',
 final:'<rect x="3" y="4" width="18" height="17" rx="2.8" fill="#fefcf5"/><path d="M3 9V6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v3Z" fill="#df724e"/><path d="M8 2v4m8-4v4m-9 7h2m3 0h1m3 0h1M7 17h2m3 0h1" fill="none"/>'
};
function illustration(k){return '<svg width="21" height="21" viewBox="0 0 25 24" fill="none" stroke="'+({contest:'#8f5714',cet:'#446278',final:'#874630'})[k]+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.45" aria-hidden="true">'+iconArt[k]+'</svg>'}



// One main navigation. The account menu also keeps the source directory and shared-profile switch reachable.
const drawer=$('#assistant'),compactChat=matchMedia('(max-width:900px)');
let quickDraft='',heroEffort='auto',resumeId='',savedPage=null,proofTrigger=null;
const navName={today:'首页',explore:'发现',watch:'追踪',saved:'收藏',messages:'消息',profile:'我的'};
const signedIn=()=>state && (uid!=='me'||state.profile.configured);
function shell(){
 const count=state.messages.filter(m=>!m.read).length;
 const note=state.rehearsal?'离线回放':state.shared?'共享体验':state.offline?'离线浏览':'';
 const nav=(key,phone=false)=>cmd('nav',(phone?icon(key==='profile'?'me':navIcons[key],21):'')+
   '<span>'+navName[key]+'</span>'+(key==='messages'&&count?'<i></i>':''),
   view===key?'active':'',key,'aria-label="'+titles[key]+'"'+(view===key?' aria-current="page"':''));
 document.body.classList.toggle('au-home',view==='today');main.classList.toggle('au-bound',view==='today');
 const title=$('#pageHeading');title.hidden=view==='today';
 title.innerHTML=view==='today'?'':'<h1>'+titles[view]+'</h1>'+cmd('search',icon('search',17)+'搜索通知库','au-librarySearch','','aria-label="全站搜索"');
 document.title=(view==='today'?'交大来信 · 西安交通大学':titles[view]+' · 交大来信');
 $('#header').innerHTML='<div class="au-bound au-mastIn">'+
  cmd('nav',planeMark+'<span>交大来信</span>','au-brand','today','aria-label="交大来信首页"')+
  (note?cmd('account',note,'au-previewTag','','title="查看档案和使用说明"'):'')+
  '<nav class="au-wideNav" aria-label="主菜单">'+list(['today','explore','watch','saved'],k=>nav(k))+'</nav>'+
  '<div class="au-tools">'+(view!=='today'?cmd('ask',icon('reply',19)+'<span>问一问</span>','au-tool au-navAsk','','aria-label="向交大来信提问"'):'')+
  cmd('browseHistory',icon('history',20)+'<span>历史对话</span>','au-tool au-past','','aria-label="历史对话" title="历史对话"')+
  cmd('nav',icon('bell',21),'au-tool au-alert'+(count?'':' au-read'),'messages','aria-label="消息中心'+(count?'，'+count+' 条未读':'')+'" title="消息中心"')+
  cmd('account',studentPortrait,'au-tool au-avatar','','aria-label="我的档案与更多功能" title="我的档案与更多功能" aria-haspopup="dialog"')+
  '</div></div>';
 $('#bottom').innerHTML=list(['today','explore','watch','messages','profile'],k=>nav(k,true));
 updateContinue()
}
function menuRow(act,label,symbol,id='',hint=''){
 return cmd(act,icon(symbol,19)+'<span>'+esc(label)+(hint?'<small>'+esc(hint)+'</small>':'')+'</span>'+icon('right',15),'au-menuRow',id)
}
nextActs.account=()=>{
 const p=state.profile,worker=state.worker;
 dialog('个人中心','<div class="au-account">'+studentPortrait+'<div><h3>'+esc(p.name)+'</h3><small>'+
  esc([p.identity,p.grade,p.campus].filter(Boolean).join(' · ')||'体验档案')+'</small></div></div>'+
  (state.shared?'<p class="hint">这是共享体验档案，其他体验者也能查看和修改。请只使用虚拟资料。对话历史仅保存在当前浏览器。</p>':'')+
  menuRow('nav','个人偏好','tune','profile')+menuRow('nav','我的收藏','saved','saved')+
  menuRow('temp','近期状态','clock','',p.temporary?.label||'按备考、求职或离校等情况调整推荐')+
  menuRow('daily','校园日报','msg')+menuRow('nav','信息源','sources','sources',worker.active?(worker.pending.length?'正在检查通知':'后台采集运行中'):'离线浏览')+
  menuRow('restart','新手引导','compass')+menuRow('switch','切换体验档案','swap')+menuRow('thinkPrefs','AI 思考档位','ai'))
};
nextActs.skipContent=()=>{main.focus();main.scrollIntoView({block:'start'})};
nextActs.browseHistory=()=>{if(!drawer.open||!$('#chatArchive')||$('#question')?.dataset.search==='yes')askDialog();archiveMode(true);$('#chatArchive .thread-line button')?.focus()};
function updateContinue(){
 const b=$('#continueAsk');
 b.hidden=!signedIn()||drawer.open||document.body.classList.contains('onboarding')||
   window.scrollY<(view==='today'?340:220);
 const label=resumeId?'继续问':'问一问';
 if(b.dataset.label!==label){b.dataset.label=label;b.innerHTML=icon('reply',18)+label}
}
window.addEventListener('scroll',updateContinue,{passive:true});
nextActs.continueAsk=()=>resumeId&&transcripts.read().some(t=>t.id===resumeId)?nextActs.resumeQuery(resumeId):askDialog();
nextActs.quickTools=()=>{
 dialog('更多操作',menuRow('import','补充通知','photo','','从截图、文件或文字中提取内容')+
  menuRow('search','搜索通知库','search','','按关键词、栏目或标题查找')+
  menuRow('add','新建追踪','watch')+
  menuRow('quickSettings','AI 查证设置','tune','',state.offline?'离线浏览':onlineDefault()?'联网查证 · '+effortNames[heroEffort]:'仅查收录内容')+
  menuRow('nav','查看信息源','sources','sources')+
  '<p class="muted">'+esc(aiPrivacy())+'</p>')
};
nextActs.quickSettings=()=>{
 dialog('AI 查证设置','<form id="quickOptions" class="form">'+
  '<label class="check"><input type="checkbox" name="online" '+(onlineDefault()?'checked ':'')+(state.offline?'disabled':'')+'> '+(state.offline?'离线演示':'AI 联网查证')+'</label>'+
  (state.AI?'<label>首页提问时的思考档位<select name="effort">'+thinkingOptions(heroEffort)+'</select></label>':'')+
  '<p class="muted">'+esc(aiPrivacy())+' '+esc(state.AI||'未配置在线模型')+'</p>'+
  '<div class="actions">'+submit('应用设置')+cmd('thinkPrefs','按场景设置','subtle')+'</div></form>')
};
forms.quickOptions=(_f,a)=>{
 if(!state.offline)localStorage.campusOnline=a.online?'yes':'no';
 heroEffort=a.effort||'auto';close();toast('首页查证设置已更新')
};


// The hero sends to the same agent as the assistant. Suggested prompts are read-only questions.
const samples=[
 ['cet','问四六级','最近有哪些仍有效的四六级考试通知？对上课和校园网有什么影响？'],
 ['contest','找单人竞赛','找与我专业相关、现在还能报名、可以个人参加的竞赛，说明要求和截止时间。'],
 ['final','查期末安排','学校最新的期末考试安排什么时候发布，考试周是哪几天？']
];
function cover(){
 const p=state.profile,d=state.today,h=Number(state.at.slice(11,13));
 const greeting=h<6?'夜深了':h<12?'上午好':h<14?'中午好':h<18?'下午好':'晚上好';
 const name=String(p.name||'同学').trim(),campus=(p.campus||'').split('、')[0]||'西安交通大学';
 const compactName=Array.from(name).slice(0,4).join('')+(Array.from(name).length>4?'…':'');
 return '<section class="au-cover" aria-label="向交大来信提问">'+
  '<div class="au-art"><img alt="西安交通大学兴庆校区北门的金秋插画" src="/xingqing-autumn.png" fetchpriority="high"></div>'+
  '<div class="au-welcome"><div class="au-stamp"><time datetime="'+esc(d)+'">'+M(d)+' 月 '+D(d)+' 日</time><span>星期'+week(d)+'</span><span class="au-location">'+esc(campus)+'</span></div>'+
  '<h1 title="'+esc(name)+'">'+greeting+'，<span>'+esc(compactName)+'</span></h1></div>'+
  '<form class="au-command" id="quickAsk">'+
  cmd('quickTools',icon('plus',19),'au-add','','aria-label="补充通知和更多操作" aria-haspopup="dialog" title="补充通知和更多操作"')+
  '<textarea id="request" name="q" rows="1" maxlength="310" enterkeyhint="send" aria-label="一句话办事" aria-keyshortcuts="/" placeholder="帮我收藏能单人参加的免费竞赛">'+esc(quickDraft)+'</textarea>'+
  cmd('focusAsk','<kbd>/</kbd>','au-keytop','','tabindex="-1" title="按 / 开始提问" aria-label="聚焦输入框"')+
  cmd('eraseAsk',icon('close',17),'au-erase','','aria-label="清空输入"')+
  '<button class="au-send" type="submit" aria-label="向交大来信提问" title="发送给交大来信">'+messagePlane+'<span>问一问</span></button></form>'+
  '<div class="au-trials" aria-label="可以直接试问">'+list(samples,([key,label,q])=>cmd('shortcut',illustration(key)+label,'',q,'title="'+esc(q)+'"'))+'</div></section>'
}
function fitHomeInput(el){
 if(!el)return;
 el.style.height='auto';el.style.height=Math.min(85,Math.max(26,el.scrollHeight))+'px'
}
nextActs.focusAsk=()=>$('#request')?.focus();
nextActs.eraseAsk=()=>{const e=$('#request');quickDraft='';e.value='';fitHomeInput(e);e.focus()};
document.addEventListener('mousedown',e=>{if(e.target.closest('.au-keytop'))e.preventDefault()});
document.addEventListener('input',e=>{if(e.target.id==='request'){quickDraft=e.target.value;fitHomeInput(e.target)}});
function startHomeQuestion(q){
 q=q.trim();if(!q){askDialog();return}
 askDialog(q,false,'','',{});
 const form=$('#question');
 if(form.elements.effort)form.elements.effort.value=heroEffort;
 form.requestSubmit()
}
forms.quickAsk=(f,values)=>{
 const q=values.q.trim();quickDraft='';f.elements.q.value='';fitHomeInput(f.elements.q);
 startHomeQuestion(q)
};
nextActs.shortcut=startHomeQuestion;
nextActs.itemMenu=id=>{
 const a=get(id);if(!a)throw Error('通知已更新，请重新打开日报');
 const reduced=state.profile.less.includes(a.category)||state.profile.muted.includes(a.category);
 dialog('通知选项','<div class="au-subject">'+esc(subject(a))+'</div>'+
  menuRow('detail','查看通知与原文','file',id)+
  menuRow('why',a.aiReason||a.aiFact?.quote?'AI 推荐依据':'为什么推荐','reply',id)+
  menuRow('handle','标为已处理','mark',id,'移出今天的日报，可以撤销')+
  menuRow('dismissOne','收起这条','close',id,'偶尔收起一条不会影响偏好')+
  (a.category?menuRow(reduced?'restoreMenu':'less',reduced?'恢复此类推荐':'少看这类','tune',a.category,a.category+' · 不影响紧急和主动追踪的通知'):''))
};
nextActs.restoreMenu=id=>{close();return nextActs.restore(id)};
nextActs.dailyInfo=()=>{
 const d=state.daily;
 dialog('日报编排','<p>'+esc(d.mode==='规则'?'本地规则整理':d.mode)+' · '+esc(d.at?dateStr(d.at):'按最新通知更新')+'</p>'+
  '<p class="muted">'+esc(d.status||'汇总你关注的变化、紧急事项和近期机会。')+'</p>'+
  (state.rehearsal?'<p class="hint">离线回放 · '+esc(state.today)+' · 进度仅本次有效</p>':'')+
  menuRow('daily','回看校园日报','msg')+menuRow('temp','调整近期状态','clock')+menuRow('nav','个人偏好','tune','profile'))
};


// Dates are in the service's campus timezone, including the official 24:00 convention.
function agendaMarkup(){
 const today=state.today,start=dayAfter(today,weekOffset*7);
 const days=Array.from({length:7},(_,i)=>dayAfter(start,i));
 const all=state.calendar.map(get).filter(a=>a?.deadline&&a.nextSlot)
  .sort((a,b)=>a.deadline.localeCompare(b.deadline)||(a.nextSlot.clock||'24:00').localeCompare(b.nextSlot.clock||'24:00'));
 const events=activeDay?all.filter(a=>a.deadline===activeDay):weekOffset?all.filter(a=>days.includes(a.deadline)):all;
 const month=(start.slice(0,4)!==today.slice(0,4)?start.slice(0,4)+' 年 ':'')+M(start)+(M(start)!==M(days[6])?'–'+M(days[6]):'')+' 月';
 const label=activeDay?'看整周':weekOffset?'回到今天':month;
 return '<div class="au-agendaHead"><h2>近期日程</h2><div class="au-pageWeek">'+
  cmd('prevWeek',icon('left',15),'au-arrow','','aria-label="上一周"')+
  cmd(activeDay||weekOffset?'resetDay':'fullCalendar',esc(label),'au-month','','aria-label="'+(activeDay||weekOffset?label:'查看全部日程')+'"')+
  cmd('nextWeek',icon('right',15),'au-arrow','','aria-label="下一周"')+'</div></div>'+
  '<div class="au-week">'+list(days,d=>{
   const busy=all.some(a=>a.deadline===d);
   return cmd('day','<span>'+week(d)+'</span><b>'+D(d)+'</b>',(busy?'au-has ':'')+(d===today?'au-now':''),d,
    'aria-label="'+md(d)+' 星期'+week(d)+(busy?'，有日程':'')+'" aria-pressed="'+(d===activeDay)+'"'+(d===today?' aria-current="date"':''))
  })+'</div><div class="au-schedule">'+
  (list(events.slice(0,activeDay?events.length:3),a=>{
   const day=a.deadline,n=a.nextSlot,soon=day===today||day===dayAfter(today,1);
   const when=day===today?'今天':soon?'明天':M(day)+'/'+D(day);
   const caption=(n.label||'事项')+(n.kind==='event'?'':'截止')+(n.before?' · 日前':'')+(n.clock==='24:00'?' · 即 '+md(dayAfter(day,1))+' 00:00':'');
   return cmd('detail','<span class="au-date">'+when+'<small>'+esc(n.clock||'周'+week(day))+'</small></span>'+
    '<span class="au-event"><span>'+esc(subject(a))+'</span><small>'+esc(caption)+'</small></span>'+icon('right',15),
    'au-meet'+(soon?' au-soon':''),a.id,'title="'+esc(a.title)+'"')
  })||'<p class="au-noEvent">'+(activeDay?md(activeDay):weekOffset?'这一周':'近期')+'暂无已核实的日程</p>')+'</div>'+
  (all.length>3||weekOffset||activeDay?cmd('fullCalendar','全部日程'+icon('right',14),'au-allEvents'):'')
}
function agenda(focusDay=''){
 const boxes=document.querySelectorAll('[data-agenda]');
 if(!boxes.length)return;
 const contents=agendaMarkup();
 boxes.forEach(box=>{box.innerHTML=contents});
 if(focusDay){
  const base=modal.open?modal:main;
  const next=focusDay.startsWith('20')?$('[data-act=day][data-id="'+CSS.escape(focusDay)+'"]',base):$('[data-act="'+focusDay+'"]',base);
  (next||$('.au-month',base))?.focus({preventScroll:true})
 }
}
nextActs.agendaSheet=()=>dialog('个人日历','<div class="au-sheetCalendar" data-agenda>'+agendaMarkup()+'</div>');
nextActs.prevWeek=()=>{weekOffset--;activeDay='';agenda('prevWeek')};
nextActs.nextWeek=()=>{weekOffset++;activeDay='';agenda('nextWeek')};
nextActs.day=id=>{activeDay=activeDay===id?'':id;agenda(id)};
nextActs.resetDay=()=>{if(!activeDay)weekOffset=0;activeDay='';agenda('resetDay')};
function home(){
 markVisit();
 const p=state.profile,daily=state.daily;
 const tracked=currentPins();
 const visible=daily.ids.map(get).filter(a=>a&&!p.handled.includes(a.id)&&!p.dismissed.some(t=>t.id===a.id&&t.ts>=a.updated));
 const rows=visible.filter(a=>pickedTab==='追踪'?a.active:pickedTab==='全校'?['全校关注','切身影响','紧急提醒'].includes(a.feedKind):true);
 const modeLabel=state.rehearsal?'离线回放':state.offline?'离线浏览':daily.mode==='规则'?'本地整理':daily.mode;
 const time=daily.at&&!state.rehearsal?daily.at.slice(11,16):'';
 const info=[modeLabel,time].filter(Boolean).join(' · ');
 const filters=list(['推荐','追踪','全校'],label=>{
  const key=label==='推荐'?'':label;
  return cmd('filterFeed',label,key===pickedTab?'au-active':'',key,'aria-pressed="'+(key===pickedTab)+'"')
 });
 main.innerHTML=cover()+'<div class="au-spread"><div class="au-garden" aria-hidden="true"></div>'+
  '<div class="au-desk"><section class="au-reading" aria-label="我的日报">'+pinnedNotices(tracked)+'<div class="au-listHead"><div class="au-left"><h2>我的日报</h2>'+
  cmd('dailyInfo',icon('clock',14)+esc(info),'au-datechip','','title="查看日报编排与近期状态"')+
  cmd('agendaSheet',icon('calendar',16)+'日程','au-miniSlot','','aria-label="近期日程"')+
  '</div><div class="au-category" role="group" aria-label="筛选日报">'+filters+'</div></div>'+
  (state.rehearsal?'<p class="au-note">离线回放 · '+esc(state.today)+' · 进度仅本次有效</p>':'')+
  (lastHide?'<div class="undo-bar">已收起这条通知 '+cmd('undoDismiss','撤销','text-btn',lastHide)+'</div>':'')+
  '<div id="coverPages">'+paintFeed(rows)+'</div>'+
  '</section><aside class="au-aside" aria-label="我的日程和追踪"><section data-agenda class="au-diary" id="agenda">'+agendaMarkup()+'</section>'+
  (tracked.length?'':'<section class="au-asideEnd"><div class="au-agendaHead"><h2>正在追踪</h2>'+cmd('nav','查看全部'+icon('right',14),'','watch')+'</div>'+
  '<p>有想持续关注的通知，可以告诉交大来信。</p>'+
  cmd('add',icon('plus',16)+'新建追踪','au-link')+'</section>')+
  '<section class="au-asideEnd au-sideLinks">'+menuRow('temp','近期状态','clock','',p.temporary.label?(p.temporary.label+' · 至 '+md(p.temporary.until)):'按备考、求职等情况调整推荐')+
  menuRow('daily','校园日报','msg')+'</section></aside></div>'+
  '<div class="au-foot">'+cmd('dailyInfo',icon('clock',15)+esc(info)+' · 查看编排','au-link')+
  cmd('nav','查看信息源'+icon('right',13),'au-link','sources')+'</div></div>';
 if(quickDraft)fitHomeInput($('#request'))
}
nextActs.filterFeed=id=>{
 pickedTab=id;home();$('.au-category [aria-pressed="true"]')?.focus({preventScroll:true})
};


// Keep ordinary dialogs independent. On desktop both panes remain interactive.
function positionDrawer(){
 const small=compactChat.matches;
 if(drawer.open&&drawer.matches(':modal')!==small)drawer.close();
 if(!drawer.open){if(small)drawer.showModal();else drawer.show()}
 drawer.setAttribute('aria-modal',String(small));
 document.body.classList.add('au-inChat');
 updateContinue()
}
function openDrawer(title,contents,search){
 if(modal.open)close();
 if(!drawer.open){$('#toast').classList.remove('show');clearTimeout(flashTimer)}
 if(!drawer.open)savedPage={view,uid,scroll:scrollY,focus:document.activeElement};
 clearCitation();
 drawer.innerHTML='<section class="modal-shell"><div class="d-head">'+
   '<span class="au-drawerLogo">'+planeMark+'</span><h2 id="ask-title">'+esc(title)+'</h2>'+
   (search?'':cmd('historyMenu',icon('history',19),'ico history-trigger','','aria-label="历史对话" title="历史对话"')+
    cmd('newChat',icon('plus',20),'ico','','aria-label="新对话" title="新对话"'))+
   cmd('close',icon('close',20),'ico','','aria-label="收起对话" title="收起对话"')+
   '</div><div class="d-body">'+contents+'</div></section>';
 positionDrawer();
 $('#question textarea').focus({preventScroll:true});
 if(!compactChat.matches)window.scrollTo(0,0)
}
function closeDrawer(restore=true){
 if(!drawer.open)return;
 const prev=savedPage;savedPage=null;
 clearCitation();drawer.close();drawer.replaceChildren();
 document.body.classList.remove('au-inChat');
 if(restore&&prev?.view===view&&prev.uid===uid){
  if(prev.focus?.isConnected)prev.focus.focus({preventScroll:true});else main.focus({preventScroll:true});
  window.scrollTo(0,prev.scroll)
 }
 updateContinue()
}
compactChat.addEventListener('change',()=>{
 if(!drawer.open)return;
 clearCitation();
 if(modal.open)modal.addEventListener('close',()=>{if(drawer.open)positionDrawer()},{once:true});
 else positionDrawer()
});
drawer.addEventListener('cancel',e=>{e.preventDefault();closeDrawer()});
function clearCitation(returnFocus=false){
 const r=$('#reference');
 r.hidden=true;r.replaceChildren();
 drawer.querySelectorAll('.cite-num[aria-pressed="true"]').forEach(b=>b.setAttribute('aria-pressed','false'));
 if(returnFocus&&proofTrigger?.isConnected)proofTrigger.focus({preventScroll:true});
 proofTrigger=null
}
nextActs.clearCitation=()=>clearCitation(true);
function sourceExcerpt(x){
 const clues=[...new Set([x.reasonQuote,...(x.summaryQuotes||[]),...(x.quotes||[])].filter(v=>typeof v==='string'&&v.trim()))];
 const context=[x.source,x.date?'发布于 '+x.date:'日期待核',x.mode==='live'?'实时回读':x.guide?'官网摘要':'收录快照',x.validUntil?'有效至 '+x.validUntil:''].filter(Boolean);
 return '<small>'+esc(context.join(' · '))+'</small><h3>'+esc(x.title)+'</h3>'+
  (clues.length?list(clues,(v,i)=>'<blockquote>'+(i?esc(v):'<mark>'+esc(v)+'</mark>')+'</blockquote>'):'<p class="muted">没有可展示的原文摘录，请打开来源核实。</p>')+
  docLink(x.url,'打开官方原文')
}
nextActs.showCitation=id=>{
 if(!/^\d{1,2}$/.test(id))return;
 const x=askResult?.cards?.[Number(id)];if(!x)return;
 if(compactChat.matches){dialog('核对依据','<div class="au-quote">'+sourceExcerpt(x)+'</div>');return}
 const box=$('#reference'),button=$('#answer .cite-num[data-id="'+id+'"]');
 if(proofTrigger&&button===proofTrigger){clearCitation(true);return}
 clearCitation();proofTrigger=button;button?.setAttribute('aria-pressed','true');
 box.innerHTML='<div class="au-quote">'+ic('clearCitation','close','收起原文')+sourceExcerpt(x)+'</div>';
 box.hidden=false;box.focus({preventScroll:true});box.scrollIntoView({block:'nearest'})
};
document.addEventListener('keydown',e=>{
 if(e.isComposing||e.keyCode===229||e.defaultPrevented)return;
 if(e.key==='Escape'&&drawer.open&&!modal.open){
  e.preventDefault();
  if(!$('#reference').hidden)clearCitation(true);
  else if($('#chatArchive')&&!$('#chatArchive').hidden)archiveMode(false);
  else closeDrawer();
  return
 }
 if(e.key==='Enter'&&!e.shiftKey&&e.target.id==='request'){
  e.preventDefault();e.target.form.requestSubmit()
 }
 if(e.key==='/'&&!modal.open&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&
   !e.target.matches('input,textarea,select,[contenteditable]')&&signedIn()&&!document.body.classList.contains('onboarding')){
  e.preventDefault();
  if(drawer.open){archiveMode(false);$('#question textarea')?.focus()}
  else if(view==='today')$('#request')?.focus();
  else askDialog('',true)
 }
});
function afterSave(id,selected){
 updateSavedButtons(id,selected);
 const result=lastRun?.result;
 if(drawer.open&&result){
  for(const x of [...(result.rows||[]),...(result.cards||[])])if(x.id===id)x.fav=selected;
  if(result.undo&&result.actions?.some(t=>String(t).includes('收藏'))&&result.rows?.some(x=>x.id===id)){
   const undo=$('#answer [data-act="undoAction"]');
   if(undo){
    const msg=document.createElement('small');msg.textContent='收藏状态已手动调整，请在对应列表中管理本次操作。';
    undo.replaceWith(msg);result.undo=''
   }
  }
 }
}
function toastUndo(label,act,id){
 toast(label);
 const slot=$('#toast');slot.insertAdjacentHTML('beforeend',cmd(act,'撤销','au-toastUndo',id));
 clearTimeout(flashTimer);
 flashTimer=setTimeout(()=>{slot.classList.remove('show');slot.replaceChildren()},6000)
}
nextActs.undoStar=async key=>{
 const bits=key.split('/'),id=bits.slice(1).join('/'),selected=bits[0]==='1';
 if(!get(id)||!!get(id).fav===selected){toast('收藏状态已更新');return}
 await change('star',{id,selected});
 if(entries[id])entries[id].fav=state.data[id]?.fav??selected;
 afterSave(id,selected);toast('已撤销，收藏状态已恢复')
};
nextActs.undoHandled=async id=>{
 if(state.profile.handled.includes(id))await change('handle',{id},'已恢复这条通知');
 else toast('这条通知已恢复')
};
boot();
