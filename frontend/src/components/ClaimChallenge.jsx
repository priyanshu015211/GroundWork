import React, { useEffect, useState } from 'react';
import { api, hasOwnerToken } from '../lib/api.js';
import { errorMessage, safeUrl } from '../lib/utils.js';
import { Badge, Button, ErrorBanner, Icon, Loader } from './Primitives.jsx';

const labels = {
  unreviewed: 'Not assessed', supported: 'Potential support',
  contradicted: 'Potential contradiction', contested: 'Conflicting excerpts',
  insufficient_evidence: 'Insufficient evidence',
};

function EvidenceLink({ evidence }) {
  const url = safeUrl(evidence.source_url);
  return <li className={`challenge-evidence evidence-${evidence.stance}`}>
    <span className="challenge-stance">{evidence.stance === 'support' ? 'SUPPORTING EXCERPT' : 'POTENTIAL COUNTER-EVIDENCE'}</span>
    <blockquote>“{evidence.quote}”</blockquote>
    <p>{evidence.explanation}</p>
    <div className="challenge-source">{url ? <a href={url} target="_blank" rel="noopener noreferrer">{evidence.source_title} <Icon name="external" size={13}/></a> : evidence.source_title}<span>Exact quote matched</span></div>
  </li>;
}

function ClaimCard({ item, onInspect }) {
  return <article className="challenge-claim">
    <div className="challenge-claim-heading"><span className="challenge-id">{String(item.claim_id).toUpperCase()}</span><span className={`challenge-verdict verdict-${item.status}`}>{labels[item.status] || 'Needs review'}</span></div>
    <h4>{item.claim}</h4>
    <p className="challenge-rationale">{item.rationale}</p>
    {item.evidence?.length > 0 && <ul className="challenge-evidence-list">{item.evidence.map((e, i) => <EvidenceLink key={`${e.source_id}-${e.stance}-${i}`} evidence={e}/>)}</ul>}
    {item.evidence?.length === 0 && <div className="challenge-original"><span>ORIGINAL QUOTE · NOT SEMANTICALLY REVIEWED</span><p>“{item.original_quote}”</p></div>}
    <div className="challenge-card-footer"><span><Icon name={item.provenance_ok ? 'check' : 'warning'} size={14}/>{item.provenance_ok ? 'Original quote present' : 'Original quote not matched'}</span><span>Counter-search: {String(item.counter_search || 'not_run').replace('_', ' ')}</span><button onClick={() => onInspect(item.claim_id)}>Inspect claim <Icon name="arrow" size={14}/></button></div>
    {item.discarded_suggestions > 0 && <p className="challenge-rejected">{item.discarded_suggestions} model-suggested excerpt(s) were rejected because source or quotation checks failed.</p>}
  </article>;
}

