const state = { analysis: null, resolutions: {}, riskFilter: "all", user: null, projects: [], authMode: 'login' };
const reviewReasons = [
  ['', 'Select a reason…'],
  ['confirmed_issue', 'Confirmed continuity issue'],
  ['creative_choice', 'Intentional creative choice'],
  ['background_element', 'Background element; continuity not required'],
  ['misread_text', 'Agent misunderstood the text'],
  ['duplicate', 'Duplicate finding'],
  ['explained_elsewhere', 'Already explained elsewhere'],
  ['script_updated', 'Resolved in the script or plan'],
  ['other', 'Other'],
];

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));

async function api(url, options={}) {
  const response=await fetch(url,options); const data=await response.json();
  if(response.status===401&&state.user){state.user=null;showAuth();}
  return {response,data};
}

function showAuth(){ $('#authScreen').classList.remove('hidden');$('#appShell').classList.add('hidden'); }
function showApp(){ $('#authScreen').classList.add('hidden');$('#appShell').classList.remove('hidden');$('#workspace').classList.remove('hidden');$('#emptyState').classList.add('hidden');$('#userChip').textContent=state.user.name;switchView('repository');loadRepository();loadHistory(); }

async function initialize(){const {response,data}=await api('/api/session');if(response.ok){state.user=data.user;showApp()}else showAuth()}

function setAuthMode(mode){state.authMode=mode;const register=mode==='register';$('#authTitle').textContent=register?'Create your workspace':'Welcome back';$('#authCopy').textContent=register?'Start a private local repository for your screenplays.':'Sign in to access your scripts, reviews, and production history.';$('#nameField').classList.toggle('hidden',!register);$('#authSubmit').textContent=register?'Create account':'Sign in';$('#authToggle').textContent=register?'Already have an account? Sign in':'New to ScriptGuard? Create an account';$('#authPassword').autocomplete=register?'new-password':'current-password'}

async function submitAuth(event){event.preventDefault();const body={name:$('#authName').value,email:$('#authEmail').value,password:$('#authPassword').value};const {response,data}=await api(`/api/${state.authMode==='register'?'register':'login'}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!response.ok)return showToast(data.error||'Could not sign in.');state.user=data.user;showApp();showToast(state.authMode==='register'?'Workspace created.':'Welcome back.');}

async function tryDemo(){
  const button=$('#tryDemo');button.disabled=true;button.textContent='Preparing demo…';
  const {response,data}=await api('/api/demo',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  if(!response.ok){button.disabled=false;button.textContent='Try the interactive demo';return showToast(data.error||'Could not start the demo.');}
  state.user=data.user;showApp();await loadSample();showToast('Demo workspace ready. Explore every feature.');
}

async function loadRepository(){const {response,data}=await api('/api/projects');if(!response.ok)return;state.projects=data.projects;renderRepository()}
function renderRepository(){const grid=$('#repositoryGrid');grid.innerHTML=state.projects.map(p=>`<article class="repository-card"><div class="repo-icon">${escapeHtml(p.title.slice(0,2).toUpperCase())}</div><div><p class="eyebrow">${escapeHtml(p.filename.split('.').pop().toUpperCase())} SCREENPLAY</p><h3>${escapeHtml(p.title)}</h3><p>${p.scene_count} scenes · ${p.risk_count} findings</p><small>Updated ${escapeHtml(new Date(p.updated_at).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}))}</small></div><button class="button primary" data-open-project="${p.id}">Open project</button></article>`).join('')||'<div class="empty-rules"><strong>Your repository is empty</strong><p>Upload a screenplay or load the sample project to begin.</p><button class="button primary" id="emptySample">Load sample screenplay</button></div>';}
async function openProject(projectId){showToast('Opening saved project…');const {response,data}=await api('/api/project/load',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_id:projectId})});if(!response.ok)return showToast(data.error||'Could not open project.');state.analysis=data;state.resolutions=Object.fromEntries(data.risks.map(r=>[r.id,r.review?.decision||'Open']));render();switchView('overview');showToast('Saved project opened.');}
async function loadHistory(){const suffix=state.analysis?`?project_id=${state.analysis.project.id}`:'';const {response,data}=await api('/api/history'+suffix);if(!response.ok)return;$('#historyList').innerHTML=data.history.map(item=>`<div class="history-item"><span class="history-dot"></span><div><strong>${escapeHtml(item.action.replaceAll('_',' '))}</strong><p>${escapeHtml(item.detail)}</p><small>${escapeHtml(new Date(item.created_at).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}))}</small></div></div>`).join('')||'<div class="empty-rules"><strong>No changes recorded yet</strong><p>Your saved scripts and human review actions will appear here.</p></div>'}

const sampleScript = `FADE IN:

