// LinkedIn feed / post-search extractor (Claude in Chrome javascript_tool; top-level await is supported).
// Run on https://www.linkedin.com/feed/ or a content-search URL (references/portals.md §4). Read-only:
// it scrolls, expands "…more" inside posts, and returns hiring posts for the user's roles as JSON.
// Post links: LinkedIn's new feed has no permalink in the DOM, so the post URN is read from React props.
var sc=[...document.querySelectorAll('main,div')].filter(e=>e.scrollHeight>e.clientHeight+300&&/auto|scroll/.test(getComputedStyle(e).overflowY));
for(let i=0;i<4;i++){sc.forEach(e=>e.scrollTo(0,e.scrollHeight));window.scrollTo(0,document.body.scrollHeight);await new Promise(r=>setTimeout(r,2500));}
var ROLE=/\b(technical\s+)?(program|programme|project|delivery|engagement|release|portfolio|implementation)\s+(manager|lead|head|director)\b|\bTPM\b|\bscrum\s*master\b|\bhead\s+of\s+(delivery|programs?|pmo)\b|\bPMO\b|\bdelivery\s+(head|leader)\b/i;
var HIRE=/#?hiring|we('re| are)\s+(hiring|looking)|looking\s+for|job\s+(opening|opportunit|alert)|open\s+(position|role)|vacanc|immediate\s+joiner|share\s+(your\s+)?(cv|resume|profile)|send\s+(your\s+)?(cv|resume)|apply\b|walk-?in|requirement/i;
var AGE=s=>{var m=s.match(/(?:^|\|)\s*(now|\d+)\s*(m|h|d|w|mo|y)?\s*•/);if(!m)return null;if(m[1]=='now')return 0;var n=+m[1],u=m[2];return u=='w'?n*7:u=='mo'?n*30:u=='y'?n*365:u=='d'?n:0};
function urnOf(el){var seen=new Set(),rx=/urn:li:(?:activity|ugcPost|share):\d+/;
  for(var x of [el,...el.querySelectorAll('*')].slice(0,500)){for(var k of Object.keys(x)){if(!k.startsWith('__reactProps'))continue;
    try{var s=JSON.stringify(x[k],(kk,v)=>{if(typeof v==='function')return;if(v&&typeof v==='object'){if(seen.has(v))return;seen.add(v);}return v;});var m=s&&s.match(rx);if(m)return m[0];}catch(e){}}}
  return null}
var cards=[...document.querySelectorAll('[componentkey]')].filter(e=>/^Feed post/.test((e.innerText||'').trim()));
cards=cards.filter(e=>!cards.some(o=>o!==e&&e.contains(o)));
// "…more" inside a post only expands its text (no navigation); never click buttons outside post cards
cards.forEach(c=>c.querySelectorAll('button').forEach(b=>{if(/^(…|\.\.\.)?\s*(see )?more$/i.test((b.innerText||'').trim()))b.click();}));
await new Promise(r=>setTimeout(r,800));
var out=[],stats={cards:cards.length,promoted:0,noRole:0,noHire:0,old:0};
cards.forEach(c=>{
  // NFKC turns 𝐇𝐢𝐫𝐢𝐧𝐠-style bold unicode into plain text
  var raw=(c.innerText||'').normalize('NFKC'), t=raw.replace(/\s*\n+\s*/g,' | ');
  if(/\|\s*Promoted\s*\|/.test(t)){stats.promoted++;return;}
  // split header (author, headline, age) from the post body, so the author's own headline never counts as a role
  var am=t.match(/\|\s*(?:now|\d+\s*(?:m|h|d|w|mo|y))\s*•[^|]*\|/), head=am?t.slice(0,am.index):'', body=am?t.slice(am.index+am[0].length):t;
  body=body.replace(/^\s*Follow\s*\|/,'');
  if(!ROLE.test(body)){stats.noRole++;return;}
  if(!HIRE.test(body)){stats.noHire++;return;}
  var age=AGE(t); if(age!==null&&age>14){stats.old++;return;}
  var p=head.split(' | ').map(s=>s.trim()).filter(s=>s&&!/^(Feed post|• ?\d(st|nd|rd|th)\+?|.*\b(likes|loves|supports|celebrates|commented on|reposted|finds this)\b.*|.* (commented|reposted)|.*\bfollowers)$/i.test(s));
  var links=[...new Set([...c.querySelectorAll('a[href]')].map(a=>a.href.split('?')[0]))];
  var urn=urnOf(c);
  out.push({urn:urn,url:urn?'https://www.linkedin.com/feed/update/'+urn+'/':null,
    author:p[0]||'',headline:p.slice(1).filter(x=>!/^• ?Following$/i.test(x)).join(' | ').slice(0,90),age_days:age,
    roles:[...new Set((body.match(new RegExp(ROLE.source,'gi'))||[]).map(s=>s.trim()))].slice(0,4),
    job_ids:[...new Set(links.map(h=>(h.match(/\/jobs\/view\/(\d+)/)||[])[1]).filter(Boolean))],
    apply_links:links.filter(h=>/lnkd\.in|forms\.|careers|apply|jobs\.lever|greenhouse|workday/i.test(h)&&!/linkedin\.com\/(in|company)\//.test(h)).slice(0,3),
    has_email:/[\w.+-]+@[\w-]+\.[\w.]+/.test(body),
    text:body.replace(/\s*\|\s*/g,'\n').slice(0,1500)});
});
JSON.stringify({stats:stats,posts:out})
