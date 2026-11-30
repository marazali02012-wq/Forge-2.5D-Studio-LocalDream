import fs from 'node:fs';
const [file='Forge_R70_34_Studio.html']=process.argv.slice(2);
let h=fs.readFileSync(file,'utf8');
function replace(a,b){if(!h.includes(a))throw Error('Missing UI anchor: '+a);h=h.replace(a,b)}
replace('parts=sourceParts("knight");selected=0;ui();refresh();','parts=[];selected=-1;ui();refresh();');
replace('<header><b>FORGE R70.34</b>','<header><b>FORGE R70.34 <small>CANLI M2</small></b>');
replace('<div id="headerTools">','<div id="headerTools"><button id="cleanLive">Resimden 3D üret</button><button id="cleanImport">GLB aç</button><button id="cleanRig">Animasyon aç</button>');
replace('<section><canvas id="view">','<section><div id="cleanEmpty"><strong>Boş çalışma alanı</strong><span>Resimden 3D üret veya GLB aç.</span><small>Gerçek üretim · ücretsiz CPU · tek işlem</small></div><canvas id="view">');
const css=`
body{height:100dvh;display:flex;flex-direction:column;overflow:hidden;background:#16191e}
header{flex:none;display:flex;align-items:center;gap:8px;padding:8px 10px;flex-wrap:wrap}header b{font-size:14px;white-space:nowrap}header b small{font-size:10px;font-weight:500;margin-left:4px;color:#aeb7c4}
#quickAi,#leftToggle,#bodyType,#preset,#sourceType,#source,#optSave,#project,#load,#quickThree,#leftPanel,#rightPanel>.tools{display:none!important}
#panelNav{display:flex;gap:4px;flex:none;margin-left:auto}#headerTools{display:flex;flex:1;flex-wrap:wrap;overflow:visible;gap:5px;min-width:0}#headerTools button,#rightToggle{min-height:36px;padding:6px 9px;font-size:13px;white-space:nowrap}#cleanLive,#cleanImport,#cleanRig{border-color:#8d7859;color:#f1d4a5}button:disabled{opacity:.4;cursor:default}
#workspace{flex:1 1 0;height:auto!important;min-height:0!important;display:grid!important;grid-template-columns:minmax(0,1fr)!important;grid-template-rows:minmax(0,1fr);position:relative;overflow:hidden}#workspace>section{height:auto!important;min-height:0;order:0;grid-column:1;grid-row:1}#workspace>#rightPanel{display:none;min-height:0;max-height:none;background:#1d222a}#workspace.right-open>#rightPanel{display:block;position:absolute;z-index:6;right:0;top:0;bottom:0;width:min(220px,65vw);overflow:auto;border-left:1px solid #505864;padding:10px}
#quickCamera{display:flex!important;position:absolute;top:7px;left:6px;right:6px;justify-content:center;gap:4px;z-index:3;pointer-events:none}#quickCamera button{pointer-events:auto;min-width:36px;min-height:36px;background:#252b33eb}#cleanEmpty{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:9px;padding:60px 18px;color:#aeb7c4;z-index:2;pointer-events:none}#cleanEmpty strong{font-size:18px;color:#e8e9ed}#cleanEmpty span{font-size:13px}#cleanEmpty small{font-size:11px}#cleanEmpty[hidden]{display:none!important}
#msg{max-width:calc(100% - 16px);overflow-wrap:anywhere}#rigDialog{max-width:96vw;max-height:94dvh;overflow:hidden}#rigDialog>div{gap:6px!important}#rigDialog select,#rigDialog button{min-height:36px}#saveRig{padding:7px;text-decoration:none;border:1px solid #505864;border-radius:5px}
@media(max-width:650px) and (orientation:portrait){#headerTools{flex:0 0 100%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}#headerTools>button{width:100%}#headerTools>#file{display:none}#panelNav{margin-left:auto}}
@media(max-height:480px) and (orientation:landscape){header{flex-wrap:nowrap;gap:5px;padding:5px 7px}header b{font-size:12px}header b small{display:none}#panelNav{order:3;margin:0}#headerTools{gap:4px;flex-wrap:nowrap;flex:1;overflow:visible}#headerTools button,#rightToggle{font-size:12px;min-height:32px;padding:4px 6px}#quickCamera button{min-height:32px;min-width:32px}}
`;
replace('</style>',css+'</style>');
const js=`
// Clean test surface: retain legacy handlers for regression, remove their entry points from the visible UI.
$('cleanLive').onclick=()=>$('forgeKaggleOpen').click();
$('cleanImport').onclick=()=>$('forgeAiImport').click();
$('cleanRig').onclick=()=>$('openRig').click();
function cleanSync(){const has=parts.length>0;$('cleanEmpty').hidden=has;for(const id of ['save','clear','rightToggle'])$(id).disabled=!has;for(const b of $('quickCamera').querySelectorAll('button'))b.disabled=!has;if(!has){$('workspace').classList.remove('right-open','left-open');$('rightToggle').setAttribute('aria-expanded','false');}}
const cleanOriginalUi=ui;ui=function(...args){cleanOriginalUi.apply(this,args);cleanSync()};
const cleanLabels={idle:'Bekleme',walk:'Yürüme',attack:'Saldırı',hurt:'Hasar',death:'Ölüm'};
rigView.addEventListener('load',()=>{for(const option of rigClip.options)option.textContent=cleanLabels[option.value]||option.value});
cleanSync();
`;
replace('</script></body></html>',js+'\n</script></body></html>');
fs.writeFileSync(file,h);