INT. MAYA'S APARTMENT - MORNING

MAYA, 28, wears a blue shirt and holds a coffee cup. Her phone buzzes on the table.

MAYA
Not today.

She grabs the phone, spills coffee across her blue shirt, and rushes out with the cup.

EXT. CITY STREET - DAY

MAYA runs through the crowd. She is soaked and still carrying her phone.

JONAH
Maya! Your bag!

JONAH holds up a red backpack. Maya stops, embarrassed.

INT. STUDIO LOBBY - DAY

MAYA enters wearing a clean white shirt. She signs the visitor book.

RECEPTIONIST
They're waiting upstairs.

Maya checks her phone and leaves the red backpack beside the desk.

INT. STUDIO HALLWAY - NIGHT

MAYA walks toward the interview room. She is wearing the blue shirt.

JONAH
You changed again?

Maya opens the envelope in her hand.

INT. INTERVIEW ROOM

MAYA sits opposite DIRECTOR CHEN. A camera rests between them.

DIRECTOR CHEN
Tell me what happened this morning.

Maya smiles and places the keys on the table.

FADE OUT.`;

function showToast(message) {
  const toast = $('#toast'); toast.textContent = message; toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 2400);
}

async function analyzeFile(file) {
  if (file.size > 12 * 1024 * 1024) return showToast('File exceeds the 12 MB limit.');
  showToast('Analyzing screenplay…');
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = ''; for (let i=0; i<bytes.length; i+=0x8000) binary += String.fromCharCode(...bytes.subarray(i, i+0x8000));
  const {response,data} = await api('/api/analyze', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({filename:file.name, data:btoa(binary)})});
  if (!response.ok) return showToast(data.error || 'Analysis failed.');
  state.analysis = data;
  state.resolutions = Object.fromEntries(data.risks.map(r => [r.id, r.review?.decision || 'Open']));
  render(); switchView('overview'); loadRepository(); loadHistory(); showToast('Script saved to your repository.');
}

function loadSample() {
  analyzeFile(new File([sampleScript], 'second_take_sample.fountain', {type:'text/plain'}));
}

function render() {
  const a = state.analysis;
  $('#emptyState').classList.add('hidden'); $('#workspace').classList.remove('hidden');
  $('#sideTitle').textContent = a.project.title; $('#sideMeta').textContent = `${a.summary.scene_count} scenes · ${a.summary.risk_count} findings`;
  $('#riskBadge').textContent = a.summary.risk_count;
  renderOverview(a); renderScenes(a); renderBreakdown(a); renderAgent(a); renderRisks(a); renderRules(a); renderChecklist(a);
}

function renderOverview(a) {
  const openRisks = a.feedback_summary?.open ?? a.summary.risk_count;
  const metrics = [['Scenes',a.summary.scene_count],['Characters',a.summary.character_count],['Locations',a.summary.location_count],['Tracked props',a.summary.prop_count],['Open risks',openRisks,'risk']];
  $('#summaryGrid').innerHTML = metrics.map(([label,value,cls='']) => `<div class="metric ${cls}"><span>${label}</span><strong>${value}</strong></div>`).join('');
  const max = Math.max(1,...a.locations.map(x=>x.scene_count));
  $('#locationChart').innerHTML = a.locations.slice(0,6).map(x=>`<div class="bar-row"><span>${escapeHtml(x.name)}</span><div class="bar-track"><div class="bar-fill" style="width:${x.scene_count/max*100}%"></div></div><b>${x.scene_count}</b></div>`).join('') || '<p>No locations identified.</p>';
  $('#characterList').innerHTML = a.characters.slice(0,6).map(x=>`<div class="rank-item"><span class="avatar">${x.name.split(' ').map(v=>v[0]).join('').slice(0,2)}</span><div><strong>${escapeHtml(x.name)}</strong><small>${x.scene_count} scene${x.scene_count===1?'':'s'}</small></div><span>${x.scene_count}</span></div>`).join('') || '<p>No dialogue cues identified.</p>';
  const priority = [...a.risks].sort((x,y)=>({high:0,medium:1,low:2}[x.severity]-{high:0,medium:1,low:2}[y.severity])).slice(0,4);
  $('#priorityRisks').innerHTML = priority.map(r=>`<div class="risk-preview"><span class="severity-dot severity-${r.severity}"></span><small>${r.category.replace('_',' ')}</small><strong>${escapeHtml(r.title)}</strong><span class="scene-chip">Scene ${r.scene_numbers.join(', ')}</span></div>`).join('') || '<p>No priority risks detected.</p>';
  const f = a.feedback_summary || {reviewed:0,confirmed:0,intentional:0,dismissed:0,learned_preferences:0};
  $('#feedbackStats').innerHTML = [
    ['Reviewed',f.reviewed],['Confirmed',f.confirmed],['Intentional',f.intentional],['Dismissed',f.dismissed],['Learned rules',f.learned_preferences]
  ].map(([label,value])=>`<div class="feedback-stat"><span>${label}</span><strong>${value}</strong></div>`).join('');
  $('#learningBadge').textContent = f.learned_preferences ? `${f.learned_preferences} active project preference${f.learned_preferences===1?'':'s'}` : 'No project preferences yet';
  const activePreferences = (a.learned_preferences||[]).filter(p=>p.active);
  $('#preferenceList').innerHTML = activePreferences.map(p=>`<div class="preference-row"><strong>${escapeHtml(p.category.replaceAll('_',' '))}</strong><span>Automatically mark similar findings as ${escapeHtml(p.decision)} · ${escapeHtml(p.reason_code.replaceAll('_',' '))}</span></div>`).join('');
  $('#ruleBadge').textContent = activePreferences.length;
}

function renderRules(a) {
  const preferences = a.learned_preferences || [];
  const activeCount = preferences.filter(p=>p.active).length;
  $('#rulesActiveBadge').textContent = `${activeCount} active rule${activeCount===1?'':'s'}`;
  $('#rulesList').innerHTML = preferences.map(p=>{
    const active = Boolean(p.active);
    const updated = new Date(p.updated_at).toLocaleString([], {dateStyle:'medium', timeStyle:'short'});
    return `<article class="rule-card ${active?'':'paused'}" data-rule-category="${escapeHtml(p.category)}"><div class="rule-status"><span class="status-dot"></span><span>${active?'Active':'Paused'}</span></div><div class="rule-main"><p class="eyebrow">${escapeHtml(p.category.replaceAll('_',' '))}</p><h3>Mark similar findings as ${escapeHtml(p.decision)}</h3><p>${escapeHtml(p.reason_code.replaceAll('_',' '))}${p.note?` · ${escapeHtml(p.note)}`:''}</p><small>Last updated ${escapeHtml(updated)}</small></div><div class="rule-actions"><button class="button ghost" data-rule-action="${active?'disable':'enable'}">${active?'Pause rule':'Enable rule'}</button><button class="button danger" data-rule-action="delete">Delete</button></div></article>`;
  }).join('') || `<div class="empty-rules"><strong>No feedback rules yet</strong><p>Review a continuity risk and select “Apply this decision to similar findings” to teach ScriptGuard a project preference.</p><button class="button primary" data-jump="risks">Review findings</button></div>`;
}

function renderScenes(a, query='') {
  const q = query.toLowerCase();
  const scenes = a.scenes.filter(s => JSON.stringify(s).toLowerCase().includes(q));
  $('#sceneIntro').textContent = `${scenes.length} of ${a.scenes.length} scenes shown`;
  $('#sceneGrid').innerHTML = scenes.map(s=>`<article class="scene-card"><div class="scene-card-head"><span class="scene-number">${String(s.number).padStart(2,'0')}</span><div><h3>${escapeHtml(s.heading)}</h3><span>${escapeHtml(s.location)} · ${escapeHtml(s.time_of_day)}</span></div></div><div class="scene-body"><div><div class="label">Characters</div><div class="tag-row">${s.characters.map(x=>`<span class="tag green">${escapeHtml(x)}</span>`).join('')||'<span class="tag">None identified</span>'}</div></div><div><div class="label">Tracked props</div><div class="tag-row">${s.props.map(x=>`<span class="tag">${escapeHtml(x)}</span>`).join('')||'<span class="tag">None identified</span>'}</div></div><div><div class="label">State notes</div><div class="tag-row">${s.states.map(x=>`<span class="tag">${escapeHtml(x.owner)} · ${escapeHtml(x.kind)}: ${escapeHtml(x.value)}</span>`).join('')||'<span class="tag">No explicit state change</span>'}</div></div></div></article>`).join('') || '<p>No scenes match your search.</p>';
}

function renderBreakdown(a) {
  const filter = $('#breakdownFilter').value;
  const scenes = a.scenes.filter(s=>filter==='all'||s.breakdown.complexity===filter);
  const highCount = a.scenes.filter(s=>s.breakdown.complexity==='High').length;
  const departments = new Set(a.scenes.flatMap(s=>s.breakdown.departments));
  $('#breakdownIntro').textContent = `${scenes.length} of ${a.scenes.length} scenes shown`;
  $('#breakdownSummary').innerHTML = `<div><strong>${highCount}</strong><span>High complexity</span></div><div><strong>${departments.size}</strong><span>Departments</span></div>`;
  $('#breakdownGrid').innerHTML = scenes.map(s=>{
    const b=s.breakdown, e=b.elements;
    const groups=[['Cast',e.cast],['Props',e.props],['Wardrobe',e.wardrobe],['Vehicles',e.vehicles],['SFX',e.sfx],['Stunts',e.stunts],['Animals',e.animals],['Extras',e.extras]].filter(([,items])=>items.length);
    const sourceBadge=b.source==='human_edit'?'<span class="human-edit-badge">Human edited</span>':'';
    return `<article class="breakdown-card" data-breakdown-scene="${s.number}"><div class="breakdown-card-head"><div><span class="scene-chip">Scene ${s.number}</span>${sourceBadge}<h3>${escapeHtml(s.heading)}</h3><small>${escapeHtml(s.location)} · ${escapeHtml(s.time_of_day)}</small></div><div class="breakdown-head-actions"><span class="complexity complexity-${b.complexity.toLowerCase()}">${b.complexity}</span><button class="text-button" data-edit-breakdown="${s.number}">Edit breakdown</button></div></div><div class="breakdown-display"><div class="element-grid">${groups.map(([label,items])=>`<div><span class="label">${label}</span><div class="tag-row">${items.map(x=>`<span class="tag">${escapeHtml(x)}</span>`).join('')}</div></div>`).join('')||'<p>No specific production elements identified.</p>'}</div><div class="breakdown-footer"><div><span class="label">Departments</span><p>${b.departments.map(escapeHtml).join(' · ')||'General production'}</p></div><div><span class="label">Production flags</span><div class="tag-row">${b.flags.map(x=>`<span class="flag-tag">${escapeHtml(x)}</span>`).join('')||'<span class="muted-copy">None identified</span>'}</div></div></div></div><div class="breakdown-editor hidden">${breakdownEditor(b)}<div class="editor-actions"><button class="button ghost" data-cancel-breakdown="${s.number}">Cancel</button><button class="button primary" data-save-breakdown="${s.number}">Save human correction</button></div></div></article>`;
  }).join('')||'<div class="empty-rules"><strong>No scenes match this complexity filter.</strong></div>';
}

function renderAgent(a) {
  const status=a.agent_status||{enabled:false,model:'gpt-5-mini'}, run=a.agent_run;
  $('#runAgent').disabled=!status.enabled;$('#runAgent').textContent=status.enabled?'Run AI Agent':'API key not configured';
  const evaluation=run?.evaluation||{evidence_coverage:'—',grounded_findings:'—',rejected_ungrounded:'—'};
  $('#agentStatus').innerHTML=[['Model',run?.model||status.model],['Mode',status.enabled?'AI enhanced':'Rule fallback'],['Evidence coverage',typeof evaluation.evidence_coverage==='number'?`${Math.round(evaluation.evidence_coverage*100)}%`:evaluation.evidence_coverage],['Grounded findings',evaluation.grounded_findings],['Rejected claims',evaluation.rejected_ungrounded]].map(([label,value])=>`<div><span>${label}</span><strong>${escapeHtml(value)}</strong></div>`).join('');
  const skills=run?.selected_skills||[];
  $('#agentTrace').innerHTML=run?`<div class="trace-step"><b>1</b><span>Model planned the analysis</span></div><div class="trace-step"><b>2</b><span>Called ${skills.map(x=>`<code>${escapeHtml(x)}</code>`).join(' and ')||'no tools'}</span></div><div class="trace-step"><b>3</b><span>Generated strict JSON Schema output</span></div><div class="trace-step"><b>4</b><span>Grounding validator rejected ${evaluation.rejected_ungrounded} unsupported claim${evaluation.rejected_ungrounded===1?'':'s'}</span></div>`:`<p class="muted-copy">No AI run yet. Configure OPENAI_API_KEY on the server, then run the agent.</p>`;
  $('#agentFindings').innerHTML=(run?.findings||[]).map(f=>`<article class="panel agent-finding"><div><span class="skill-chip">${escapeHtml(f.skill.replaceAll('_',' '))}</span><span class="confidence">${Math.round(f.confidence*100)}% confidence</span></div><h3>${escapeHtml(f.title)}</h3><p>${escapeHtml(f.detail)}</p><blockquote>“${escapeHtml(f.evidence_quote)}”</blockquote><small>Scene ${f.scene_numbers.join(', ')} · Evidence verified in screenplay</small></article>`).join('')||(run?'<div class="empty-rules"><strong>No grounded AI findings</strong><p>The validator did not accept any model findings for this run.</p></div>':'');
}

async function runAgent(){if(!state.analysis)return showToast('Open a screenplay first.');$('#runAgent').disabled=true;$('#runAgent').textContent='Agent is planning…';const {response,data}=await api('/api/agent/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_id:state.analysis.project.id})});if(!response.ok){renderAgent(state.analysis);return showToast(data.error||'AI agent run failed.')}state.analysis=data;renderAgent(data);loadHistory();showToast('AI agent analysis complete.');}

function breakdownEditor(b) {
  const labels={cast:'Cast',props:'Props',wardrobe:'Wardrobe',vehicles:'Vehicles',sfx:'SFX',stunts:'Stunts',animals:'Animals',extras:'Extras'};
  const fields=Object.entries(labels).map(([key,label])=>`<label><span>${label}</span><input data-breakdown-field="${key}" value="${escapeHtml((b.elements[key]||[]).join(', '))}" placeholder="Comma-separated" /></label>`).join('');
  return `<div class="editor-grid">${fields}<label><span>Departments</span><input data-breakdown-field="departments" value="${escapeHtml((b.departments||[]).join(', '))}" /></label><label><span>Production flags</span><input data-breakdown-field="flags" value="${escapeHtml((b.flags||[]).join(', '))}" /></label><label><span>Complexity</span><select data-breakdown-field="complexity"><option ${b.complexity==='Low'?'selected':''}>Low</option><option ${b.complexity==='Medium'?'selected':''}>Medium</option><option ${b.complexity==='High'?'selected':''}>High</option></select></label></div>`;
}

function toggleBreakdownEditor(sceneNumber, editing) {
  const card=document.querySelector(`[data-breakdown-scene="${sceneNumber}"]`);
  card.querySelector('.breakdown-display').classList.toggle('hidden',editing);
  card.querySelector('.breakdown-editor').classList.toggle('hidden',!editing);
}

const splitValues=value=>value.split(',').map(x=>x.trim()).filter(Boolean);
async function saveBreakdown(sceneNumber) {
  const card=document.querySelector(`[data-breakdown-scene="${sceneNumber}"]`);
  const get=key=>card.querySelector(`[data-breakdown-field="${key}"]`).value;
  const keys=['cast','props','wardrobe','vehicles','sfx','stunts','animals','extras'];
  const breakdown={elements:Object.fromEntries(keys.map(k=>[k,splitValues(get(k))])),departments:splitValues(get('departments')),flags:splitValues(get('flags')),complexity:get('complexity')};
  const response=await fetch('/api/breakdown',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_id:state.analysis.project.id,scene_number:sceneNumber,breakdown,analysis:state.analysis})});
  const data=await response.json();
  if(!response.ok)return showToast(data.error||'Could not save the breakdown correction.');
  state.analysis=data; renderOverview(data);renderScenes(data);renderBreakdown(data);renderChecklist(data);
  showToast('Human breakdown correction saved.');
}

function renderRisks(a) {
  const counts = ['all','high','medium','low'].map(f=>[f, f==='all'?a.risks.length:a.risks.filter(r=>r.severity===f).length]);
  $('#riskFilters').innerHTML = counts.map(([f,n])=>`<button class="filter ${state.riskFilter===f?'active':''}" data-filter="${f}">${f[0].toUpperCase()+f.slice(1)} ${n}</button>`).join('');
  const risks = a.risks.filter(r=>state.riskFilter==='all'||r.severity===state.riskFilter);
  $('#riskList').innerHTML = risks.map(r=>{
    const review = r.review || {decision:'Open',reason_code:'',note:'',apply_similar:false,source:'none'};
    const reasonOptions = reviewReasons.map(([value,label])=>`<option value="${value}" ${review.reason_code===value?'selected':''}>${label}</option>`).join('');
    const learned = review.source==='project_preference' ? `<div class="learned-note">Applied from a project preference. Save a different decision to override it for this finding.</div>` : '';
    return `<article class="risk-card ${r.severity}" data-card-risk="${r.id}"><div><div class="risk-title-row"><span class="severity-label">${r.severity}</span><h3>${escapeHtml(r.title)}</h3><span class="scene-chip">${r.id}</span></div><p>${escapeHtml(r.detail)}</p><p class="question">${escapeHtml(r.question)}</p><div class="tag-row">${r.evidence.map(e=>`<span class="tag">“${escapeHtml(e.slice(0,120))}”</span>`).join('')}</div></div><div class="resolution"><label>Human review</label><select class="review-decision"><option ${review.decision==='Open'?'selected':''}>Open</option><option ${review.decision==='Confirmed'?'selected':''}>Confirmed</option><option ${review.decision==='Intentional'?'selected':''}>Intentional</option><option ${review.decision==='Resolved'?'selected':''}>Resolved</option><option ${review.decision==='Dismissed'?'selected':''}>Dismissed</option></select><select class="review-reason">${reasonOptions}</select><textarea class="review-note" placeholder="Why? Add context for the agent…">${escapeHtml(review.note)}</textarea><label class="apply-similar"><input type="checkbox" ${review.apply_similar?'checked':''}> Apply this decision to similar <b>${escapeHtml(r.category.replaceAll('_',' '))}</b> findings in this project</label>${learned}<button class="button primary save-review" data-save-review="${r.id}">Save feedback</button></div></article>`;
  }).join('') || '<div class="panel">No risks in this filter.</div>';
}

async function saveReview(riskId) {
  const risk = state.analysis.risks.find(r=>r.id===riskId);
  const card = document.querySelector(`[data-card-risk="${riskId}"]`);
  const payload = {
    project_id: state.analysis.project.id,
    fingerprint: risk.fingerprint,
    risk_id: risk.id,
    category: risk.category,
    decision: card.querySelector('.review-decision').value,
    reason_code: card.querySelector('.review-reason').value,
    note: card.querySelector('.review-note').value.trim(),
    apply_similar: card.querySelector('.apply-similar input').checked,
    analysis: state.analysis,
  };
  if (payload.decision !== 'Open' && !payload.reason_code) return showToast('Choose a reason so the agent can learn from this review.');
  const response = await fetch('/api/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const data = await response.json();
  if (!response.ok) return showToast(data.error || 'Could not save feedback.');
  state.analysis = data;
  state.resolutions = Object.fromEntries(data.risks.map(r=>[r.id,r.review.decision]));
  renderOverview(data); renderRisks(data); renderRules(data);
  showToast(payload.apply_similar ? 'Feedback saved and project preference learned.' : 'Human review saved.');
}

async function manageRule(category, action) {
  if (action === 'delete' && !confirm(`Delete the ${category.replaceAll('_',' ')} feedback rule? Original human reviews will be kept.`)) return;
  const response = await fetch('/api/preference',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project_id:state.analysis.project.id,category,action,analysis:state.analysis})});
  const data = await response.json();
  if (!response.ok) return showToast(data.error || 'Could not update the feedback rule.');
  state.analysis = data;
  state.resolutions = Object.fromEntries(data.risks.map(r=>[r.id,r.review.decision]));
  renderOverview(data); renderRisks(data); renderRules(data);
  showToast(action==='delete' ? 'Feedback rule deleted.' : action==='disable' ? 'Feedback rule paused.' : 'Feedback rule enabled.');
}

function renderChecklist(a) {
  $('#checklistScenes').innerHTML = a.scenes.map(s=>`<details class="check-scene" open><summary><span>Scene ${s.number} · ${escapeHtml(s.heading)}</span><span>${s.characters.length} cast · ${s.props.length} props</span></summary><div class="check-items"><label><input type="checkbox"> Wardrobe and appearance confirmed</label><label><input type="checkbox"> Hero props and reset requirements confirmed</label><label><input type="checkbox"> Lighting and time-of-day continuity confirmed</label><label><input type="checkbox"> Continuity photos captured after take</label></div></details>`).join('');
}

function switchView(view) {
  $$('.view').forEach(x=>x.classList.remove('active-view')); $(`#${view}`).classList.add('active-view');
  $$('.nav-item').forEach(x=>x.classList.toggle('active',x.dataset.view===view));
  $('#pageTitle').textContent = ({repository:'Script Repository',overview:'Production Overview',scenes:'Scene Breakdown',breakdown:'Production Breakdown',agent:'AI Agent',risks:'Continuity Risks',rules:'Feedback Rules',checklist:'Production Checklist',history:'Change History'})[view];
  if(view==='repository')loadRepository();if(view==='history')loadHistory();
}

