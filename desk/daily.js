'use strict';
const nextActs=Object.create(null), forms=Object.create(null);
const camps=['兴庆校区','雁塔校区','创新港','曲江校区','苏州校区'];
const topics={'教务':'选课考试','生活':'生活服务','场馆':'场馆交通','文体':'文体社团','讲座':'讲座论坛','志愿':'志愿实践','奖助':'奖助学金','交流':'国际交流','科研':'科研项目','保研':'保研','考研':'考研','实习':'实习就业','竞赛':'学科竞赛'};
const tags=(items,selected,name,type='checkbox')=>list(Object.entries(items),([k,v])=>'<label><input type="'+type+'" name="'+name+'" value="'+esc(k)+'" '+(selected.includes(k)?'checked':'')+'><span>'+esc(v)+'</span></label>');
const mapNames=names=>Object.fromEntries(names.map(n=>[n,n]));
const choices=(names,selected,key,type)=>tags(mapNames(names),selected,key,type);
const submit=t=>'<button class="primary" type="submit">'+t+'</button>';
const txtField=(label,k,v='',placeholder='',attr='')=>'<label>'+label+'<input name="'+k+'" value="'+esc(v)+'" placeholder="'+esc(placeholder)+'" '+attr+'></label>';
const splitCampus=p=>p.campus?.split('、')||[];
const aiNotice=()=>state.AI?'使用 '+esc(state.AI)+' · 请勿输入姓名、学号或私人资料':'仅本机匹配和已保存的解读';
let firstRead='',lastRun=null,questionId='',previousQ='',autoForm=false,lastHide='',pickedTab='';
function resetLocal(){firstRead='';lastRun=null;previousQ='';questionId='';askResult=null;lastHide='';pickedTab='';dailyPages.clear();catalog={};inboxTab='全部'}
function markVisit(){if(!campusWelcome.active()&&state.profile.configured&&!firstRead){firstRead=state.profile.lastVisit||state.at;api('visit').catch(()=>{})}}
function getClock(){return new Date(state.at).getTime()}
function identityPane(p){
 return '<div><b>你的身份</b><div class="choices">'+choices(['本科生','硕士生','博士生','其他'],[p.identity],'identity','radio')+'</div></div>'+
 '<label>所在年级<select name="grade"><option value="">暂不填写</option>'+opt(['大一','大二','大三','大四','大五','研一','研二','研三','博一','博二','博三','博四及以上','其他'],p.grade)+'</select></label>'+
 ''+txtField('专业（可选）','major',p.major,'例如软件工程','maxlength="25"')+'<div><b>常去的校区</b> <small>可多选</small><div class="choices">'+choices(camps,splitCampus(p),'campuses')+'</div></div>'
}
function switchUser(){
 dialog('切换体验档案','<p class="muted">档案各自保存偏好、追踪和消息。所有人都可切换，请只使用虚拟资料。</p>'+list(['me','lin','yu'],k=>cmd('switchUser','<span class="avatar '+k+'">'+esc(state.profiles[k]?.slice(-1))+'</span><strong>'+esc(k==='me'?'我的档案':state.profiles[k])+'</strong><small>'+esc(k==='me'?'个性化日报':k==='lin'?'示例 · 软件方向':'示例 · 设计方向')+'</small>'+(k===uid?icon('mark'):icon('right')),'watchlink',k)))
}

nextActs.openWatch=id=>watchItem(state.watches.find(w=>w.items.includes(id))?.id);
nextActs.dismiss=async id=>{lastHide=id;await change('dismiss',{id})};
nextActs.undoDismiss=async id=>{lastHide='';close();await change('undoDismiss',{id},'已撤销收起')};
nextActs.handle=async id=>{close();await change('handle',{id});if(state.profile.handled.includes(id))toastUndo('已标为已处理','undoHandled',id);else toast('已恢复这条通知')};
nextActs.why=id=>{
 const a=get(id),p=state.profile;
 dialog('为什么推荐给我',row(a)+'<div class="note-box">'+list([...new Set([...(a.why||[]),a.aiReason,...(a.reasons||[]),a.feedKind].filter(Boolean))],t=>'<p>'+esc(t)+'</p>')+'</div>'+
 (a.aiFact?.quote?'<h3>对应原句</h3><p>'+esc(a.aiFact.quote)+'</p>':'')+'<p class="muted">类别为「'+esc(a.category)+'」。少看只调整普通推荐，不影响紧急校务和手动追踪。</p>'+
 '<div class="actions">'+cmd('dismissOne','仅这条不适用','secondary',id)+cmd('less','少看此类','secondary',a.category)+cmd('nav','纠正我的资料','text-btn','profile')+'</div>')
};
nextActs.dismissOne=id=>{close();return nextActs.dismiss(id)};
nextActs.less=async category=>{close();await change('less',{category});toastUndo('已减少'+category+'类推荐','restore',category)};
nextActs.restore=category=>change('restore',{category},'已恢复推荐');
nextActs.learnReset=()=>change('learnReset',{},'已清除收起记录与降权偏好');
let swipe=null;
main.addEventListener('touchstart',e=>{let post=e.target.closest('[data-post]');swipe=post&&e.touches.length===1?[post,e.touches[0].clientX,e.touches[0].clientY]:null},{passive:true});
main.addEventListener('touchend',e=>{if(!swipe)return;const [post,x,y]=swipe;swipe=null;
 if(x-e.changedTouches[0].clientX>78&&Math.abs(y-e.changedTouches[0].clientY)<42)nextActs.dismiss(post.dataset.post).catch(fail)
},{passive:true});