export default function ClaimChallenge({ runId, onInspect }) {
  const [state, setState] = useState(null);
  const [ready, setReady] = useState(false);
  const [provider, setProvider] = useState('gemini');
  const [maxClaims, setMaxClaims] = useState(4);
  const [pending, setPending] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [more, setMore] = useState(false);

  useEffect(() => {
    let alive = true;
    setPending(true); setState(null); setError('');
    Promise.all([api.challenge(runId), api.health()]).then(([result, health]) => {
      if (!alive) return;
      setState(result);
      setReady(Boolean(health.live_enabled));
      if (health.providers?.gemini?.configured) setProvider('gemini');
      else if (health.providers?.anthropic?.configured) setProvider('anthropic');
    }).catch(err => { if (alive) setError(errorMessage(err)); }).finally(() => { if (alive) setPending(false); });
    return () => { alive = false; };
  }, [runId]);

  useEffect(() => {
    if (!state || !['running', 'queued'].includes(state.status)) return undefined;
    let active = true;
    const interval = setInterval(async () => {
      try { const result = await api.challenge(runId); if (active) setState(result); }
      catch (err) { if (active) { setError(errorMessage(err)); clearInterval(interval); } }
    }, 1800);
    return () => { active = false; clearInterval(interval); };
  }, [runId, state?.status]);

  async function start() {
    if (!window.confirm(`Run an owner-only model review of up to ${maxClaims} claims? This performs up to ${maxClaims} searches and ${maxClaims} model operations (provider retries can add requests) and may incur charges. It will not change the saved report.`)) return;
    setError(''); setBusy(true);
    try { setState(await api.startChallenge(runId, { provider, max_claims: maxClaims })); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  async function download() {
    setError('');
    try {
      const response = await api.challenge(runId, { download: true });
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement('a');
      anchor.href = url; anchor.download = `groundwork-claim-challenge-${runId.slice(0, 12)}.json`;
      document.body.appendChild(anchor); anchor.click(); anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) { setError(errorMessage(err)); }
  }

  if (pending && !state) return <Loader label="Preparing claim challenge preflight…" />;
  if (!state) return <ErrorBanner message={error} />;
  const summary = state.summary || {};
  const processing = ['queued', 'running'].includes(state.status);
  const completed = state.mode === 'model_assisted' && state.status === 'completed';
  const cards = more ? state.assessments || [] : (state.assessments || []).slice(0, 4);
  return <section className="challenge-lab" aria-label="Claim Challenge Engine">
    <header className="challenge-header">
      <div><p className="eyebrow">NEW / PHASE 01 · CLAIM CHALLENGE ENGINE</p><h3>Challenge the claim.<br/><em>Not just the citation.</em></h3><p>Inspect the original quote, search for counter-evidence, and distinguish provisional model judgments from mechanical checks.</p></div>
      <div className="challenge-summary"><small>{completed ? 'MODEL-ASSISTED REVIEW' : 'EVIDENCE PREFLIGHT'}</small><strong>{summary.reviewed ?? 0}<span> / {summary.total_claims ?? 0}</span></strong><p>{completed ? 'Claims assessed with bounded external requests' : 'Claims semantically assessed so far'}</p></div>
    </header>
    <ErrorBanner message={error} onDismiss={() => setError('')} />
    <div className="challenge-notice"><Icon name="info" size={19}/><p>{state.notice || state.scope || 'Review does not establish factual accuracy.'}</p></div>
    {state.status === 'failed' && <p className="challenge-error" role="alert">{state.error} The original report and citations remain available.</p>}
    {processing && <div className="challenge-progress"><Icon name="loader" className="spin"/>Analyzing stored evidence and retrieving potential counter-evidence. The saved report is unchanged.</div>}
    {state.mode === 'preflight' && <div className="challenge-controls"><div className="challenge-controls-title"><strong>Enable model-assisted challenge</strong><span>Owner-only · no automatic requests · maximum 4 claims per run</span></div><label>Provider<select value={provider} onChange={e => setProvider(e.target.value)} disabled={!ready}><option value="gemini">Gemini</option><option value="anthropic">Claude</option></select></label><label>Claims<select value={maxClaims} onChange={e => setMaxClaims(Number(e.target.value))} disabled={!ready}>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{n}</option>)}</select></label><Button onClick={start} icon="search" loading={busy} disabled={!ready || !hasOwnerToken()}>Run challenge</Button><p className="challenge-controls-note">{!ready ? 'Live review is disabled on this public deployment. The no-key preflight below remains available.' : !hasOwnerToken() ? 'Enter the owner token in Settings to run model-assisted review.' : 'This runs real provider requests and may incur usage charges.'}</p></div>}
    {completed && <div className="challenge-counts"><div><strong>{summary.provisional_support ?? 0}</strong><span>Potential support</span></div><div><strong>{summary.provisional_contradiction ?? 0}</strong><span>Potential contradiction</span></div><div><strong>{summary.contested ?? 0}</strong><span>Contested</span></div><div><strong>{summary.insufficient ?? 0}</strong><span>Insufficient</span></div></div>}
    <div className="challenge-list-heading"><div><h4>Claim-by-claim review</h4><p>Only quotations present in the supplied source snapshots can appear as model-suggested evidence.</p></div><button className="challenge-export" onClick={download} disabled={processing}><Icon name="download" size={15}/> Export JSON</button></div>
    <div className="challenge-grid">{cards.map(item => <ClaimCard key={item.claim_id} item={item} onInspect={onInspect}/>)}</div>
    {(state.assessments || []).length > 4 && <button className="challenge-more" onClick={() => setMore(v => !v)}>{more ? 'Show fewer' : 'Show remaining'} claims</button>}
    {completed && <footer className="challenge-meta"><span>Model: {state.model || 'unknown'} · Provider: {state.provider}</span><span>Model calls: {state.usage?.llm_calls || 0} · Search attempts: {state.usage?.search_calls || 0}</span>{state.warnings?.map((w, i) => <p key={i}>{w}</p>)}</footer>}
    <p className="challenge-disclaimer">These are provisional evidence assessments, not truth labels. Contradiction search is limited and incomplete; the model can misunderstand even correctly quoted evidence. Open the original sources for final review.</p>
  </section>;
}
