import React, { useCallback, useEffect, useState } from 'react';
import { api } from '../lib/api.js';
import { errorMessage } from '../lib/utils.js';
import { Badge, Button, ErrorBanner, Icon, Loader } from './Primitives.jsx';
import ClaimChallenge from './ClaimChallenge.jsx';

function Stat({ value, label, description }) {
  return <div className="integrity-stat"><strong>{value}</strong><span>{label}</span><small>{description}</small></div>;
}

function Challenge({ item, index }) {
  const limited = !item.applicable;
  const blindSpot = !item.expected_detection;
  const passed = !blindSpot && !limited && item.detected;
  return <article className={`integrity-probe ${blindSpot ? 'probe-boundary' : passed ? 'probe-detected' : 'probe-missed'}`}>
    <div className="integrity-probe-head"><span className="integrity-probe-index">0{index + 1} / ADVERSARIAL PROBE</span><span className={`integrity-probe-state ${blindSpot ? 'is-boundary' : passed ? 'is-detected' : 'is-warning'}`}><Icon name={passed ? 'check' : blindSpot ? 'info' : 'warning'} size={14} />{limited ? 'Not applicable' : blindSpot ? 'Blind spot' : passed ? 'Detected' : 'Not detected'}</span></div>
    <h4>{item.title}</h4><p>{item.explanation}</p>
    <div className="integrity-probe-footer"><span>{blindSpot ? 'Human interpretation required' : 'Deterministic provenance test'}</span><Icon name={passed ? 'shield' : blindSpot ? 'search' : 'warning'} size={18}/></div>
  </article>;
}

export default function IntegrityLab({ runId, onInspect }) {
  const [result, setResult] = useState(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [allQueue, setAllQueue] = useState(false);
  const load = useCallback(async () => {
    setPending(true); setError('');
    try { setResult(await api.audit(runId)); }
    catch (err) { setError(errorMessage(err)); }
    finally { setPending(false); }
  }, [runId]);
  useEffect(() => { let cancelled = false; api.audit(runId).then((data) => { if (!cancelled) setResult(data); }).catch((err) => { if (!cancelled) setError(errorMessage(err)); }).finally(() => { if (!cancelled) setPending(false); }); return () => { cancelled = true; }; }, [runId]);

  async function download() {
    setDownloading(true); setError('');
    try {
      const response = await api.audit(runId, { download: true });
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url; anchor.download = `groundwork-integrity-${runId.slice(0, 12)}.json`;
      document.body.appendChild(anchor); anchor.click(); anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) { setError(errorMessage(err)); }
    finally { setDownloading(false); }
  }

  if (pending && !result) return <Loader label="Checking this report's evidence trail..." />;
  if (error && !result) return <ErrorBanner message={error} onRetry={load} />;
  if (!result) return null;
  const summary = result.summary;
  const queue = allQueue ? result.review_queue : result.review_queue.slice(0, 5);
  return <div className="integrity-lab">
    <header className="integrity-hero"><div className="integrity-hero-content"><p className="eyebrow">GROUNDWORK / INTEGRITY LAB</p><h2>Trust the process.<br/><em>Challenge the proof.</em></h2><p>Every cited research brief deserves an inspection. We check its provenance, then attack the links to show what holds up - and what still needs a human.</p><div className="integrity-hero-actions"><Button icon="refresh" variant="secondary" onClick={load} loading={pending}>Replay checks</Button><button className="integrity-export" onClick={download} disabled={downloading}><Icon name="download" size={17}/>{downloading ? 'Preparing audit...' : 'Export audit JSON'}</button></div></div><aside className="integrity-check-result"><span>MECHANICAL PROVENANCE</span><strong>{summary.checks_passed}<small> / {summary.checks_total}</small></strong><div className="integrity-check-bar"><span style={{width: `${summary.checks_total ? 100 * summary.checks_passed / summary.checks_total : 0}%`}}/></div><p>Checks passed on stored data. This is <b>not</b> a truth or accuracy score.</p></aside></header>
    <ErrorBanner message={error} onRetry={load} onDismiss={() => setError('')} />
    <ClaimChallenge runId={runId} onInspect={onInspect} />
    <div className="integrity-stats"><Stat value={`${summary.quote_matches}/${summary.total_claims}`} label="Matched quotations" description="Present in retained source text" /><Stat value={`${summary.cited_paragraphs}/${summary.report_paragraphs}`} label="Cited paragraphs" description="Structured claim references" /><Stat value={summary.distinct_domains} label="Source domains" description="Not a measure of independence" /><Stat value={summary.unresolved_gaps} label="Open questions" description="Still awaiting resolution" /></div>
    <section className="integrity-section"><div className="integrity-section-title"><div><p className="eyebrow">01 / BREAK IT ON PURPOSE</p><h3>Adversarial stress tests</h3><p>Each probe runs against a disposable copy of this report. Your saved evidence is never altered.</p></div><Badge tone="neutral">{summary.tampering_detected}/{summary.tampering_tested} detected</Badge></div><div className="integrity-probes">{result.attacks.map((item,index) => <Challenge key={item.id} item={item} index={index} />)}</div></section>
    <div className="integrity-columns"><section className="integrity-section integrity-verifications"><div className="integrity-section-title"><div><p className="eyebrow">02 / MECHANICAL CHECKS</p><h3>What the code can prove.</h3></div></div><div className="integrity-checks">{result.checks.map((item) => <div className="integrity-check-row" key={item.id}><span className={item.passed ? 'integrity-check-ok' : 'integrity-check-no'}><Icon name={item.passed ? 'check' : 'x'} size={17}/></span><div><strong>{item.title}</strong><p>{item.detail}</p></div></div>)}</div></section><section className="integrity-section integrity-review"><div className="integrity-section-title"><div><p className="eyebrow">03 / HUMAN REVIEW</p><h3>What still needs judgment.</h3></div></div><div className="integrity-review-list">{queue.map(item => <div className="integrity-review-item" key={item.id}><span className={`integrity-review-kind ${item.priority === 'high' ? 'high' : ''}`}>{item.priority === 'high' ? 'Fix needed' : item.kind === 'open-question' ? 'Open question' : 'Review'}</span><h4>{item.title}</h4><p>{item.detail}</p>{item.claim_id && <button onClick={() => onInspect(item.claim_id)} className="integrity-review-link">Inspect {item.claim_id.toUpperCase()} <Icon name="arrow" size={14}/></button>}</div>)}{result.review_queue.length > 5 && <button className="integrity-show-more" onClick={() => setAllQueue((value) => !value)}>{allQueue ? 'Show fewer' : `Show all ${result.review_queue.length} review items`} <Icon name="down" size={14}/></button>}</div></section></div>
    <footer className="integrity-boundary"><span className="integrity-boundary-mark"><Icon name="info" size={22}/></span><div><h3>The important limitation.</h3><p>{result.scope}</p><p>Even a perfect quote match cannot determine whether a quote is misleading, outdated, cherry-picked, or misinterpreted. Source credibility and semantic support require additional review.</p></div></footer>
  </div>;
}