const modes={live:'实时网页',local:'本机资料',model:'实时模型',cached:'模型缓存',error:'未完成',pending:'进行中',offline:'离线',rule:'本地规则'};
function pendingInfo(w){
 const rows=state.daily.pendingByWatch?.[w.id]||[];
 if(!rows.length)return '';
 return '<details class="point"><summary>'+rows.length+' 条还缺条件，待确认</summary>'+list(rows,r=>cmd('detail',esc(r.title),'text-btn',r.id)+'<p>'+esc((r.missing||[]).join('、'))+'</p>')+'</details>'
}
function watchView(){
 main.innerHTML='<div class="toolbar"><div class="actions">'+cmd('add',icon('ai',17)+'一句话追踪','primary')+cmd('direct','手动添加','secondary')+'</div>'+cmd('nav','检查信息源','subtle','sources')+'</div>'+
 '<div class="columns">'+(list(state.watches,w=>watchBlock(w))||'<section class="panel">'+blank('把你想留意的事交给交大来信','从临时闭馆到奖助申请，有通知或变化时在这里查看。',cmd('add','添加第一个目标','secondary'))+'</section>')+'</div>'+
 '<p class="muted note">站内提醒保存在共享档案。最近成功检查 '+dateStr(state.summary.last)+'，更多变化见消息中心。</p>'
}
nextActs.direct=()=>watchForm();
function watchForm(w={}){
 watchDraft=w;
 const scope=w.target?get(w.target)?.title:'',f=w.filters||{}, conditional=w.team||w.mentor||w.track||/赛|挑战|队|项目|杯/.test(w.q||'');
 const conditions=w.conditions||[f.solo?'可个人参加':'',f.beginner?'零基础':'',f.free?'免费':'',...(f.extra||[])].filter(Boolean).join('、');
 dialog(w.id?'修改追踪':'确认追踪','<form id="watchForm" class="form"><input type="hidden" name="id" value="'+esc(w.id)+'"><input type="hidden" name="target" value="'+esc(w.target)+'">'+
 (scope?'<div class="hint">追踪这条原文的变动<br>'+esc(scope)+'</div>':'')+txtField('追踪主题','q',w.q,'例如图书馆闭馆、奖学金、讲座','required maxlength="48"')+
 (!scope?'<div class="formpair">'+txtField('校区 / 地点','campus',w.campus||f.campus,'全部')+txtField('时间偏好','when',w.when||(f.weekend?'周末':''),'例如周末')+'</div>'+
 (f.facets?.length?'<label class="check"><input type="checkbox" name="keepFacets" checked>只看'+esc(f.facets.join('、'))+'相关的通知</label>':'')+
 txtField('参与条件','conditions',conditions,'例如零基础、可个人参加、免费','maxlength="110"')+
 '<div class="formpair">'+txtField('开始日期','since',f.since,'','type="date"')+txtField('追踪至（留空则长期）','until',w.until||f.until,'','type="date"')+'</div>'+
 '<label class="check"><input type="checkbox" name="next" '+(w.next?'checked':'')+'>只提醒之后新发布的通知</label>':'')+
 watchOptions(w)+(conditional?'<div class="formpair">'+txtField('队伍人数（可选）','team',w.team||'','','type="number" min="1" max="99"')+'<label>指导老师<select name="mentor">'+opt(['','缺少','已有'],w.mentor)+'</select></label></div>'+txtField('赛道（可选）','track',w.track,'按实际赛事填写'):'')+
 '<small>有实质变化时通知你，临近截止会有站内提醒。尚未找到的事项也会保留。</small>'+submit(w.id?'保存并继续追踪':'确认追踪')+'</form>')
}
forms.watchForm=async (f,a)=>{
 if(a.since&&a.until&&a.since>a.until)throw Error('结束时间须晚于开始时间');
 a.next=!!a.next;
 a.filters={...(watchDraft.filters||{}),since:a.since||'',major:a.major||'',proof:a.proof||'',free:false,solo:false,beginner:false,weekend:false,extra:(a.conditions||'').split(/[，、,]/).map(x=>x.trim()).filter(x=>x&&!/免费|单人|个人可?参加|组队|零基础|初学|新手/.test(x))};
 if(!a.keepFacets||a.q!==watchDraft.q)delete a.filters.facets;
 a.kind=watchDraft.kind||(/竞赛|比赛|大赛|赛事/.test(a.q)?'竞赛':/社会实践|志愿/.test(a.q)?'实践':'');
 a.autoStar=!!a.autoStar;
 a.sourceOnly=!!(a.sourceId&&(watchDraft.sourceOnly||a.q===state.sites[a.sourceId]));
 if(a.filters.maxTeam===2&&/单人|个人/.test(a.conditions))delete a.filters.maxTeam;
 await change('watch',a,'追踪已保存');go('watch')
};
function personalDetails(a){
 if(a.owner)return '<div class="note-box"><b>本档案手动补充 · 仅在当前服务内对照</b>'+matchList(a.related)+'</div>';
 let w=state.watches.find(x=>a.watches.includes(x.id));
 return (a.risk?'<div class="warn">'+esc(a.risk)+'</div>':'')+
 (w?.mentor==='缺少'&&a.gaps.length?'<p class="warn">请先核对指导老师要求。</p>':'')
}
function matchList(result){
 if(!result)return '';
 return list(result.slots,s=>'<p>'+esc(s.label+' '+s.date+' '+clockText(s))+'</p>')+
 (result.matches.length?'<small>相似的公开通知 · 仅按标题匹配，请人工核对是否同一事项</small>'+list(result.matches,r=>'<p>'+docLink(r.url,r.title)+'</p>'+list(r.slots,s=>'<small>'+esc(s.evidence)+'</small>')+(r.different?'<p class="warn">办理日期可能不同，请核对执行单位，优先留意较早时间。</p>':'')):'<p>暂未找到标题相近的公开原文。</p>')
}

