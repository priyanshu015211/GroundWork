import React, { useEffect, useState } from 'react';
import BenchmarkDashboard from './BenchmarkDashboard.jsx';
import { api } from '../lib/api.js';
import { errorMessage } from '../lib/utils.js';
import { Badge, Button, ErrorBanner, Icon, Loader } from './Primitives.jsx';

function EvaluationChecks() {
  const [result, setResult] = useState(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState('');
  async function evaluate() {
    setPending(true); setError('');
    try { setResult(await api.evaluate()); }
    catch (err) { setError(errorMessage(err)); }
    finally { setPending(false); }
  }
  useEffect(() => { let mounted = true; api.evaluate().then((value) => { if (mounted) setResult(value); }).catch((err) => { if (mounted) setError(errorMessage(err)); }).finally(() => { if (mounted) setPending(false); }); return () => { mounted = false; }; }, []);
  const categories = [...new Set((result?.cases || []).map((item) => item.category))];

  return <div className="evaluation-page page-enter"><div className="page-heading"><div><p className="eyebrow">OPEN TO INSPECTION</p><h1>Show the checks.</h1><p>A useful answer should come with a way to inspect how it was produced.</p></div><Button variant="secondary" icon="refresh" loading={pending} onClick={evaluate}>Run checks again</Button></div><div className="evaluation-intro"><span className="evaluation-emblem"><Icon name="shield" size={35} /></span><div><h2>Deterministic checks.<br /><em>Honest boundaries.</em></h2><p>{result?.description || 'Inspect the behavior of the evidence and citation checks using fixed, repeatable cases.'}</p></div><div className="evaluation-score"><strong>{result ? result.passed : '—'}<span> / {result ? result.total : '—'}</span></strong><span>checks passed</span><Badge tone={result && result.passed === result.total ? 'green' : 'neutral'}>{result ? (result.passed === result.total ? 'All listed checks passed' : 'Review failed checks') : 'Waiting for results'}</Badge></div></div><div className="note evaluation-boundary"><Icon name="info" size={18} /><p>{result?.scope || 'These checks exercise code behavior on fixed fixtures. They do not measure model accuracy, factual correctness, or quality on arbitrary research topics.'}</p></div><ErrorBanner message={error} onRetry={evaluate} />{pending && !result ? <Loader label="Running deterministic checks…" /> : <div className="evaluation-groups">{categories.map((category) => <section className="evaluation-group" key={category}><header><h3>{category.replace(/_/g, ' ')}</h3><Badge>{result.cases.filter((item) => item.category === category).length} cases</Badge></header>{result.cases.filter((item) => item.category === category).map((item, index) => <div className="evaluation-case" key={`${item.name}-${index}`}><span className={`check-result ${item.passed ? 'passed' : 'failed'}`}><Icon name={item.passed ? 'check' : 'x'} size={16} /></span><div><strong>{item.name}</strong><p>{item.detail}</p></div><Badge tone={item.passed ? 'green' : 'red'}>{item.passed ? 'Passed' : 'Failed'}</Badge></div>)}</section>)}</div>}<div className="evaluation-bottom"><Icon name="layers" size={22} /><div><h3>Reproducible, without a provider account.</h3><p>These cases use fixed inputs. Running them makes no search or model calls.</p></div></div></div>;
}


export default function Evaluation() {
  const [tab, setTab] = useState('benchmark');
  return <div className="evaluation-stage"><nav className="evaluation-tabs" aria-label="Evaluation views">
    <button type="button" className={tab === 'benchmark' ? 'active' : ''} aria-pressed={tab === 'benchmark'} onClick={() => setTab('benchmark')}>Benchmark studio <span>Phase 02</span></button>
    <button type="button" className={tab === 'checks' ? 'active' : ''} aria-pressed={tab === 'checks'} onClick={() => setTab('checks')}>Integrity checks <span>15 checks</span></button>
  </nav>{tab === 'benchmark' ? <BenchmarkDashboard /> : <EvaluationChecks />}</div>;
}
