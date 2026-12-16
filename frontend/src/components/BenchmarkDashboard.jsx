import React, { useEffect, useMemo, useState } from 'react';
import { api } from '../lib/api.js';
import { errorMessage } from '../lib/utils.js';
import { classificationCells, inspectCases, KIND_NAMES, percent } from '../lib/benchmark.js';
import { Badge, Button, ErrorBanner, Icon, Loader } from './Primitives.jsx';

function ResultDownload({ kind, children, disabled = false }) {
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  async function download() {
    setWorking(true); setError('');
    try {
      const response = kind === 'review' ? await api.benchmarkReviewTemplate() : await api.benchmark({ download: true });
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const element = document.createElement('a');
      element.href = url;
      element.download = kind === 'review' ? 'groundwork-semantic-review-template.json' : 'groundwork-provenance-benchmark.json';
      document.body.append(element);
      element.click(); element.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1500);
    } catch (err) { setError(errorMessage(err)); }
    finally { setWorking(false); }
  }
  return <span className="bench-download-control"><Button variant="secondary" icon="download" loading={working} disabled={disabled} onClick={download}>{children}</Button>{error && <span role="alert" className="bench-download-error">{error}</span>}</span>;
}

function Metric({ label, value, hint, accent = false }) {
  return <div className={`bench-metric ${accent ? 'bench-metric-highlight' : ''}`}>
    <span>{label}</span><strong>{value}</strong><small>{hint}</small>
  </div>;
}

function Comparison({ systems, selected, setSelected }) {
  return <section className="bench-paper bench-comparison" aria-label="Benchmark comparison">
    <div className="bench-section-heading"><div><p className="eyebrow">THREE REPRODUCIBLE CHECKERS</p><h2>Same inputs. Different safeguards.</h2></div><Badge>48 fixtures each</Badge></div>
    <div className="bench-comparison-scroll"><table><thead><tr><th scope="col">System</th><th scope="col">Accuracy</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">F1</th><th scope="col">False acceptance</th></tr></thead><tbody>
      {systems.map((s) => <tr key={s.id} className={s.id === selected ? 'selected' : ''}>
        <th scope="row"><button type="button" onClick={() => setSelected(s.id)} aria-pressed={s.id === selected}>{s.name}{s.id === 'groundwork' && <span className="bench-recommended">Production validator</span>}</button></th>
        <td><span className="bench-measure"><span style={{ width: `${s.metrics.accuracy_all_cases * 100}%` }} />{percent(s.metrics.accuracy_all_cases)}</span></td>
        <td>{percent(s.metrics.precision)}</td><td>{percent(s.metrics.recall)}</td><td>{percent(s.metrics.f1)}</td><td>{percent(s.metrics.false_acceptance_rate)}</td>
      </tr>)}
    </tbody></table></div>
    <p className="bench-footnote">The tests are constructed from curated excerpts. Perfect scores mean these specific mutations were handled—not that research claims are factually correct.</p>
  </section>;
}