function profileView(){
 const p=state.profile,edit=profileTab==='profile',privateTab=profileTab==='personal',less=[...new Set([...p.muted,...p.less])];
 const hidden=[...new Set([...p.hidden,...p.dismissed.map(r=>r.id),...p.handled])];
 main.innerHTML='<div class="layout"><section class="panel settings"><div class="tabs">'+list([['profile','我的资料'],['personal','手动补充'],['hidden','偏好记录']],([k,t])=>cmd('pTab',t,'tab '+(profileTab===k?'selected':''),k))+'</div>'+
 (edit?'<form id="profileForm" class="form">'+identityPane(p)+
 '<div class="formpair">'+list([['name','昵称'],['college','学院'],['house','书院']],([k,t])=>txtField(t,k,p[k],'可选','maxlength="25"'))+'</div>'+
 '<div><b>想留意的事</b><div class="choices">'+tags(topics,p.topics,'topics')+'</div></div>'+
 morePrefs(p)+txtField('兴趣关键词','interests',p.interests,'例如摄影、排球、读书','maxlength="70"')+
 '<label class="check"><input type="checkbox" name="digest" '+(p.digest?'checked':'')+'>每天 08:00 生成站内日报</label>'+
 '<label class="check"><input type="checkbox" name="background" '+(p.background!==false?'checked':'')+'>允许 AI 用所选偏好和公开信息编排日报</label>'+
 '<div class="actions">'+submit('保存偏好')+cmd('restart','重看引导','subtle')+'</div></form>':
 privateTab?'<div class="note">'+cmd('import',icon('photo',16)+'从截图或文字补充','secondary')+'</div>'+list(state.personal,id=>row(get(id))):
 '<h3>已减少的推荐</h3>'+ (list(less,x=>cmd('restore',esc(x)+' · 恢复','filter',x))||'<p class="muted">还没有被降权的类别。</p>')+
 '<p class="muted">7 天内连续收起 3 条同类内容后减少推荐。正常浏览不会影响兴趣。</p>'+cmd('learnReset','重置收起记录和降权','text-btn')+
 '<h3>已处理与收起</h3>'+list(hidden,id=>{const a=get(id);return !a?'':row(a)+(p.handled.includes(id)?cmd('handle','撤销已处理','text-btn',id):p.hidden.includes(id)?cmd('hide','恢复推荐','text-btn',id):cmd('undoDismiss','恢复此条','text-btn',id))}))+'</section>'+
 '<aside class="column"><section class="panel settings"><h3>'+esc(p.name)+' · 共享档案</h3><p>每个档案单独保存追踪、进度与站内消息。</p>'+cmd('switch',icon('swap',16)+'切换档案','secondary')+'</section>'+
 '<div class="panel settings links">'+cmd('temp',icon('clock')+'近期状态 · '+esc(p.temporary.label||'未设置')+icon('right',16),'footlink')+
 cmd('nav',icon('sources')+'信息源管理'+icon('right',16),'footlink','sources')+cmd('nav',icon('saved')+'我的收藏'+icon('right',16),'footlink','saved')+
 cmd('thinkPrefs',icon('ai')+'AI 思考档位'+icon('right',16),'footlink')+(state.shared?'':cmd('searchSettings',icon('search')+'联网搜索设置'+icon('right',16),'footlink'))+
 (state.rehearsal?cmd('replay',icon('play')+'历届通知回放'+icon('right',16),'footlink'):'')+'</div>'+
 '<p class="muted note">共享档案可以自由切换。请勿录入真实姓名、学号和联系方式。只有主动选择「AI 识别」才会把指定图片或文字发给模型。</p></aside></div>'
}
forms.profileForm=async(f,a,d)=>{
 await change('profile',{...a,...prefData(d),campus:d.getAll('campuses').join('、'),topics:d.getAll('topics'),digest:!!a.digest,background:!!a.background},'已更新资料和首页');go('today')
};
nextActs.restart=()=>campusWelcome.open(true);
nextActs.temp=()=>{
 const t=state.profile.temporary;
 dialog('近期状态','<p>备考或离校期间减少非必要活动。重要校务和明确追踪仍会提醒，到期自动恢复。</p><form id="temporary" class="form">'+
 '<div class="actions">'+list(['备考','离校','找实习','写论文'],v=>cmd('preset',v,'filter',v))+'</div>'+
 txtField('最近的安排','label',t.label,'例如备考','required maxlength="24"')+
 txtField('持续到（含当天）','until',t.until||dayAfter(state.today,13),'','type="date" min="'+state.today+'" required')+
 '<div class="actions">'+submit('保存状态')+(t.label?cmd('endTemp','提前结束','secondary'):'')+'</div></form>')
};
nextActs.preset=k=>{$('#temporary').elements.label.value=k};
forms.temporary=async(f,a)=>{await change('profile',{temporary:a},'已启用近期状态');close()};
nextActs.endTemp=async()=>{await change('profile',{temporary:{}},'已恢复日常偏好');close()};
nextActs.searchSettings=()=>dialog('联网搜索设置','<p>先查已收录的公开通知和已登记网站，必要时再查外部公开来源。仅把非官方结果用作线索。</p>'+
 '<div class="hint">开放搜索会把检索词发送给检索服务，请不要在问题中填写私人资料。'+(state.offline?'离线模式下不发起请求。':'')+'</div>'+
 '<h3>DeepSeek 独立搜索 · 可选</h3><p>与 Go 模型分开计费。仅在本次本机服务运行期间有效，所有共享档案共用。'+docLink('https://api-docs.deepseek.com/zh-cn/guides/search/','查看计费说明')+'</p>'+
 (state.offline?'':state.paidSearch?cmd('disableSearch','停用付费搜索并清除本次密钥','secondary'):
 '<form id="paid" class="form"><label>独立搜索凭据<input name="key" type="password" autocomplete="off" placeholder="已配置环境变量时可留空"></label><label class="check"><input type="checkbox" required>我了解独立计费，确认开启本次搜索</label>'+submit('启用独立搜索')+'</form>'));
forms.paid=async(f,a)=>{await change('searchSettings',{enable:true,key:a.key},'已启用独立搜索');f.reset();close()};
nextActs.disableSearch=async()=>{await change('searchSettings',{enable:false},'已停用');close()};
nextActs.compare=async()=>{
 const f=$('#importForm'),d=await api('compare',{title:f.elements.title.value,body:f.elements.body.value});
 if(!f.isConnected)return;
 $('#compareBox',f).innerHTML='<div class="note-box"><b>与官方通知比对</b><p>'+esc(d.dates.join('、'))+'</p>'+matchList(d)+'</div>'
};
forms.importForm=async(f,a)=>{await change('import',{title:a.title,body:a.body,watch:!!a.watch},'已存入共享档案');go('profile',{tab:'personal'})};
