'use strict';
// Xingqing illustrated plates. Only our own vector paths enter the markup.
const CoverArt=(()=>{
const artwork={
cyber:{
 paper:'#edf6f2',ink:'#11594b',hero:'#0a493f',name:'信息安全',
 art:`<path fill="#aedccb" d="M15 113 77 10h111l19 64-46 56z" opacity=".68"/>
 <g fill="none" stroke="#44947f" stroke-width="1.35" stroke-linejoin="round">
 <path d="M6 52h42l13-13h37M27 18h21l9 9h49M19 80h20l11 11h48M35 107h31l5-5h46M131 20l15 15h39M117 89h34l12-12h33M142 52h36l10-10h22"/>
 <g fill="#f5ffef"><circle cx="28" cy="18" r="3"/><circle cx="20" cy="80" r="3"/><circle cx="35" cy="107" r="3"/><circle cx="186" cy="35" r="3"/><circle cx="194" cy="77" r="3"/></g></g>
 <path d="M58 36q28-4 54-21 20 14 51 21l-8 45q-12 23-44 39Q77 106 65 83z" fill="#427967" opacity=".26"/>
 <path d="M58 27q31-3 52-20 21 17 52 20l-6 42q-5 26-46 46Q69 96 64 69z" fill="#0c3f37" stroke="#0b3933" stroke-width="2"/>
 <path d="M64 32q22-2 46-18v94Q78 91 71 70Z" fill="#16836d"/><path fill="#15604e" d="M110 14q22 15 45 18l-6 39q-10 20-39 37z"/>
 <path d="M69 35q22-2 41-16 20 14 40 16l-6 32q-5 19-34 36Q82 86 76 67Z" fill="none" stroke="#d7f7cb" stroke-width="1.6"/>
 <rect x="90" y="48" width="40" height="33" rx="4" fill="#d87c24" stroke="#123c33" stroke-width="2"/><path d="M98 49V39a12 12 0 0 1 24 0v10" fill="none" stroke="#fff6d0" stroke-width="6"/>
 <rect x="90" y="47" width="40" height="29" rx="4" fill="#ffc85b" stroke="#11372d" stroke-width="1.5"/>
 <path d="M96 50h28" stroke="#fffab5" stroke-width="2"/><circle cx="110" cy="59" r="5" fill="#18443e"/><path d="m110 58 4 12h-8z" fill="#18443e"/>
 <path d="m46 61 5 1-5 3-2 6-2-6-6-3 6-1 2-6zm125 24 4 2-4 2-2 4-1-4-5-2 5-2 1-5z" fill="#dc922f"/>`
},
blue:{
 paper:'#eef3fd',ink:'#28558d',hero:'#213e68',name:'程序设计',
 art:`<path d="M29 81 69 8h101l21 47-32 69H45Z" fill="#c5dbf4"/>
 <path d="M18 29h46m-29 7h40m60 65h54m-39 7h28" stroke="#709bc8" stroke-width="1.6" fill="none"/>
 <path d="m28 91 68-27 88 25-63 31z" fill="#769bc9" opacity=".4"/>
 <g stroke="#1b426c" stroke-width="2" stroke-linejoin="round">
 <path d="m61 21 90 8v61L61 78Z" fill="#3d6d9c"/><path d="m61 21 6-4 89 8v59l-5 6V29Z" fill="#a6cdec"/>
 <path d="m67 27 78 7v47L67 72Z" fill="#173d59"/>
 <path d="m61 78 90 12-33 20-91-16Z" fill="#c1e0f5"/><path d="M27 94v5l91 17 33-20v-6l-33 20Z" fill="#527fb4"/>
 <path d="m48 91 18-9 68 9-18 11z" fill="#739dd3"/>
 <path d="m62 86 67 9m-57-11-16 9m27-7-16 9m28-7-16 9m27-8-16 9m28-7-16 9m26-8-15 9" stroke-width="1"/>
 </g><g stroke-linejoin="round" stroke-linecap="round" stroke-width="3.2" fill="none">
 <path d="m94 44-11 7 10 9m23-14 11 10-11 7" stroke="#95e4eb"/><path d="m111 40-11 27" stroke="#ffbd55"/></g>
 <path d="M161 43h24l-9 9 9 3-15 15v-9h-10l7-10h-9Z" fill="#ffcc5b" stroke="#946b33" stroke-width="1.3"/>
 <path d="M35 65h14m-7-7v14m123-57h8m-4-4v8" stroke="#416895" stroke-width="2"/>`
},
tf:{
 paper:'#fff6e4',ink:'#854710',hero:'#804726',name:'创新创业',
 art:`<circle cx="116" cy="65" r="55" fill="#ffdb91"/>
 <path d="M8 85h70m-52 6h72m53-62h40m-30 9h54M9 41h29m-22-4h27" fill="none" stroke="#eab358" stroke-width="1.4"/>
 <path d="M19 111Q34 66 62 94C82 118 14 123 67 69" stroke="#b6672b" stroke-width="2" stroke-dasharray="5 4" fill="none"/>
 <g stroke="#623a23" stroke-linejoin="round" stroke-width="1.8"><path d="M32 47 182 13l-59 86-36-28-20 19 3-28Z" fill="#ea8340"/>
 <path d="m32 47 38 15 112-49z" fill="#fff8e8"/>
 <path d="M70 62 182 13 81 69 67 90Z" fill="#be5529"/>
 <path d="M81 69 182 13 123 99Z" fill="#fffdf3"/>
 <path d="m108 87 15 12 59-86Z" fill="#f2ae45"/>
 <path d="m87 74-20 16 14-21Z" fill="#ffd87b"/></g>
 <path d="m55 18 3 5 6 2-6 2-3 7-2-7-7-2 7-2zm108 61 3 6 7 2-7 2-3 7-2-7-7-2 7-2z" fill="#cd7332"/>`
},
model:{
 paper:'#f7f0fb',ink:'#62417c',hero:'#483257',name:'数字建模',
 art:`<g fill="none" stroke="#cdb8e3" stroke-width="1.3"><path d="M2 83 116 22l96 49M8 101l113-61 89 46M27 111l93-51 71 37M42 55l110 62M74 38l113 60M27 70l83 48M80 120l122-69"/></g>
 <g stroke="#4d3969" stroke-width="1.7" stroke-linejoin="round">
 <path d="m48 71 62-33 64 31-64 37Z" fill="#ece3fa"/><path d="M48 71v10l62 37v-12z" fill="#9f80bf"/><path d="M110 118v-12l64-37v12Z" fill="#655288"/>
 <path d="m80 27 37-17 31 17-34 20z" fill="#e7d7ff"/><path d="M80 27v38l34 20V47z" fill="#ad8ada"/><path d="M114 85V47l34-20v37Z" fill="#745998"/>
 <path d="m57 74 21-10 22 10-23 12z" fill="#b8e5da"/><path d="M57 74v15l20 12V86z" fill="#6faea6"/><path d="m77 86 23-12v15l-23 12z" fill="#3e7678"/>
 <circle cx="147" cy="72" r="19" fill="#f8ad51"/><path d="m42 55 17-34 16 34-17 10Z" fill="#ffdb85"/><path d="m59 21-1 44 17-10z" fill="#e38951"/></g>
 <path d="M134 66q6-10 15-8" stroke="#fff3bd" stroke-width="4" stroke-linecap="round" fill="none"/><path d="M164 18h14m-7-7v14" fill="none" stroke="#956baf" stroke-width="2.4"/>`
},
};
// Inks are deliberately darker than the paper field for small type.
const palette=[
 ['#eaf4f2','#105448','#104339','#479e8a','#a4d9c6','#ffd370'],
 ['#fff5e6','#814317','#713b23','#cf7044','#fed196','#ffcc51'],
 ['#f9edf1','#863250','#682a43','#c45377','#f3b1bd','#fbd185'],
 ['#f0f1fb','#453e85','#3f386f','#8073bc','#c8c3f0','#f5ae5b'],
 ['#edf5fb','#23547e','#143d63','#528bbe','#b2d7ef','#ffbe58'],
 ['#f0f5e9','#415e2a','#304a20','#79a15c','#cee6af','#ffc465']
];
function plate(key,name,p,paths){
 const [paper,ink,hero,primary,pale,sun]=palette[p];
 const colors={d:hero,m:primary,l:pale,g:sun,w:'#fffdf3',n:'none'};
 let art='<g stroke="'+hero+'" stroke-width="2.15" stroke-linecap="round" stroke-linejoin="round">';
 for(const spec of paths.split('|')){
   const color=spec[0],shape=spec.slice(1),fill=colors[color];
   if(shape[0]==='@'){
    const [x,y,r]=shape.slice(1).split(',');
    art+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'"/>';
   }else art+='<path d="'+shape+'" fill="'+fill+'"/>';
 }
 artwork[key]={paper,ink,hero,name,pale,sun,art:art+'</g>'};
}
plate('music','音乐与演出',2,'dM92 75v23l-16 6v4h47v-5l-20-5V75Z|mM66 48h6v7q0 25 27 25t26-25v-7h6v8q0 31-32 31T66 56Z|gM79 34q0-20 20-20t19 20v18q0 20-19 20t-20-20Z|wM85 26q5-11 16-7|nM80 34h12m-12 7h12m-12 7h12m13-14h12m-12 7h12m-12 7h12M86 62h26|mM141 57V22l25-6v33m-25-19 25-6|g@136,57,6|g@161,50,6|nM37 52v13m7-23v33m8-25v18m6-14v10M143 83v9m7-16v22m7-18v12m7-7v5');
plate('read','阅读与写作',1,'mM40 37q42 0 61 13 32-20 61-18l9 61q-37-1-65 13-35-12-67-7Z|wM42 26q38-1 60 17l4 57Q79 83 46 88Z|wM102 43q24-22 55-22l7 61q-33-1-58 18Z|gM131 26l10-2 6 46-7-5-5 7Z|nM57 44q17 1 32 11M59 55q17 1 31 10M61 66q15 1 28 9M114 52l12-7m-11 18 11-7m-10 17 11-7|mM157 89l18-38 7 3-19 39-7 7Z|dM156 100l1-11 6 4Z');
plate('robot','机器人与工程',4,'nM105 17v17|g@105,15,5|mM58 41h96v44H58z|lM69 38q0-8 8-8h58q8 0 8 8v43H69Z|dM76 40h59v28H76Z|g@90,54,5|g@121,54,5|nM101 60q5 5 10 0|mM80 82h52v25H80Z|wM87 88h26v12H87z|g@122,94,4|nM81 88H64L49 75m84 14h15l14-22|lM39 57l8 9 8-6-4-9 11 8-2 11-10 6-10-3Z|lM151 56l8 4 6-9-6-6 13-1 4 11-8 12-11 1Z');
plate('math','数学与建模',3,'wM49 20h108v82H49Z|lM54 25h98v71H54Z|nM62 36h83M62 49h83M62 62h83M62 75h83M81 30v59m18-59v59m18-59v59m18-59v59|wM62 62h83l-5-4m5 4-5 4M99 90V31l-4 5m4-5 4 5|nM60 37C77 92 95 93 110 61S129 21 145 45|g@76,71,5|g@110,61,5|g@138,36,5|gM124 103l40-51 9 6-38 51-15 6Z|mM120 115l4-12 11 6Z');
plate('camera','摄影与影像',4,'dM47 35h25l10-15h34l10 15h31q7 0 7 8v48q0 8-8 8H47q-8 0-8-8V43q0-8 8-8Z|lM40 52h124v36H40Z|gM51 28h16v7H51z|wM86 26h24v6H86z|gM138 41h16v6h-16z|w@101,65,32|m@101,65,25|d@101,65,17|l@94,59,6|w@110,72,3|nM51 63v15m6-15v15m100-60 5-8m4 14 11-4');
plate('flight','航空与无人机',0,'mM81 51 53 37h-8v8l29 17v6L49 85v8h10l23-15h44l24 15h10v-8l-25-17v-6l29-17v-8h-8l-28 14Z|wM72 50l18-12h31l17 12-6 30H77Z|gM89 51h33l-4 16H93Z|dM34 35h30l-5 5H39ZM143 35h32l-5 5h-22ZM32 83h32l-6 5H37ZM143 83h32l-6 5h-21Z|nM49 27v7m110-7v7M49 77v5m110-5v5M84 80l-6 20h-8m55-20 6 20h8|mM94 80h22v17H94z|w@105,89,6|nM77 25q27-24 54 0m-44 4q17-14 35 0');
plate('art','艺术与设计',2,'lM113 19q-33-14-59 9-25 21-8 55 19 31 53 19 17-6 7-18-11-18 13-17 43 5 36-21-5-21-42-27Z|w@82,78,10|m@59,53,8|g@79,31,8|d@107,33,7|w@132,46,7|gM113 93l52-70q10-7 9 6l-44 72Z|mM116 89q-13-2-15 12-1 7-12 9 32 11 41-9Z|nM123 83l12 10');
plate('sport','体育运动',1,'g@102,63,49|nM62 36q40 39 90 48M72 98q28-60 69-62M79 19q3 34-25 47m98-12q-29 31-33 55M40 46H19m26 10H31m110 42h39m-14-10h22|wM140 88l8-18 15 2q5 24 29 23l2 9h-54z|mM137 101h58v7h-58z|nM154 82l10-3m-5 10 10-4m-3 9 9-5');
plate('practice','社会实践',5,'lM32 92 70 36l39 55 27-65 46 68Z|wM50 66l20-30 21 30-17-6-6 8-7-9Zm72-5 14-35 23 34-14-2-6 5-5-8Z|g@103,29,13|mM36 96q29-28 65-14t78-2v23H36Z|wM90 104q34-14 12-22l8-3q31 12 4 25Z|nM62 87V59|gM63 58l29 5-29 11Z|nM120 21l6-7m-22-3V5m-19 9-6-6');
plate('volunteer','志愿公益',2,'mM103 80Q43 46 71 23q15-14 32 7 18-21 34-7 26 26-34 57Z|wM98 105 65 91 44 55q-2-9 6-7l23 26q-9-17-1-18l25 24Zm12 0 33-14 21-36q2-9-6-7l-23 26q9-17 1-18l-25 24Z|gM74 104l7-13 25 10-6 13Zm61 0-7-13-25 10 7 13Z|nM61 38 48 34m10-4-7-8m98 17 13-5m-12-4 8-8');
plate('exchange','交流与留学',4,'l@103,66,44|nM62 52h82M62 78h82M59 65h88M103 22v87M103 22Q66 64 103 109m0-87q38 44 0 87|gM124 46 91 24l8-3 38 13 24-15q17-4 7 8l-23 17 2 37-7 5-9-31-12 6-3 14-5 3-6-19Z|wM38 44q1-11 10-10 9-15 18 1 10-2 10 9ZM121 102q3-12 13-10 13-20 24 0 13-4 15 10Z');
plate('award','奖助资助',1,'mM72 70l-15 39 21-7 10 12 19-42ZM109 81l16 33 9-15 22 7-24-42Z|w@104,51,42|g@104,51,34|nM104 24l9 18 20 3-15 15 4 18-18-9-18 9 4-18-15-15 20-3Z|nM45 57l8 2m-4-19-12-4m121 23 11-3m-16-14 13-8');
plate('career','实习与就业',4,'lM38 94h136V41h-30V23h-29v42H77V33H49v34H38Z|nM151 55h13m-13 11h13m-13 11h13M56 45h12m-12 9h12m64-20h-9m9 9h-9M84 59V46h36v13|mM59 55h87v52H59Z|wM59 55h87v18l-41 14-46-14Z|gM96 76h15v12H96Z|nM49 108h113');
plate('ai','人工智能与黑客松',3,'nM71 14v13m20-13v13m26-13v13m20-13v13M71 97v13m20-13v13m26-13v13m20-13v13M43 42h19M43 62h19M43 82h19m84-40h19m-19 20h19m-19 20h19|dM62 25h85v75H62Z|lM66 22h77v72H66Z|wM76 32h57v52H76Z|nM83 68l11-24 13 26m-20-10h15m11-16h12m-6 0v25m-6 0h12|g@149,23,9|g@43,62,4|g@165,82,4');
plate('research','科研与实验',0,'wM69 19h37v8h-8v23l27 44q6 12-6 12H55q-10 0-5-11l26-45V27h-7Z|mM63 74q8-10 26-4t21 0l15 24q6 12-6 12H55q-10 0-5-11Z|nM77 38h10m-10 9h6m45-17h29|g@85,88,6|w@73,96,3|lM131 29h22v65q-11 24-22 0Z|gM131 58h22v36q-11 24-22 0Z|nM131 74h7m-7 8h5|g@119,14,5|w@44,58,7');
plate('talk','讲座论坛',0,'wM37 18h126v63H37Z|mM33 15h134v8H33ZM34 79h131v7H34Z|nM100 87v15m-29 7 29-7 29 7|lM50 39h13v27H50Z|mM68 50h14v16H68Z|gM87 33h15v33H87Z|nM112 41h36m-36 11h19|g@149,67,12|dM128 104q4-29 21-29t24 29Z|nM134 82l-14-6-12-15');
plate('graduate','升学深造',3,'mM65 45v33q40 24 79 0V45Z|wM40 42l65-28 64 28-64 29Z|lM40 42v6l65 28 64-28v-6l-64 29Z|gM56 47v30l-5 14h11l-4-14V47Z|nM56 47l49-6|g@105,41,4|wM74 92l73-12 5 18-74 13Z|gM103 86l11-2 4 19-1 8-7-7-4 8Z');
plate('language','语言与辩论',4,'lM44 23h78v53H85L65 93l4-17H44Z|nM55 39h45M74 28v11M92 39Q81 58 59 64M65 44q12 15 29 19|wM102 51h63v42h-13l4 15-23-15h-31Z|mM118 84l11-25h6l11 25h-6l-3-7h-12l-2 7Z|wM128 72l4-8 3 8Z|g@155,35,8');
plate('nature','环保与自然',5,'lM108 98Q40 91 45 27q60 23 63 71Z|mM103 104Q83 36 165 13q9 71-62 91Z|nM56 41l51 62 42-70M81 52l5 24-23-5m74-27-2 14 15-4m-30 9v19l22-6M103 97l-7 14|g@97,25,12');
plate('health','健康与心理',2,'mM105 110Q22 55 53 26q23-22 52 6 29-28 52-6 31 29-52 84Z|wM33 61h44l8-23 13 42 12-24 6 6h63v5h-66l-2-2-14 28-14-40-3 14H33Z|gM145 9h9v10h10v9h-10v10h-9V28h-10v-9h10Z');
plate('prize','综合竞赛',1,'gM68 28H44q0 48 42 42Zm72 0h23q0 48-39 42Z|wM65 35H52q4 19 21 24Zm77 0h13q-4 19-21 24Z|gM67 19h74q-1 46-31 57v16h17v9H81v-9h16V76Q68 65 67 19Z|dM75 100h58v9H75Z|wM104 30l6 11 13 2-10 9 3 13-12-7-12 7 3-13-10-9 13-2Z|nM33 12l7 8m132-4 9-6M36 78l8 4m127-7 7-4');
plate('campus','校园文化',0,'lM44 53h119v49H44Z|wM36 46l67-26 68 26v8H36Z|nM72 45h62M55 66h11v12H55Zm87 0h11v12h-11Z|mM78 102V79q0-20 26-20t26 20v23Z|wM85 102V79q0-14 19-14t19 14v23Z|gM102 21V4l19 4-19 6Z|nM33 102h142m-144 6h148M103 67v35|mM39 93q-25-4-10-29 7-11 14 3t-4 26Zm132 0q-25-4-10-29 7-11 14 3t-4 26Z');
function render(key,num=0){
 const a=artwork[key];if(!a)return '';
 const k=[0,1,2].includes(num)?num:0;
 const wash=a.pale||a.paper,sun=a.sun||'#e9b55d';
 const field=[
 '<circle cx="108" cy="63" r="54"/><path d="M9 90h39l-17 11H6Zm145-63h48l-7 9h-56Z"/>',
 '<path d="M6 94 39 29 172 5l31 62-42 40-128 11Z"/><circle cx="53" cy="16" r="7"/>',
 '<path d="M27 13h155v95H27Z" transform="rotate(6 105 63)"/><path d="M7 51h21v17H7Z"/>'
 ][k];
 const lines=[
 '<path d="M25 54h17M162 90h19M35 38l9-11m120 10 15-9"/>',
 '<path d="M34 11v16m-8-8h16m131 77v14m-7-7h14M10 83h27"/>',
 '<path d="M20 91q74-51 165-73M9 70Q87 22 191 47m-99 64q47-4 92-20"/>'
 ][k];
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 126" focusable="false" aria-hidden="true" width="210" height="126"><g fill="'+wash+'" opacity="'+(a.pale?'.62':k?'.42':'0')+'">'+field+'</g><g fill="none" stroke="'+a.ink+'" stroke-opacity=".52" stroke-width="1.4">'+lines+'</g><path fill="'+sun+'" d="m37 23 3 6 7 3-7 2-3 7-2-7-7-2 7-3zm133 52 2 5 5 2-5 2-2 5-2-5-5-2 5-2z"/><g transform="rotate('+[0,-7,6][k]+' 105 63)">'+a.art+'</g></svg>'
}
// Functional notices use a quieter two-tone relief, never a fabricated publicity image.
// Every path is local. Neither notice text nor a model response is interpolated into SVG.
const seals={
 book:'<path d="M14 29Q41 19 64 34Q87 19 114 29L114 98Q87 88 64 103Q41 88 14 98Z"/><path class="edge" d="M14 90Q42 80 64 95Q86 80 114 90V98Q87 88 64 103Q41 88 14 98Z"/><path class="line" d="M64 35V94M26 44Q40 40 53 47M26 56Q40 52 53 59M26 68Q40 64 48 68M76 60Q91 53 103 56M76 72Q86 67 95 67"/><path class="edge" d="M85 26V49L92 43L99 47V24Z"/>',
 calendar:'<rect x="18" y="24" width="94" height="85" rx="12"/><rect x="18" y="18" width="94" height="84" rx="12"/><path class="edge" d="M18 44V30Q18 18 30 18H100Q112 18 112 30V44Z"/><path class="line" stroke-width="8" d="M41 10V28M89 10V28"/><path class="line" stroke-width="5" d="M35 60h4m14 0h4m14 0h4m14 0h4M35 79h4m14 0h4"/><circle cx="89" cy="86" r="23"/><path class="line" d="m78 85 8 8 15-17"/>',
 exam:'<rect x="26" y="20" width="76" height="97" rx="9"/><rect x="22" y="15" width="76" height="96" rx="9"/><rect class="edge" x="41" y="10" width="38" height="14" rx="6"/><path class="line" d="m34 42 5 5 10-12m-15 27 5 5 10-12m10-13h24M59 62H73M35 85H58"/><path class="edge" d="m69 99 3-16 38-39 10 10-38 39Z"/><path class="line" d="m73 83 9 10m20-40 10 10"/>',
 school:'<path d="M18 105V47L64 20 110 47V105Z"/><path class="edge" d="M9 46 64 13 119 46V53H9Z"/><path class="line" d="M33 64V93M48 64V93M80 64V93M95 64V93M14 100H114M7 109H121"/><circle cx="64" cy="35" r="6" fill="white"/>',
 scroll:'<path class="edge" d="M24 32Q24 16 41 16H103Q115 16 115 35H43V89Q43 110 28 110Z"/><path d="M38 16H101Q89 16 89 31V95Q89 110 74 110H24Q35 110 35 95V32Q35 16 38 16Z"/><path d="M15 89H68Q68 106 78 110H31Q15 110 15 89Z"/><path class="line" d="M49 37H75M49 51H75M49 65H64"/><path class="edge" d="m92 83 2 30 10-10 11 6-8-32Z"/><circle cx="97" cy="72" r="16"/>',
 bell:'<circle class="edge" cx="64" cy="97" r="15"/><path class="line" d="M64 12V21M20 22 9 44M108 22 119 44"/><path d="M13 91Q27 80 27 56A37 37 0 0 1 101 56Q101 80 115 91V96H13Z"/><path class="line" d="M40 52Q41 38 55 34M20 86H108"/>',
 bus:'<rect class="edge" x="24" y="86" width="19" height="27" rx="6"/><rect class="edge" x="85" y="86" width="19" height="27" rx="6"/><rect x="18" y="13" width="92" height="86" rx="15"/><rect class="edge" x="28" y="34" width="72" height="33" rx="5"/><path class="line" d="M64 36V65M48 24H80M31 83H40M88 83H97M9 43V57M119 43V57"/>',
 wifi:'<path d="M6 43Q64-9 122 43L112 56Q64 15 16 56ZM27 67Q64 35 101 67L91 80Q64 58 37 80Z"/><circle class="edge" cx="64" cy="95" r="13"/>',
 bolt:'<path class="edge" d="M77 9 22 76 57 76 48 120 108 49 73 49Z"/><path d="M73 6 18 71 53 71 44 115 104 44 69 44Z"/><path class="line" d="M17 36 28 40M104 80 117 86M95 95 100 106"/>',
 drop:'<path d="M64 10Q24 53 24 76A40 40 0 0 0 104 76Q104 53 64 10Z"/><path class="line" d="M37 77Q39 98 60 101M94 14V36M83 25H105"/>',
 cap:'<path d="M29 55V89Q62 113 99 89V55Z"/><path class="edge" d="M8 49 64 21 120 49V57L64 84 8 57Z"/><path d="M8 49 64 21 120 49 64 76Z"/><path class="line" d="M64 48 17 69V96"/><circle class="edge" cx="17" cy="101" r="6"/>',
 briefcase:'<path class="line" stroke-width="9" d="M45 36V21Q45 15 51 15H77Q83 15 83 21V36"/><rect x="12" y="32" width="104" height="76" rx="11"/><path class="edge" d="M12 45Q12 32 25 32H103Q116 32 116 45V60Q64 84 12 60Z"/><rect x="54" y="60" width="20" height="23" rx="4"/><path class="line" d="M22 98H106"/>',
 globe:'<circle cx="64" cy="64" r="50"/><ellipse class="line" cx="64" cy="64" rx="22" ry="50"/><path class="line" d="M15 64H113M23 37Q64 49 105 37M23 91Q64 79 105 91"/><path class="edge" d="M74 50 119 16 104 67 95 47Z"/>',
 award:'<path class="edge" d="M21 118 40 59 74 72 55 120 42 102ZM107 118 88 59 54 72 73 120 86 102Z"/><circle cx="64" cy="47" r="40"/><circle cx="64" cy="47" r="31"/><path class="edge" d="M64 23 71 38 88 40 76 52 79 69 64 61 49 69 52 52 40 40 57 38Z"/>',
 plus:'<path class="edge" d="M50 18H85V50H117V85H85V117H50V85H18V50H50Z"/><path d="M45 12H80V44H112V79H80V111H45V79H13V44H45Z"/>'
};
const tints={
 sky:['#edf4fc','#d9e9fb','#214e77','#4a82b7'],
 iris:['#f2effc','#e1dcf8','#4d417b','#806cb4'],
 jade:['#eaf6f2','#d1ebe2','#1d584b','#398572'],
 sand:['#fcf4e6','#f8e4c3','#764621','#b27b36'],
 rose:['#fdf0ee','#f7d9d1','#803c36','#be655c'],
 lake:['#ebf6f7','#cde9ed','#245660','#408b99']
};
const subjects=[
 [/停网|断网|校园网|网络|系统维护|服务中断/,'wifi','lake'],[/停水|供水|断水/,'drop','sky'],
 [/停电|断电|用电|供电|停气|供暖|停暖/,'bolt','sand'],[/校车|班车|通行|公交|交通管制/,'bus','jade'],
 [/停课|调课|选课|教材|教室|图书|借阅|课表/,'book','sky'],[/期末教学|教学安排|校历|日程|放假|开学|假期|值班|时间安排/,'calendar','iris'],
 [/考试|四[、和]?六级|考场|补考|缓考|成绩|监考|准考证|考核/,'exam','iris'],
 [/学位|毕业|招生|推免|升学|答辩|研究生招生/,'cap','sky'],[/资助|评优|荣誉|奖|比赛|大赛|竞赛/,'award','sand'],
 [/招聘|就业|校招|实习|宣讲|求职/,'briefcase','lake'],[/出国|留学|交换生|访学|国际交流/,'globe','sky'],
 [/体检|医院|医疗|健康|心理|急救/,'plus','rose'],[/报名|申报|申请|征集|学籍|公示|名单|材料|报销|缴费|登记|审核|证书|证明/,'scroll','sand'],
 [/预警|提醒|防范|调整|更正|取消|变更/,'bell','lake'],
 [/教学|课程|教务|阅读|培训|学习/,'book','sky'],[/学校|校园|校区|书院|宿舍|后勤/,'school','jade']
];
function imprint(a){
 const match=t=>subjects.find(([re])=>re.test(t||''));
 const title=String(a.title||'').replace(/(?:的通知|通知|公告)$/,'');
 const hit=match(title)||match(a.subsection);
 if(!hit)return null;
 const [,glyph,color]=hit;
 const [paper,pale,hero,accent]=tints[a.urgent?'rose':color];
 return {glyph,themeArt:{paper,pale,ink:hero,accent},shade:hero,photo:''}
}
function relief(c){
 const glyph=seals[c.glyph]||seals.school;
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 208 148" width="208" height="148" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">'+
 '<g transform="translate(106 74) rotate(-14) skewX(-4) scale(1 .90) translate(-64 -64)" stroke-width="3.8">'+
 '<g class="cf-shadow" transform="translate(2 8)">'+glyph+'</g><g class="cf-face">'+glyph+'</g></g>'+
 '<path opacity=".46" stroke-width="1.8" d="M25 97h10m-5-5v10m136-71h12m-6-6v12m-7 76h7m-3.5-3.5v7"/>'+
 '<path opacity=".36" stroke-width="1.5" d="m21 64 18-5m-12 11 9-2.5m130 18 23-6m-21 12 11-3"/></svg>'
}
return {all:artwork,render,imprint,relief,has:key=>Object.hasOwn(artwork,key)};
})();