function FailureExplorer({ data, selected }) {
  const [kind, setKind] = useState('all');
  const [topic, setTopic] = useState('all');
  const [onlyErrors, setOnlyErrors] = useState(false);
  const [expanded, setExpanded] = useState(null);
  const [visible, setVisible] = useState(8);
  const topics = [...new Set(data.case_rows.map((c) => c.topic))];
  const cases = useMemo(() => inspectCases(data.case_rows, { kind, topic, system: selected, onlyErrors }),
    [data.case_rows, kind, topic, selected, onlyErrors]);
  useEffect(() => { setVisible(8); setExpanded(null); }, [kind, topic, onlyErrors, selected]);
  return <section className="bench-paper bench-explorer">
    <div className="bench-section-heading"><div><p className="eyebrow">REPRODUCIBLE FAILURE EXPLORER</p><h2>Open any test. Inspect the evidence.</h2></div><span className="bench-count">{cases.length} matching cases</span></div>
    <div className="bench-filters">
      <label>Mutation<select value={kind} onChange={(event) => setKind(event.target.value)}><option value="all">All mutations</option>{Object.entries(KIND_NAMES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Research topic<select value={topic} onChange={(event) => setTopic(event.target.value)}><option value="all">All topics</option>{topics.map((t) => <option key={t}>{t}</option>)}</select></label>
      <label className="bench-toggle"><input type="checkbox" checked={onlyErrors} onChange={(event) => setOnlyErrors(event.target.checked)} /> Only incorrect decisions</label>
    </div>
    <div className="bench-case-list">
      {cases.slice(0, visible).map((item) => { const predicted = item.predictions[selected]; const open = expanded === item.case_id; const correct = predicted === item.gold; return <div key={item.case_id} className={`bench-case ${correct ? '' : 'bench-case-wrong'}`}>
        <button className="bench-case-trigger" type="button" onClick={() => setExpanded(open ? null : item.case_id)} aria-expanded={open}>
          <span className={`bench-case-indicator ${correct ? 'pass' : 'fail'}`}><Icon name={correct ? 'check' : 'x'} size={15} /></span>
          <span className="bench-case-meta"><strong>{item.claim}</strong><small>{item.topic} · {KIND_NAMES[item.kind]}</small></span>
          <span className="bench-case-outcome"><em>{predicted === 'accepted' ? 'Accepted' : 'Rejected'}</em><small>Expected: {item.gold}</small></span>
          <Icon name={open ? 'down' : 'arrow'} size={17} />
        </button>
        {open && <div className="bench-case-detail"><p className="bench-detail-label">Claim's attributed source: <code>{item.source_id}</code></p><p className="bench-detail-label">Quotation submitted</p><blockquote>{item.quote}</blockquote><p className="bench-detail-label">Retained source excerpt</p><blockquote>{item.source_excerpt || 'No excerpt for the attributed source.'}</blockquote><p className="bench-evidence-note">Gold label: <strong>{item.gold}</strong>. This label evaluates quoted-text provenance only. It is not a semantic truth label.</p></div>}
      </div>; })}
      {!cases.length && <div className="bench-empty">No failures match the current filters. Try another baseline or mutation type.</div>}
    </div>
    {visible < cases.length && <button type="button" className="bench-more" onClick={() => setVisible((n) => n + 8)}>Show eight more cases <Icon name="down" size={16} /></button>}
  </section>;
}

function SessionTelemetry({ data, pending }) {
  return <section className="bench-paper bench-session"><div className="bench-section-heading"><div><p className="eyebrow">YOUR BROWSER SESSION</p><h2>Observed research activity.</h2></div><Badge>{data?.history_rows_sampled ?? '—'} recent runs</Badge></div>
    {pending ? <p>Loading saved run diagnostics…</p> : <div className="bench-session-grid">
      {(data?.groups || []).map((g) => <div className="bench-session-tile" key={g.mode}><span>{g.mode === 'live' ? 'Live research' : 'Curated demos'}</span><strong>{g.completed} <small>/ {g.runs_seen} completed</small></strong><p>Average recorded duration: {g.mean_run_duration_ms === null ? 'Not measured' : `${g.mean_run_duration_ms.toLocaleString()} ms`}</p><p>Plan-question coverage: {percent(g.mean_plan_question_coverage)}</p></div>)}
    </div>}
    <p className="bench-footnote">These are run-level observations for this browser only. Coverage measures answered plan questions, not correct answers. No USD provider cost is estimated.</p>
  </section>;
}

export default function BenchmarkDashboard() {
  const [data, setData] = useState(null);
  const [session, setSession] = useState(null);
  const [pending, setPending] = useState(true);
  const [sessionPending, setSessionPending] = useState(true);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState('groundwork');
  async function load() {
    setPending(true); setError('');
    try { setData(await api.benchmark()); }
    catch (err) { setError(errorMessage(err)); }
    finally { setPending(false); }
  }
  useEffect(() => { let active = true;
    api.benchmark().then((value) => { if (active) setData(value); }).catch((err) => { if (active) setError(errorMessage(err)); }).finally(() => { if (active) setPending(false); });
    api.benchmarkRuns().then((value) => { if (active) setSession(value); }).catch(() => {}).finally(() => { if (active) setSessionPending(false); });
    return () => { active = false; };
  }, []);
  const current = data?.systems?.find((s) => s.id === selected) || data?.systems?.[0];
  const metrics = current?.metrics;
  return <div className="benchmark-page page-enter">
    <header className="bench-hero"><div><p className="eyebrow">EVALUATION STUDIO / PHASE 02</p><h1>Don't just generate.<br /><em>Measure the evidence.</em></h1><p>See exactly where citation checks succeed, fail, or cannot answer the question.</p></div><div className="bench-hero-mark" aria-hidden="true"><Icon name="activity" size={51} /><span>02 / 05</span></div></header>
    <div className="bench-actions"><span><strong>Reproducible suite</strong> · Zero provider calls · No secret keys</span><div><Button icon="refresh" variant="secondary" loading={pending} onClick={load}>Run benchmark</Button><ResultDownload>Export JSON</ResultDownload><ResultDownload kind="review">Human-review worksheet</ResultDownload></div></div>
    <ErrorBanner message={error} onRetry={load} />
    {pending && !data ? <Loader label="Scoring the provenance fixtures…" /> : data && <>
      <section className="bench-dataset" aria-label="Benchmark dataset provenance"><div><strong>{data.dataset.total}</strong><span>labelled fixtures</span></div><div><strong>{data.dataset.topics}</strong><span>research topics</span></div><div><strong>{data.dataset.positive} / {data.dataset.negative}</strong><span>valid / tampered</span></div><div><strong>No</strong><span>human semantic labels</span></div></section>
      <div className="bench-scope"><Icon name="info" size={20} /><p><strong>What these numbers mean:</strong> {data.scope}</p></div>
      <div className="bench-system-picker" aria-label="Select evaluated system">{data.systems.map((s) => <button type="button" key={s.id} className={current.id === s.id ? 'is-active' : ''} onClick={() => setSelected(s.id)} aria-pressed={current.id === s.id}>{s.name}</button>)}</div>
      <div className="bench-kpis"><Metric accent label="Correct across all fixtures" value={percent(metrics.accuracy_all_cases)} hint={`${metrics.confusion.tp + metrics.confusion.tn} of ${metrics.total} correct`} /><Metric label="Precision · valid quotations" value={percent(metrics.precision)} hint="Accepted quotations that are genuinely present" /><Metric label="Recall · valid quotations" value={percent(metrics.recall)} hint="Valid quotations successfully accepted" /><Metric label="False acceptance" value={percent(metrics.false_acceptance_rate)} hint={`${metrics.confusion.fp} invalid quotations wrongly accepted`} /></div>
      <div className="bench-paired"><Comparison systems={data.systems} selected={selected} setSelected={setSelected} /><section className="bench-paper bench-confusion"><div className="bench-section-heading"><div><p className="eyebrow">CLASSIFICATION BREAKDOWN</p><h2>What the checker decided.</h2></div></div><div className="bench-matrix">{classificationCells(metrics.confusion).map((cell) => <div className={`bench-cell bench-cell-${cell.tone}`} key={cell.key}><span>{cell.label}</span><strong>{cell.count}</strong></div>)}</div><p className="bench-footnote">The positive class means matching quotation provenance; not factual correctness. Coverage: {percent(metrics.coverage)}; F1: {percent(metrics.f1)}.</p></section></div>
      <FailureExplorer data={data} selected={selected} />
      <SessionTelemetry data={session} pending={sessionPending} />
      <section className="bench-limits"><div><p className="eyebrow">INTERPRETATION MATTERS</p><h2>What this benchmark cannot prove.</h2><p>The {data.semantic_limitations.unscored_probes} meaning-inversion demonstrations are intentionally excluded from the scored suite. A quotation can match perfectly even when the attached claim is unsupported or misleading.</p></div><ul>{data.not_measured.map((item) => <li key={item}>{item}</li>)}</ul></section>
      <div className="bench-repro">Dataset SHA-256 <code>{data.dataset.sha256}</code><span>Version {data.dataset.version} · Deterministic mutation labels · No independent human assessment</span></div>
    </>}
  </div>;
}
