'use strict';
// A shared profile may already be configured when another device visits.
// Completion is a local preference. Drafts never go into browser storage.
const campusWelcome=(()=>{
 const key='campus-welcome-seen-v1';
 let saw=false, current=null;
 const requested=()=>new URL(location.href).searchParams.get('guide')==='1';
 function known(){
  if(saw||uid!=='me')return true;
  try{return localStorage.getItem(key)==='1'||localStorage.radarUser==='me'||localStorage.campusPrivacy==='seen'||
   !!localStorage.campusOnline||!!localStorage.getItem('campus-conversations-v3-me'+(state.rehearsal?'-demo':''))}
  catch{return false}
 }
 function required(){
  return !!current||requested()||!known()||(uid==='me'&&!state.profile.configured)
 }
 function dismiss(){
  saw=true;current=null;
  try{localStorage.setItem(key,'1')}catch{}
  const u=new URL(location.href);
  if(requested()){u.searchParams.delete('guide');history.replaceState(null,'',u)}
  document.body.classList.remove('onboarding')
 }
 const tasks=[
  {title:'查通知',art:'cet',verb:'试问',q:'最近有哪些四六级考试安排？请附上原文。'},
  {title:'追踪变化',art:'contest',verb:'试问',q:'帮我盯着能单人参加的免费竞赛，有消息提醒我。'},
  {title:'读日报',art:'final',verb:'查看',q:'',note:'先看紧急事项，再看与你相关的校园消息。'}
 ];
 const grades={本科生:['大一','大二','大三','大四','大五'],硕士生:['研一','研二','研三'],博士生:['博一','博二','博三','博四及以上']};
 const gradeOptions=(role,v)=>'<option value="">暂不填写</option>'+opt([...(grades[role]||Object.values(grades).flat()),'其他'],v);
 const introHint=()=>state.shared?'这里使用共享档案，请只填虚拟资料。':'体验档案可在本机切换，请使用虚拟资料。';
 const primary=(t,k='')=>k?cmd(k,t+icon('arrow'),'wg-primary'):'<button type="submit" class="wg-primary"><span>'+t+'</span>'+icon('arrow')+'</button>';
 const heading=(title,info='')=>'<h2 tabindex="-1">'+title+'</h2>'+(info?'<p class="wg-hint">'+info+'</p>':'');
 const leaf='<svg viewBox="0 0 50 54" width="30" height="33" fill="none"><path fill="currentColor" d="m25 42-18-1 5-6L1 23l12 1-2-12 10 7L25 1l5 18 12-10-3 15 10-2-10 12 4 5Z"/><path stroke="#bd6f26" stroke-width="1.2" d="M24 53q2-7 1-13V8m0 27-13-8m13 9 12-8"/></svg>';
 function art(){
  return '<div class="wg-scene"><div class="wg-heading">'+
    '<h1 id="wg-title">校园里的事，<br><span>一句话</span>就能问。</h1>'+
    '<p>查通知、盯变化，每天读一份交大日报。</p></div>'+
    '<div class="wg-ink" aria-hidden="true"><img src="/xingqing-autumn.png" alt="" fetchpriority="high"></div>'+
    '<div class="wg-leaves" aria-hidden="true"><i>'+leaf+'</i><i>'+leaf+'</i></div></div>'
 }
 function overview(){
  return '<section class="wg-step" data-step="0">'+heading('你好，交大同学')+
   '<p class="wg-hint">'+(state.profile.configured?'选一句试试，发送前还可以修改。':'可以用示例档案试问，也可以先设置偏好。')+'</p>'+
   '<div class="wg-samples">'+list(tasks,(t,i)=>cmd('guideTry',
    '<span class="wg-icon">'+illustration(t.art)+'</span><span class="wg-example"><strong>'+t.title+'</strong>'+
    '<span>'+(t.q?'“'+esc(t.q)+'”':t.note)+'</span></span><span class="wg-verb">'+t.verb+icon('right',15)+'</span>',
    'wg-exampleBtn',String(i)))+'</div>'+
   '<div class="wg-actions">'+primary('定制我的日报','guideSet')+'<small>'+icon('clock',15)+' 约 30 秒</small></div>'+
   '<p class="wg-fine">'+(state.shared?'共享体验 · 偏好、收藏和追踪会对其他体验者可见。':'试问只会填入对话框，点击发送后才会执行。')+'</p></section>'
 }
 function setup(p){
  const role=p.identity==='研究生'?(p.grade?.startsWith('博')?'博士生':'硕士生'):p.identity;
  return '<section class="wg-step" data-step="1" inert aria-hidden="true">'+
   heading('先认识一下你','根据身份和校区，判断哪些通知与你有关。')+
   '<form id="intro1" class="wg-form" autocomplete="off">'+
   '<fieldset><legend>你的身份</legend><div class="wg-picks wg-role">'+choices(['本科生','硕士生','博士生','其他'],[role],'identity','radio')+'</div></fieldset>'+
   '<div class="wg-pair"><label>年级<select name="grade">'+gradeOptions(role,p.grade)+'</select></label>'+
   txtField('专业（选填）','major',p.major,'例如软件工程','maxlength="25"')+'</div>'+
   '<fieldset><legend>常去的校区 <small>可多选</small></legend><div class="wg-picks">'+choices(camps,splitCampus(p),'campuses')+'</div></fieldset>'+
   '<div class="wg-actions">'+primary('下一步')+cmd('guideBack',icon('back',16)+'上一步','wg-quiet')+'</div>'+
   '<p class="wg-fine">'+introHint()+'</p></form></section>'
 }
 function interests(p){
  return '<section class="wg-step" data-step="2" inert aria-hidden="true">'+
   heading('想让我留意什么？','选几项兴趣，或者写一句近况。以后可以随时改。')+
   '<form id="intro2" class="wg-form" autocomplete="off">'+
   '<fieldset><legend class="wg-sr">感兴趣的通知，可多选</legend><div class="wg-picks wg-topics">'+tags(topics,p.topics||[],'topics')+'</div></fieldset>'+
   '<label>最近在忙什么？<textarea name="bio" rows="2" placeholder="比如，最近在备考，想参加周末的讲座" maxlength="170"></textarea></label>'+
   '<p class="wg-fine wg-consent">'+(useAI()?'点击「AI 整理近况」会将这句话发给模型，结果由你确认。':'近况由本地提取，结果由你确认。')+'</p>'+
   '<div id="draftResult" aria-live="polite"></div>'+
   '<label class="wg-opt"><input type="checkbox" name="background" '+(p.background!==false?'checked':'')+'>允许 AI 根据我的偏好和公开通知编排日报</label>'+
   '<div class="wg-actions">'+primary('查看我的日报')+cmd('guideBack',icon('back',16)+'上一步','wg-quiet')+'</div>'+
   '<p class="wg-fine wg-disclosure">'+introHint()+'</p></form></section>'
 }
 function useAI(){return !!state.AI&&onlineDefault()}
 function frame(p,replay){
  const leave=replay&&p.configured?'返回应用':p.configured?'直接进入':'先用示例档案';
  return '<div class="wg-shell"><div class="wg-bar"><div class="wg-brand">'+planeMark+'交大来信</div>'+
   cmd('guideLeave',leave+icon('arrow',16),'wg-skip')+'</div>'+
   '<div class="wg-spread">'+art()+'<div class="wg-main">'+
   '<ol class="wg-progress" aria-label="新手引导进度">'+list(['初识来信','身份与校区','兴趣偏好'],(v,i)=>
   '<li'+(i===0?' aria-current="step"':'')+'><span>0'+(i+1)+'</span>'+v+'</li>')+'</ol>'+
   '<div class="wg-steps">'+overview()+setup(p)+interests(p)+'</div>'+
   '<p class="wg-error" role="alert"></p></div></div></div>'
 }
 function open(replay=false){
  if(current&&!replay)return;
  if(drawer.open)closeDrawer(false);
  if(modal.open)close();
  if(typeof clearCitation==='function')clearCitation();
  const p=state.profile;
  current={step:0,who:uid,profile:p,returnY:replay?window.scrollY:0,replay,parsed:null,busy:false};
  document.body.classList.add('onboarding');document.body.classList.remove('au-home');
  main.classList.remove('au-bound');updateContinue();
  main.innerHTML=frame(p,replay);
  document.title='新手引导 · 交大来信';
  window.scrollTo(0,0);
  const first=$('#intro1'),second=$('#intro2');
  first.addEventListener('change',e=>{
   if(e.target.name!=='identity')return;
   const grade=first.elements.grade;
   grade.innerHTML=gradeOptions(e.target.value,grade.value)
  });
  second.addEventListener('input',e=>{
   if(e.target.name==='bio'&&current.parsed?.source!==e.target.value.trim()){
    current.parsed=null;$('#draftResult').replaceChildren()
   }
   $('.wg-error').textContent='';
   updateSubmit()
  });
  updateSubmit();
  // Keep the illustration and form nodes mounted throughout the tour.
  if(replay)focusStep();
  if(!replay&&!requested()&&known()&&!p.configured)move(1)
 }
 function focusStep(){
  const el=$('.wg-step:not([inert]) h2');
  el?.focus({preventScroll:true})
 }
 function move(target){
  const g=current;
  if(!g||g.busy||target<0||target>2||target===g.step)return;
  g.step=target;
  $('.wg-error').textContent='';
  $('.wg-shell').dataset.stage=String(target);
  document.querySelectorAll('.wg-step').forEach((node,i)=>{
   node.inert=i!==target;
   if(i===target)node.removeAttribute('aria-hidden');else node.setAttribute('aria-hidden','true');
   node.dataset.side=i===target?'active':i<target?'before':'after'
  });
  document.querySelectorAll('.wg-progress li').forEach((el,i)=>{
   if(i===target)el.setAttribute('aria-current','step');else el.removeAttribute('aria-current');
   el.classList.toggle('wg-past',i<target)
  });
  if(target===2)updateSubmit();
  window.scrollTo(0,0);focusStep()
 }
 function updateSubmit(){
  const form=$('#intro2');if(!form||!current)return;
  const bio=form.elements.bio.value.trim();
  const needs=!!bio&&current.parsed?.source!==bio;
  const pending=needs?(useAI()?'AI 整理近况':'整理近况'):'';
  const save=Object.keys(changes()).length>0||!current.profile.configured;
  const q=form.elements.query?.value.trim();
  const label=pending||(save?(state.shared?'保存到共享档案':q?'保存并去提问':'保存并查看日报'):q?'去提问':'查看我的日报');
  $('button[type=submit] span',form).textContent=label;
  $('.wg-consent',form).hidden=!needs;
  $('.wg-disclosure',form).textContent=save&&state.shared?'保存后将修改所有体验者共用的「'+current.profile.name+'」档案。请使用虚拟资料。':introHint()
 }
 function changes(){
  const p=current.profile;
  const first=new FormData($('#intro1')),next=new FormData($('#intro2'));
  const values={identity:first.get('identity')||p.identity||'',grade:first.get('grade'),
   major:(next.get('parsedMajor')??first.get('major')).trim(),campus:first.getAll('campuses').join('、'),
   topics:next.getAll('topics'),background:next.has('background')};
  if(next.has('interests'))values.interests=next.get('interests').trim();
  if(next.has('label'))values.temporary=next.get('label').trim()?{label:next.get('label').trim(),until:next.get('until')}:{};
  const diff={};
  for(const [key,val] of Object.entries(values)){
   const old=key==='background'?p.background!==false:(p[key]??'');
   if(key==='topics'&&Array.isArray(old)&&old.length===val.length&&val.every(x=>old.includes(x)))continue;
   if(JSON.stringify(old)!==JSON.stringify(val))diff[key]=val
  }
  return diff
 }
 async function run(job){
  const g=current;if(!g||g.busy)return;
  const root=$('.wg-shell'),error=$('.wg-error');
  g.busy=true;error.textContent='';
  root.setAttribute('aria-busy','true');
  const active=document.activeElement;
  // Block a second action without disabling controls, which would drop FormData values.
  root.inert=true;
  try{await job(g)}
  catch(e){
   if(g===current){
    error.textContent=err(e)+'。已保留填写的内容，可以重试。';
    error.scrollIntoView({block:'nearest'})
   }
  }finally{
   g.busy=false;
   if(root.isConnected){
    root.removeAttribute('aria-busy');root.inert=false;
    const focus=g.focusNext||active;g.focusNext=null;
    if(focus?.isConnected)queueMicrotask(()=>focus.isConnected&&focus.focus({preventScroll:true}));
    updateSubmit()
   }
  }
 }
 function showAnalysis(g,source,r){
  const form=$('#intro2');
  const slot=$('#draftResult');
  g.parsed={source};
  for(const el of form.querySelectorAll('[name=topics]'))if(r.topics?.includes(el.value))el.checked=true;
  const major=$('#intro1').elements.major.value;
  slot.innerHTML='<section class="wg-analysis"><h3 tabindex="-1">'+icon('ai',17)+' 核对提取结果</h3>'+
   '<p class="wg-fine">'+esc(r.mode)+' · 选项和文字都可以改，确认前不会保存。</p>'+
   '<div class="wg-pair">'+txtField('专业','parsedMajor',r.major||major,'可选','maxlength="25"')+
   txtField('长期兴趣','interests',r.interests||g.profile.interests||'','可选','maxlength="70"')+'</div>'+
   (r.label?'<div class="wg-pair">'+txtField('近期状态','label',r.label,'','maxlength="24"')+txtField('持续至','until',r.until,'','type="date" min="'+esc(state.today)+'"')+'</div>':'')+
   (r.query?txtField('带入对话，发送前可修改','query',r.query,'','maxlength="160"'):'')+'</section>';
  g.focusNext=$('h3',slot);slot.scrollIntoView({block:'nearest'})
 }
 async function enter(g,{question='',target='',save=false}={}){
  const snapshot=g.who;
  let nextUid=snapshot;
  if(save){
   const diff=changes();
   if(!g.profile.configured||Object.keys(diff).length){
    await api('profile',diff,snapshot);
    if(current!==g)return;
    g.written=true
   }
  }else if(!g.profile.configured)nextUid='lin';
  // Do not move the visitor away from an editable form if the refresh fails.
  const next=(g.written||nextUid!==uid)?await api('dashboard',{},nextUid):state;
  if(current!==g||uid!==snapshot)return;
  if(nextUid!==uid){
   uid=nextUid;
   try{localStorage.radarUser=uid}catch{}
   resetLocal();entries={};quickDraft='';resumeId='';heroEffort='auto';weekOffset=0;activeDay=''
  }
  loading++;state=next;entries={...entries,...next.data};
  dismiss();
  if(target)go(target);
  else{render();window.scrollTo(0,g.returnY)}
  markVisit();
  if(question)askDialog(question,false,'','',{});
  else{
   main.focus({preventScroll:true});
   if(g.written)toast('已更新偏好和日报')
  }
 }
 nextActs.guideLeave=()=>run(g=>enter(g));
 nextActs.guideTry=id=>run(g=>enter(g,{question:tasks[+id]?.q||'',target:'today'}));
 nextActs.guideSet=()=>move(1);
 nextActs.guideBack=()=>move(current.step-1);
 forms.intro1=f=>{
  if(current.step!==1||current.busy)return;
  if(current.parsed&&current.major!==f.elements.major.value){
   const parsed=$('#intro2').elements.parsedMajor;
   if(parsed)parsed.value=f.elements.major.value
  }
  current.major=f.elements.major.value;move(2)
 };
 forms.intro2=f=>run(async g=>{
  if(g.step!==2)return;
  const text=f.elements.bio.value.trim();
  if(text&&g.parsed?.source!==text){
   $('button[type=submit] span',f).textContent='正在整理…';
   const r=await api('interpret',{text,online:useAI()});
   if(current===g&&f.isConnected&&text===f.elements.bio.value.trim())showAnalysis(g,text,r);
   return
  }
  if(f.elements.label?.value.trim()&&!f.elements.until.value)throw Error('请选择近期状态的结束日期');
  $('button[type=submit] span',f).textContent='正在打开…';
  await enter(g,{save:true,target:'today',question:f.elements.query?.value.trim()||''})
 });
 return {open,required,dismiss,active:()=>!!current}
})();