async function downloadReport() {
  const response = await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({analysis:state.analysis,resolutions:state.resolutions})});
  const data = await response.json();
  const blob = new Blob([data.report],{type:'text/markdown'}); const url = URL.createObjectURL(blob);
  const link=document.createElement('a'); link.href=url; link.download=`${state.analysis.project.title.replaceAll(' ','_')}_continuity_report.md`; link.click(); URL.revokeObjectURL(url);
  showToast('Continuity report downloaded.');
}

$('#fileInput').addEventListener('change', e=>e.target.files[0]&&analyzeFile(e.target.files[0]));
$('#loadSample').addEventListener('click',loadSample); $('#sampleLink').addEventListener('click',loadSample);
$('#dropzone').addEventListener('click',()=>$('#fileInput').click());
['dragenter','dragover'].forEach(event=>$('#dropzone').addEventListener(event,e=>{e.preventDefault();$('#dropzone').classList.add('drag')}));
['dragleave','drop'].forEach(event=>$('#dropzone').addEventListener(event,e=>{e.preventDefault();$('#dropzone').classList.remove('drag')}));
$('#dropzone').addEventListener('drop',e=>e.dataTransfer.files[0]&&analyzeFile(e.dataTransfer.files[0]));
$('#nav').addEventListener('click',e=>{const button=e.target.closest('[data-view]');if(button)switchView(button.dataset.view)});
document.addEventListener('click',e=>{const jump=e.target.closest('[data-jump]');if(jump)switchView(jump.dataset.jump);const filter=e.target.closest('[data-filter]');if(filter){state.riskFilter=filter.dataset.filter;renderRisks(state.analysis)}});
$('#sceneSearch').addEventListener('input',e=>renderScenes(state.analysis,e.target.value));
$('#breakdownFilter').addEventListener('change',()=>renderBreakdown(state.analysis));
$('#breakdownGrid').addEventListener('click',e=>{const edit=e.target.closest('[data-edit-breakdown]');const cancel=e.target.closest('[data-cancel-breakdown]');const save=e.target.closest('[data-save-breakdown]');if(edit)toggleBreakdownEditor(Number(edit.dataset.editBreakdown),true);if(cancel)toggleBreakdownEditor(Number(cancel.dataset.cancelBreakdown),false);if(save)saveBreakdown(Number(save.dataset.saveBreakdown))});
$('#riskList').addEventListener('click',e=>{const button=e.target.closest('[data-save-review]');if(button)saveReview(button.dataset.saveReview)});
$('#rulesList').addEventListener('click',e=>{const button=e.target.closest('[data-rule-action]');if(button){const card=button.closest('[data-rule-category]');manageRule(card.dataset.ruleCategory,button.dataset.ruleAction)}});
$('#downloadReport').addEventListener('click',downloadReport);
$('#runAgent').addEventListener('click',runAgent);
$('#authForm').addEventListener('submit',submitAuth);$('#authToggle').addEventListener('click',()=>setAuthMode(state.authMode==='login'?'register':'login'));
$('#tryDemo').addEventListener('click',tryDemo);
$('#logoutButton').addEventListener('click',async()=>{await api('/api/logout',{method:'POST'});state.user=null;state.analysis=null;showAuth();showToast('Signed out.');});
$('#repositoryGrid').addEventListener('click',e=>{const open=e.target.closest('[data-open-project]');if(open)openProject(open.dataset.openProject);if(e.target.closest('#emptySample'))loadSample()});
initialize();
