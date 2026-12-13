'use strict';
// The server selects a whitelisted illustration. Rendering it never calls the model.
const coverNarrow=matchMedia('(max-width:767px)');
const dailyPages=new Map();
const feedPageKey=()=>[uid,state.today,pickedTab].join('|');
let visibleFeed=[],currentFeedPage=0;
const pageSize=()=>coverNarrow.matches?3:4;
// Pure CSS is the final layer. Keep it independent of the optional illustration library.
const paperPresets=[
 ['celadon','青瓷纯色','#e7f3ef','#194e44'],
 ['oat','麦芽纯色','#f8efdf','#6b4925'],
 ['rule','远山细斜纹','#ebf2fa','#254e76'],
 ['dot','丁香点阵','#f0edfa','#534479'],
 ['grid','湖蓝方格纸','#e9f4f6','#265864'],
 ['wave','杏色水波纹','#fbeee7','#784835']
];
const artLoaded=()=>typeof CoverArt!=='undefined'&&typeof CoverArt.imprint==='function';
function paperOf(a){
 let code=0;
 for(const ch of String(a.id||a.title||''))code=(Math.imul(code,31)+ch.codePointAt(0))>>>0;
 const n=Number.isInteger(a.paperVariant)&&paperPresets[a.paperVariant]?a.paperVariant:code%paperPresets.length;
 const [stock,name,paper,ink]=paperPresets[n];
 const shade=a.urgent?'#873929':ink;
 return {stock,name,themeArt:{paper:a.urgent?'#fcedea':paper,ink:shade},shade,photo:''}
}
function backgroundOf(a){
 if(!artLoaded()||a.owner||Number.isInteger(a.paperVariant)||/名单|公示|成绩排名|学号|个人信息|身份证|通讯录|处分|奖惩|拟录取|花名册|资格审查结果|答辩公告表/.test(a.title))return paperOf(a);
 return CoverArt.imprint(a)||paperOf(a)
}
const paperClass=c=>c.stock?' cf-paper cf-'+c.stock:c.glyph?' cf-stamp':'';
function coverOf(a){
 const c=a?.cover;
 if(!c||a.owner||a.urgent||!artLoaded()||!CoverArt.has(c.theme))return null;
 const theme=CoverArt.all[c.theme];
 const photo=/^[0-9a-f]{64}$/.test(c.photo||'')&&/^#[0-9a-f]{6}$/i.test(c.tint||'')&&/^https:\/\//.test(c.origin||'');
 return {...c,themeArt:theme,photo:photo?c.photo:'',shade:photo?c.tint:theme.hero}
}
function wsCover(c){
 const t=c.themeArt;
 return '--cf-field:'+t.paper+';--cf-text:'+t.ink+';--cf-dark:'+c.shade+';--cf-backup:'+(t.hero||c.shade)+(c.glyph?';--cf-tint:'+t.pale+';--cf-stamp:'+t.accent:'')
}
const coverImage=(c,large=false)=>{
 if(c.stock)return '<span class="cf-paperPrint" aria-hidden="true"></span>';
 const svg=c.glyph?CoverArt.relief(c):CoverArt.render(c.theme,c.variant);
 return '<span class="cf-image">'+svg+(c.photo?'<img alt="" loading="lazy" decoding="async" src="/covers/'+c.photo+'/'+(large?'full':'thumb')+'.jpg">':'')+'</span>'
};
document.addEventListener('error',e=>{
 const el=e.target;
 if(!el.matches?.('img[src^="/covers/"]'))return;
 const shell=el.closest('.cf-photo');
 if(shell){
  shell.classList.remove('cf-photo');
  shell.classList.add('cf-missing');
  const source=shell.querySelector('.cf-credit');
  if(source)source.textContent='图片暂时无法载入，已切换为主题插画';
  const expand=shell.querySelector('[data-act=coverFull]');
  if(expand)expand.hidden=true
 }
 el.remove()
},true);
function coverTiny(a){
 const c=coverOf(a)||backgroundOf(a);
 return '<span aria-hidden="true" class="cf-mini'+(c.photo?' cf-photo':'')+paperClass(c)+'" style="'+wsCover(c)+'">'+coverImage(c)+'</span>'
}
function coverTitle(a){
 const t=subject(a).replace(/^组织(?:开展|参加|举办)|^举办(?:西安交通大学)?/,'')
  .replace(/(?:开展)?报名工作的通知$|报名工作$|报名通知$|的通知$/,'').replace(/[-—]西安交大科技在线$/,'').trim();
 return t||a.title
}
function coverMeta(a,when,source){
 const updated=firstRead&&(a.updated||a.seen)>firstRead;
 const tag=a.urgent?'紧急提醒':a.change?'有变化':a.active?'正在追踪':a.subsection||a.feedKind||a.category||'校园通知';
 const due=when||a.risk||source;
 return '<div class="au-meta cf-meta"><b>'+esc(tag)+'</b>'+(due?'<span class="cf-time'+(when&&Number.isFinite(a.remain)&&a.remain<=1?' cf-due':'')+'">'+esc(due)+'</span>':'')+(updated?'<span class="au-fresh">新</span>':'')+'</div>'
}
function feedRow(a){
 const c=coverOf(a),title=coverTitle(a),source=srcName(a),when=a.nextSlot?.date?fmt(a):'';
 const ink=c||backgroundOf(a);
 const tone=c?' cf-art'+(c.photo?' cf-photo':''):paperClass(ink)+(a.urgent?' cf-alert':'');
 const picture=c?cmd('detail',coverImage(c),'cf-thumb',a.id,'tabindex="-1" aria-label="查看'+esc(title)+'的详情"'):
    (ink.stock?coverImage(ink):'<span class="cf-press" data-glyph="'+ink.glyph+'" aria-hidden="true">'+coverImage(ink)+'</span>');
 const match=storyStrip(a);
 const pinned=singleWatch(a);
 let desc=a.change||a.impact||a.aiReason||a.aiFact?.quote||a.reasons?.join(' · ')||'';
 if(when&&desc.includes(a.nextSlot.date)&&/^(报名|提交作品|选课|申请|作品申报|材料提交)\s*[·：:]/.test(desc))desc=a.aiReason||'';
 if(desc===title||desc===a.title||desc===a.risk||(match&&(!a.change||desc===a.requirements)))desc='';
 desc=desc.replace(/^[一二三四五六七八九十]+、(?=.{2,9}[：:])/,'');
 const info=desc?'<p class="au-desc" title="'+esc(desc)+'">'+esc(desc.slice(0,140))+(desc.length>140?'…':'')+'</p>':'';
 const risk=when&&a.risk?'<span class="au-risk">'+esc(a.risk)+'</span>':'';
 const meta=coverMeta(a,when,source);
 const src=(when||a.risk)?'<span class="cf-from" title="'+esc(source)+'">'+esc(source)+'</span>':'';
 return '<article class="au-row story cf-row'+tone+'" data-post="'+esc(a.id)+'" style="'+wsCover(ink)+'">'+
   picture+'<div class="cf-body">'+meta+
   cmd('detail',esc(title),'au-titleBtn',a.id,'title="'+esc(a.title)+'"')+info+
   (match||risk?'<div class="au-conditions">'+risk+match+'</div>':'')+'</div>'+
   '<div class="au-actions cf-tools">'+src+(a.owner?cmd('detail',icon('file',16)+'原文对照','au-action',a.id):
   cmd('askDoc',icon('reply',16)+'问这条','au-action au-askAbout',a.id))+
   cmd('trackDoc',icon(pinned?'mark':'plus',16)+(pinned?(pinned.paused?'已暂停':'已追踪'):'追踪这条'),'au-action'+(pinned?' au-marked':''),a.id,'title="'+(pinned?'管理单条追踪':'置顶这条通知，变更时在消息中心提醒')+'"')+
   '<span class="au-utils">'+saveButton(a)+cmd('itemMenu',icon('more',18),'au-bare au-dots',a.id,'title="更多操作" aria-haspopup="dialog" aria-label="更多操作，'+esc(title)+'"')+'</span></div>'+
   '<div class="impact-here" data-impact="'+esc(a.id)+'" aria-live="polite"></div></article>'
}
function paintFeed(rows){
 visibleFeed=rows;
 const width=pageSize(),total=rows.length,pages=Math.ceil(total/width),key=feedPageKey();
 const page=Math.max(0,Math.min(pages-1,dailyPages.get(key)||0));
 currentFeedPage=page;
 dailyPages.set(key,page);
 const start=page*width;
 const urgent=rows.slice(0,start).filter(a=>a.urgent);
 const bar=urgent.length?'<div class="cf-pinned">'+list(urgent.slice(0,1),a=>cmd('detail',icon('clock',16)+'<span>'+esc(coverTitle(a))+'</span>'+icon('right',15),'cf-alertLink',a.id))+
    (urgent.length>1?cmd('feedPage','还有 '+(urgent.length-1)+' 条紧急提醒','text-btn','0'):'')+'</div>':'';
 const arrow=back=>cmd('feedPage',back?icon('left',16)+'上一页':'下一页'+icon('right',16),'cf-turn',String(page+(back?-1:1)),(back?page===0:page+1>=pages)?'disabled':'');
 const nav=pages>1?'<nav class="cf-pages" aria-label="日报翻页"><span>共 '+total+' 条</span><div>'+arrow(true)+'<b aria-live="polite"><span class="sr-only">第</span>'+(page+1)+' <em>/</em> '+pages+'<span class="sr-only">页</span></b>'+arrow(false)+'</div></nav>':'';
 return bar+'<div class="au-feed">'+list(rows.slice(start,start+width),feedRow)+'</div>'+nav+
  (!total?blank(pickedTab?'这里还没有动态':'今天的内容已看完','仍会为你留意新的变化。',cmd('nav','发现更多通知','secondary','explore')):
   page===pages-1?'<div class="au-finish">'+cmd('nav','浏览全部通知'+icon('right',13),'text-btn','explore')+'</div>':'')
}
nextActs.feedPage=id=>{
 const n=Number(id);
 if(!Number.isInteger(n)||n<0||n*pageSize()>=visibleFeed.length)return;
 const area=$('#coverPages');
 if(!area)return;
 dailyPages.set(feedPageKey(),n);
 area.innerHTML=paintFeed(visibleFeed);
 const title=$('.au-listHead h2');
 title.setAttribute('tabindex','-1');
 title.setAttribute('aria-label','我的日报，第 '+(n+1)+' 页，共 '+Math.ceil(visibleFeed.length/pageSize())+' 页');
 title.focus({preventScroll:true});
 if(title.getBoundingClientRect().top<0)title.scrollIntoView({block:'start',behavior:'instant'})
};
coverNarrow.addEventListener('change',e=>{
 for(const [key,page] of dailyPages)dailyPages.set(key,Math.floor(page*(e.matches?4:3)/pageSize()));
 if($('#coverPages')&&view==='today'&&!$('.impact-here:not(:empty)'))$('#coverPages').innerHTML=paintFeed(visibleFeed)
});
main.addEventListener('click',e=>{
 const row=e.target.closest('.cf-row');
 if(!row||e.target.closest('button,a,summary,details,input,select,textarea,.impact-here')||window.getSelection()?.toString())return;
 const title=$('.au-titleBtn',row);title.focus({preventScroll:true});title.click()
});
function coverHeader(a){
 const c=coverOf(a);
 if(!c)return '';
 const caption=c.photo?'原文配图':c.picked==='ai'?'AI 选配插画':c.picked==='manual'?'指定插画':'主题插画';
 const when=a.nextSlot?.date?fmt(a):a.status||'';
 return '<div class="cf-panel'+(c.photo?' cf-photo':'')+'" style="'+wsCover(c)+'">'+
 '<div class="cf-hero"><div class="cf-heroCopy"><span>'+esc(c.label)+'</span><h2 class="doc-title">'+esc(coverTitle(a))+'</h2>'+
 (when?'<p>'+esc(when)+'</p>':'')+'</div><div class="cf-heroPic">'+coverImage(c,true)+'</div></div>'+
 '<div class="cf-by"><span class="cf-credit">'+esc(srcName(a))+' · '+caption+'</span>'+
 (c.photo?docLink(c.origin,'图片来源')+cmd('coverFull','看完整图','cf-edit',a.id):'')+'</div></div>'
}
nextActs.coverFull=id=>{
 const a=get(id),c=coverOf(a);
 if(!c?.photo)return;
 dialog('原文配图','<div class="cf-full cf-photo" style="'+wsCover(c)+'">'+coverImage(c,true)+'<p class="cf-credit">以最新通知正文中的时间和条件为准。</p></div><div class="actions">'+cmd('detail','返回通知','secondary',id)+docLink(c.origin,'打开来源')+'</div>','cf-viewer')
};
nextActs.coverManage=id=>{
 if(state.shared)return;
 const a=get(id),c=a?.cover||{};
 dialog('调整配图','<p class="muted">选择底纹或插画后会锁定这条通知的样式。恢复自动选择后，将重新检查可用图片。</p><div class="actions">'+
 cmd('coverSet','恢复自动选择','primary',id+'|auto|0')+cmd('detail','返回通知','text-btn',id)+'</div>'+
 '<div class="cf-library"><section><b>无图标底纹</b><div>'+list(paperPresets,([stock,name],i)=>{
   const ink=paperOf({paperVariant:i});
   return cmd('coverSet',coverImage(ink)+'<span>'+name+'</span>','cf-swatch'+paperClass(ink),id+'|plain|'+i,'aria-pressed="'+(a?.paperVariant===i)+'" style="'+wsCover(ink)+'"')
 })+'</div></section>'+list(Object.entries(artLoaded()?CoverArt.all:{}),([key,item])=>'<section><b>'+esc(item.name)+'</b><div>'+list([0,1,2],v=>cmd('coverSet',CoverArt.render(key,v),'cf-choice',id+'|'+key+'|'+v,'aria-label="'+esc(item.name)+'，样式 '+(v+1)+'" aria-pressed="'+(c.theme===key&&c.variant===v)+'" style="background:'+item.paper+'"'))+'</div></section>')+'</div>','cf-viewer')
};
nextActs.coverSet=async value=>{
 if(state.shared)return;
 const [id,theme,n]=value.split('|');
 await api('setCover',{id,theme,variant:Number(n)});await sync();await detail(id)
};
