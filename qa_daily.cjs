const {chromium}=require(process.env.CAMPUS_PLAYWRIGHT||'playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url=process.env.CAMPUS_URL;
assert(url && !url.endsWith('8787'));
fs.mkdirSync('qa-output',{recursive:true});
(async()=>{
 const b=await chromium.launch({channel:process.env.CHROME_CHANNEL||'chrome',headless:true,args:['--no-proxy-server']});
 const p=await b.newPage({viewport:{width:1440,height:960},locale:'zh-CN',hasTouch:true});
 const err=[];
 p.setDefaultTimeout(5500);
 p.on('pageerror',e=>{err.push(e.message);console.log('PageError',e.message)});
 p.on('response',r=>{if(r.status()>=400){err.push(r.url());console.log('Error',r.url())}});
 const loc=s=>p.locator(s).first(),click=s=>loc(s).click(),wait=s=>loc(s).waitFor({state:'visible'}),act=a=>click('[data-act="'+a+'"]:visible'),nav=async a=>{if(!await p.locator('[data-act="nav"][data-id="'+a+'"]:visible').count())await act('account');await click('[data-act="nav"][data-id="'+a+'"]:visible')};
 const shot=async n=>{await p.waitForTimeout(180);await p.screenshot({path:'qa-output/'+n+'.png'})};
 const fit=async(w,h)=>{await p.setViewportSize({width:w,height:h});await p.waitForTimeout(150);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'overflow '+w)};
 const close=async()=>p.locator('#overlay').waitFor({state:'hidden'});
 const see=t=>p.getByText(t,{exact:false}).first().waitFor({state:'visible'});
 const ask=async q=>{if(await loc('#quickAsk').isVisible())await click('#quickAsk [type=submit]');else await act('ask');await p.fill('#question textarea[name=q]',q);await click('#question [type=submit]');await wait('#answer .result-lead,#answer .clarification')};
 try{
 await p.goto(url);await wait('[data-act=guideSet]');await shot('welcome');
 await fit(390,844);await shot('welcome390');await fit(1440,960);
 await act('guideSet');await wait('#intro1');await click('[name=identity][value=本科生]');await p.selectOption('[name=grade]','大二');await click('[value=兴庆校区]');await click('#intro1 [type=submit]');
 await wait('#intro2');await click('[name=topics][value=教务]');await click('[name=topics][value=讲座]');await shot('interests');await click('#intro2 [type=submit]');
 await wait('.story');await shot('daily');
 for(const [w,h] of [[360,800],[390,860],[820,1080],[1140,800],[1440,960]]){await fit(w,h);await shot('daily'+w)}
 if(process.env.SCREEN_ONLY)return;
 await act('star');await wait('.bookmark-inline.fav');await act('itemMenu');await act('why');await wait('.note-box');await act('close');
 await act('itemMenu');await act('dismissOne');await wait('.undo-bar');await act('undoDismiss');await p.locator('.undo-bar').waitFor({state:'hidden'});
 await ask('12月12日的四六级考试会停课吗？');await click('.trace summary');await shot('trace');await act('close');
 await ask('帮我盯着本周末兴庆校区零基础的讲座');await wait('[data-act=undoAction]');await shot('auto');await act('undoAction');await wait('[data-act=trackAnswer]');await act('editIntent');
 await wait('#watchForm');assert.equal(await p.locator('#watchForm [name=team]').count(),0);
 await click('#watchForm [type=submit]');await close();if(await loc('#assistant').isVisible())await act('close');await wait('.watchcard');await p.reload();await wait('.watchcard');await act('pause');await see('已暂停');await act('pause');await wait('[data-act=pause][aria-label=暂停]');await act('edit');await wait('#watchForm');await act('close');
 await nav('profile');await act('temp');await act('preset');await click('#temporary [type=submit]');await close();await see('近期状态 · 备考');await act('temp');await act('endTemp');await close();
 await click('[data-act=pTab][data-id=personal]');await act('import');
 if(process.env.CAMPUS_OCR_TEST==='1'){
   const png=await p.evaluate(()=>{
     const c=document.createElement('canvas');c.width=1100;c.height=230;
     const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);
     ctx.fillStyle='#000';ctx.font='48px "Microsoft YaHei"';ctx.fillText('校园通知  学术讲座',50,80);ctx.fillText('开放时间  12月16日  15:00',50,176);
     return c.toDataURL().split(',')[1]
   });
   await p.setInputFiles('[name=shot]',{name:'notice.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')});
   await click('#importForm [data-act=readNotice][data-id=local]');
   await p.locator('#compareBox .note-box').waitFor({timeout:30000});
   assert((await p.inputValue('textarea')).includes('校园通知'));await shot('ocr');
 }
 await p.fill('#importForm [name=title]','四六级考试期间停课');await p.fill('textarea','12月12日课程安排另行通知');await act('compare');await wait('#compareBox .note-box');await shot('matched');await click('#importForm [type=submit]');await close();await wait('.settings .notice');await click('.settings .rowbtn');await see('仅在当前服务内对照');await click('.nf-more summary');await act('remove');await act('confirmRemove');await close();
 await nav('messages');await see('日报');await act('message');await wait('#overlay[open]');await act('close');
 await nav('sources');await wait('.srow');assert.equal(await p.locator('.srow').count(),298);
 await act('account');await act('switch');await click('[data-id=lin]');await wait('.au-cover');await shot('linnew');
 await nav('explore');await p.fill('#filter [name=q]','腾飞杯');await click('#filter button.primary');await see('第38届');await click('.listing .rowbtn');await see('原文对照');await shot('new_detail');await act('close');
 await fit(390,844);await nav('today');await wait('.story .match-strip');await click('.story .au-titleBtn');await wait('.nf-watermark');await click('.nf-more summary');await click('.nf-more [data-act=impact]');await wait('.personal-verdict');await shot('mobile_answer');
 await act('close');await nav('explore');await wait('.smart-entry');await act('smart');await wait('#smartChoices');await act('close');
 await ask('四六级有什么通知吗');await wait('.source-coverage');await click('[data-act=newChat]');await act('historyMenu');await click('#chatArchive .thread-open');await wait('.prior-reply');await act('close');
 for(const k of ['watch','messages','profile','explore','today']){await nav(k);await fit(360,800)}
 assert.deepEqual(err,[]);console.log('PASS onboarding, feed, preference, agent, trace, edit, undo, manual intake, profile, sources, mobile');
 }catch(e){await shot('failednew');throw e}finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1})
