// Naukri.com listing extractor (Claude in Chrome javascript_tool). Read-only.
// Works on https://www.naukri.com/mnjuser/recommendedjobs (article.jobTuple) and on search pages (.srp-jobtuple-wrapper).
// Keeps cards whose title fits the user's roles; returns one compact line per job:
// id | title | company | experience | location | salary | posted | url
var ROLE=/\b(program(me)?|project|delivery|engagement|release|portfolio|implementation|pmo)\b.*\b(manager|lead|head|director|management)\b|\b(manager|lead|head|director)\b.*\b(program(me)?|project|delivery|pmo)\b|\bTPM\b|\bscrum\s*master\b/i;
var seen={},jobs=[],total=0;
document.querySelectorAll('[data-job-id]').forEach(c=>{
  var id=c.dataset.jobId,a=c.querySelector('a[href*="job-listings"]'); if(!id||seen[id])return; seen[id]=1; total++;
  var q=s=>((c.querySelector(s)||{}).innerText||'').trim().replace(/\s+/g,' '), t=c.innerText;
  var title=q('.title')||(a?a.innerText.trim():''); if(!ROLE.test(title))return;
  jobs.push([id,title.slice(0,70),q('.comp-name,.subTitle,.companyInfo a')||'Not specified',
    (t.match(/\d+\s*-\s*\d+ Yrs/i)||['Not specified'])[0],q('[class*="loc"]').slice(0,45)||'Not specified',
    (t.match(/[\d.]+\s*-\s*[\d.]+ (?:Lacs|Lakhs|Cr)[^\n]{0,4}/i)||['Not disclosed'])[0].replace(/\s*PA.*$/,' PA'),
    (t.match(/\d+\+? (?:day|week|month|hour)s? ago|just now|today|few hours ago/i)||['Not specified'])[0],
    a?a.href.split('?')[0]:''].join(' | '));
});
'cards '+total+', role matches '+jobs.length+'\n'+jobs.join('\n')
