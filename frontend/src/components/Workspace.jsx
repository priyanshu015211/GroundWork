import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, EmptyState, Icon, InlineText, Modal, StatusBadge } from './Primitives.jsx';
import IntegrityLab from './IntegrityLab.jsx';
import { dateLabel, durationLabel, filterEvidence, graphConnections, isActive, percent, safeUrl } from '../lib/utils.js';

const TABS = [['report', 'Report', 'file'], ['evidence', 'Evidence', 'quote'], ['sources', 'Sources', 'globe'], ['map', 'Research map', 'diagram'], ['activity', 'Activity', 'activity'], ['integrity', 'Integrity Lab', 'shield']];
const STAGES = [['planning', 'Plan', 'layers'], ['searching', 'Search', 'search'], ['extracting', 'Ground', 'link'], ['reviewing', 'Review', 'shield'], ['writing', 'Write', 'file']];

export function Welcome({ examples, runs, onNew, onOpenRun, onHistory, onHow }) {
  return <div className="welcome page-enter">
    <section className="welcome-hero">
      <div className="hero-copy"><span className="eyebrow"><span className="tiny-line" /> THE EVIDENCE-FIRST RESEARCH STUDIO</span><h1>Research,<br /><em>with receipts.</em></h1><p>From your first question to your final conclusion, every claim has a trail worth following.</p><div className="hero-actions"><Button icon="plus" onClick={() => onNew()}>Start a research project</Button><button className="text-button" onClick={onHow}>See how it works <Icon name="arrow" size={16} /></button></div><div className="hero-footnote"><span className="small-check"><Icon name="check" size={12} /></span>Explore a curated case. No API keys needed.</div></div>
      <div className="hero-visual" aria-label="From question to sourced claim to a cited report">
        <div className="visual-grid" />
        <span className="visual-caption">THE PATH TO AN ANSWER</span>
        <svg className="hero-lines" viewBox="0 0 430 350" aria-hidden="true"><path d="M125 80C125 160 290 120 290 195M125 80C125 175 110 160 110 250M290 195C290 270 255 250 255 310M110 250C110 300 255 250 255 310" /><circle cx="125" cy="115" r="4" /><circle cx="290" cy="234" r="4" /><circle cx="170" cy="272" r="4" /></svg>
        <div className="visual-card visual-question"><span className="visual-icon"><Icon name="search" size={17} /></span><div><small>01 / THE QUESTION</small><strong>What does the evidence say?</strong></div></div>
        <div className="visual-card visual-evidence"><span className="visual-icon light"><Icon name="quote" size={18} /></span><div><small>02 / THE EVIDENCE</small><strong>Claims, with their sources.</strong><div className="mini-source"><span /> Exact source excerpt</div></div><span className="visual-card-corner"><Icon name="check" size={13} /></span></div>
        <div className="visual-source"><Icon name="globe" size={15} /><span>Original source</span><Icon name="external" size={12} /></div>
        <div className="visual-report"><Icon name="file" size={18} /><span>A report you can inspect</span></div>
        <span className="visual-bottom">EVERY CONNECTION IS OPEN TO INSPECTION.</span>
      </div>
    </section>
    <div className="capability-strip" aria-label="Platform capabilities"><div><span className="capability-icon"><Icon name="link" size={18}/></span><span><strong>Inspect every claim</strong><small>Follow citations to their exact source excerpts</small></span></div><div><span className="capability-icon"><Icon name="shield" size={18}/></span><span><strong>See what’s unresolved</strong><small>Honest limitations, not black-box certainty</small></span></div><div><span className="capability-icon"><Icon name="download" size={18}/></span><span><strong>Take the research with you</strong><small>Download a report or full evidence bundle</small></span></div></div>
    <section className="example-section"><div className="section-heading"><div><p className="eyebrow">A GOOD PLACE TO BEGIN</p><h2>Put a question to work.</h2></div><Badge tone="neutral">Curated research cases</Badge></div><div className="example-grid">{examples.map((example, index) => <button className="example-card" key={example.id} onClick={() => onNew(example.id)}><div className="example-top"><span className="case-number">0{index + 1}</span><span className={`case-glyph case-glyph-${index % 3}`}><Icon name={['layers', 'diagram', 'spark'][index % 3]} size={23} /></span></div><div className="case-tags">{(example.tags || []).slice(0, 2).map((tag) => <span key={tag}>{tag}</span>)}</div><h3>{example.title}</h3><p>{example.description}</p><div className="example-footer"><span>{example.source_count} source snapshots</span><span className="case-arrow"><Icon name="arrow" size={18} /></span></div></button>)}</div></section>
    <section className="recent-section"><div className="section-heading"><div><p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p><h2>Recent research</h2></div>{runs.length > 0 && <button className="text-button" onClick={onHistory}>View history <Icon name="arrow" size={16} /></button>}</div>{runs.length ? <div className="recent-list">{runs.slice(0, 3).map((run) => <button className="recent-row" key={run.id} onClick={() => onOpenRun(run.id)}><span className="row-icon"><Icon name="file" /></span><div className="row-main"><strong>{run.topic}</strong><span>{run.mode === 'demo' ? 'Curated demo' : 'Live research'} <span className="inline-dot">·</span> {dateLabel(run.created_at, true)}</span></div><StatusBadge status={run.status} /><Icon name="arrow" size={18} /></button>)}</div> : <div className="first-run-card"><span className="first-run-icon"><Icon name="clock" size={25} /></span><div><h3>Your research, kept in one place.</h3><p>Run a case to build your first report. You can return to the evidence and export it any time.</p></div><Button variant="secondary" icon="arrow" onClick={() => onNew(examples[0]?.id)}>Try a case</Button></div>}</section>
    <div className="workspace-bottom"><span>GroundWork / Research you can trace.</span><span>Built around evidence, open to questions.</span></div>
  </div>;
}

export default function Workspace({ run, onNew, onCancel, onExport, busy, pollingError, onRefresh }) {
  const [tab, setTab] = useState('report');
  const [claimId, setClaimId] = useState(null);
  const [questionId, setQuestionId] = useState('');
  const [sourceId, setSourceId] = useState('');
  const closeEvidence = useCallback(() => setClaimId(null), []);
  const claims = run.claims || [];
  const sources = run.sources || [];
  const active = isActive(run);
  const metrics = run.metrics || {};
  const selectedClaim = claims.find((claim) => claim.id === claimId);
  const selectedSource = selectedClaim && sources.find((source) => source.id === selectedClaim.source_id);
  const selectedQuestion = selectedClaim && (run.questions || []).find((question) => question.id === selectedClaim.question_id);
  const stageIndex = run.status === 'completed' ? STAGES.length : STAGES.findIndex(([key]) => key === run.stage);

  const inspectQuestion = (id) => { setQuestionId(id); setTab('evidence'); };
  const inspectSource = (id) => { setSourceId(id); setTab('sources'); };
  const onTabKey = (event, index) => {
    let next;
    if (event.key === 'ArrowRight') next = (index + 1) % TABS.length;
    else if (event.key === 'ArrowLeft') next = (index + TABS.length - 1) % TABS.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = TABS.length - 1;
    if (next === undefined) return;
    event.preventDefault(); setTab(TABS[next][0]);
    document.getElementById(`tab-${TABS[next][0]}`)?.focus();
  };

  return <div className="research-workspace page-enter">
    <div className="run-eyebrow"><span className="eyebrow">RESEARCH WORKSPACE</span><span className="quiet">Started {dateLabel(run.created_at, true)}</span></div>
    <div className="run-heading"><div><div className="run-badges"><Badge tone={run.mode === 'demo' ? 'amber' : 'green'}>{run.mode === 'demo' ? 'CURATED DEMO' : 'LIVE RESEARCH'}</Badge><StatusBadge status={run.status} /></div><h1>{run.topic}</h1></div><div className="run-actions">{active && <Button variant="secondary" icon="stop" onClick={onCancel} loading={busy === 'cancel'}>Cancel run</Button>}{run.status === 'completed' && <details className="export-menu"><summary className="button button-secondary"><Icon name="download" size={16} />Export<Icon name="down" size={14} /></summary><div className="export-options">{[['markdown', 'Markdown report', '.md'], ['html', 'Printable report', '.html'], ['json', 'Full evidence bundle', '.json']].map(([format, label, ext]) => <button key={format} onClick={(event) => { event.currentTarget.closest('details').removeAttribute('open'); onExport(format); }}><Icon name={format === 'json' ? 'layers' : 'file'} size={17} /><span>{label}<small>{ext}</small></span></button>)}</div></details>}<Button variant="secondary" icon="plus" onClick={() => onNew()}>New research</Button></div></div>
    {run.mode === 'demo' && <div className="demo-banner"><span><Icon name="play" size={15} /><strong>Demo research</strong></span><p>This case uses curated source snapshots. No live searches or model calls were made.</p></div>}
    {(active || run.status === 'cancelled' || run.status === 'failed') && <section className="progress-card" aria-label="Research progress"><div className="progress-top"><div><span className={`live-dot ${active ? 'pulse' : ''}`} /><strong>{active ? (run.events?.at(-1)?.message || 'Getting your research ready…') : run.status === 'cancelled' ? 'Research was cancelled.' : 'The research could not be completed.'}</strong></div><span>{Math.round(run.progress || 0)}%</span></div><div className="progress-track"><span style={{ width: `${Math.max(0, Math.min(100, run.progress || 0))}%` }} /></div><div className="research-stages">{STAGES.map(([key, label, icon], index) => <div key={key} className={`research-stage ${stageIndex > index ? 'done' : stageIndex === index ? 'current' : ''}`}><Icon name={stageIndex > index ? 'check' : icon} size={16} /><span>{label}</span></div>)}</div>{run.error && <p className="run-error" role="alert"><Icon name="warning" size={16} />{run.error}</p>}{pollingError && <p className="run-error" role="alert">{pollingError}<button className="text-button" onClick={onRefresh}>Reconnect</button></p>}</section>}
    <div className="metrics-row"><Metric label="Sources collected" value={sources.length} detail="Distinct sources in this run" icon="globe" /><Metric label="Evidence quotes" value={`${claims.filter((claim) => claim.evidence_status === 'verified').length}/${claims.length}`} detail="Exact quotes found in source text" icon="quote" /><Metric label="Plan coverage" value={percent(metrics.coverage)} detail="Plan questions assessed as answered" icon="layers" /><Metric label="Citation references" value={percent(metrics.citation_validity)} detail="References that resolve to known claims" icon="link" /></div>
    {run.status === 'completed' && <button className="integrity-discovery" onClick={() => setTab('integrity')}><span className="integrity-discovery-icon"><Icon name="shield" size={21}/></span><span><strong>NEW / INTEGRITY LAB</strong><span>Challenge this report. See which citation attacks are detected - and which still need your judgment.</span></span><span className="integrity-discovery-action">Stress-test this report <Icon name="arrow" size={16}/></span></button>}
    <div className="results-tabs" role="tablist" aria-label="Research results">{TABS.map(([key, label, icon], index) => <button id={`tab-${key}`} role="tab" aria-selected={tab === key} aria-controls={`panel-${key}`} tabIndex={tab === key ? 0 : -1} key={key} onKeyDown={(event) => onTabKey(event, index)} onClick={() => { setTab(key); if (key !== 'evidence') setQuestionId(''); }}><Icon name={icon} size={17} />{label}{key === 'evidence' && claims.length > 0 && <span className="tab-count">{claims.length}</span>}</button>)}</div>
    <div className="result-panel" id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
      {tab === 'report' && <div className="report-layout"><ReportPanel run={run} onClaim={setClaimId} onRetry={() => onNew(run.example_id)} /><aside className="research-aside"><ResearchPlan run={run} onQuestion={inspectQuestion} /><ResearchNotes run={run} onClaim={setClaimId} /></aside></div>}
      {tab === 'evidence' && <EvidencePanel claims={claims} sources={sources} onClaim={setClaimId} questionId={questionId} onClearQuestion={() => setQuestionId('')} />}
      {tab === 'sources' && <SourcesPanel sources={sources} claims={claims} onClaim={setClaimId} selectedId={sourceId} />}
      {tab === 'map' && <ResearchMap run={run} onClaim={setClaimId} onQuestion={inspectQuestion} onSource={inspectSource} />}
      {tab === 'activity' && <ActivityPanel run={run} />}
      {tab === 'integrity' && (run.status === 'completed' ? <IntegrityLab runId={run.id} onInspect={setClaimId}/> : <EmptyState icon="shield" title="Complete a report to stress-test its evidence.">The Integrity Lab runs reproducible checks against a finished research brief.</EmptyState>)}
    </div>
    {run.warnings?.length > 0 && <details className="run-warnings"><summary><Icon name="info" size={16} />Run notes and limitations <span>{run.warnings.length}</span><Icon name="down" size={15} /></summary><ul>{run.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul></details>}
    {selectedClaim && <EvidenceDrawer claim={selectedClaim} source={selectedSource} question={selectedQuestion} onClose={closeEvidence} />}
  </div>;
}

function Metric({ label, value, detail, icon }) {
  return <div className="metric"><div className="metric-label">{label}<Icon name={icon} size={16} /></div><strong>{value}</strong><span>{detail}</span></div>;
}

function ReportPanel({ run, onClaim, onRetry }) {
  if (!run.report) return <div className="report-placeholder"><EmptyState icon={run.status === 'failed' ? 'warning' : 'file'} title={isActive(run) ? 'The answer is taking shape.' : 'No finished report yet.'} action={!isActive(run) && <Button variant="secondary" onClick={onRetry} icon="refresh">Start another run</Button>}>{isActive(run) ? 'GroundWork is collecting evidence and reviewing the findings. Your report will appear here when it is ready.' : 'You can still inspect any evidence collected before this run stopped.'}</EmptyState>{isActive(run) && <div className="report-skeleton" aria-hidden="true"><span /><span /><span /><span /></div>}</div>;
  const report = run.report;
  return <article className="report-document"><header className="report-heading"><span className="eyebrow">THE RESEARCH BRIEF</span><span className="report-mark"><Icon name="file" size={17} /></span><h2>{report.title}</h2><p className="report-byline">{run.mode === 'demo' ? 'Curated case' : 'Research synthesis'} <span>·</span> {run.sources?.length || 0} sources <span>·</span> {dateLabel(run.finished_at || run.updated_at)}</p></header><section className="executive-brief"><div className="brief-label"><span />EXECUTIVE SUMMARY</div><p><InlineText text={report.summary} /></p></section>{(report.sections || []).map((section, index) => <section className="report-section" key={`${section.heading}-${index}`}><div className="report-section-title"><span>{String(index + 1).padStart(2, '0')}</span><h3>{section.heading}</h3></div>{(section.paragraphs || []).map((paragraph, i) => <p key={i}><InlineText text={paragraph.text} />{' '}{(paragraph.claim_ids || []).map((id) => <button key={id} className="citation" onClick={() => onClaim(id)} aria-label={`Inspect evidence ${id}`}>{id.toUpperCase()}</button>)}</p>)}</section>)}{report.limitations?.length > 0 && <section className="report-limitations"><h3><Icon name="info" size={17} />What this research does not establish</h3><ul>{report.limitations.map((item, index) => <li key={index}><InlineText text={item} /></li>)}</ul></section>}<footer className="report-footer"><Icon name="link" size={15} /><span>Click any citation to inspect the claim and its source excerpt.</span></footer></article>;
}

function ResearchPlan({ run, onQuestion }) {
  return <section className="aside-card plan-card"><div className="aside-heading"><Icon name="layers" size={17} /><h3>Research plan</h3><span>{run.questions?.length || 0}</span></div>{run.questions?.length ? <ol className="question-list">{run.questions.map((question, index) => <li key={question.id}><button onClick={() => onQuestion(question.id)}><span className={`question-number ${question.status === 'answered' ? 'answered' : ''}`}>{question.status === 'answered' ? <Icon name="check" size={13} /> : index + 1}</span><div><strong>{question.text}</strong><span>{question.status === 'answered' ? 'Evidence collected' : question.status === 'partial' ? 'Partially addressed' : 'Open question'}</span></div></button></li>)}</ol> : <p className="aside-empty">The research plan will appear once the question has been broken down.</p>}<p className="aside-caption">Select a question to see its evidence.</p></section>;
}

function ResearchNotes({ run, onClaim }) {
  return <><section className="aside-card"><div className="aside-heading"><Icon name="search" size={17} /><h3>Open questions</h3></div>{run.gaps?.length ? <ul className="gap-list">{run.gaps.map((gap, i) => <li key={i}>{gap}</li>)}</ul> : <p className="aside-empty">{isActive(run) ? 'Gaps will appear as the evidence is reviewed.' : 'No unresolved questions were recorded by this run. This is not a completeness guarantee.'}</p>}</section>{run.contradictions?.length > 0 && <section className="aside-card tension-card"><div className="aside-heading"><Icon name="warning" size={17} /><h3>Tensions to inspect</h3></div>{run.contradictions.map((item, index) => <div className="tension" key={index}><strong>{item.title}</strong><p>{item.detail}</p>{(item.claim_ids || []).map((id) => <button className="citation" key={id} onClick={() => onClaim(id)}>{id.toUpperCase()}</button>)}</div>)}</section>}<div className="evidence-note"><Icon name="shield" size={20} /><h4>Traceable, not infallible.</h4><p>A matched quote confirms that text appears in a source. It does not prove the claim is true or that the source supports the interpretation.</p></div></>;
}

function EvidencePanel({ claims, sources, onClaim, questionId, onClearQuestion }) {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('all');
  const visible = useMemo(() => filterEvidence(claims, sources, query, status, questionId), [claims, sources, query, status, questionId]);
  return <section className="evidence-panel"><div className="panel-heading"><div><h2>The evidence ledger.</h2><p>Inspect the claims, the quoted text, and where each one came from.</p></div><Badge>{claims.length} claims</Badge></div><div className="filter-row"><div className="search-input"><Icon name="search" size={18} /><input aria-label="Search evidence" placeholder="Search claims or sources…" value={query} onChange={(event) => setQuery(event.target.value)} /></div><select aria-label="Filter evidence status" value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">All evidence</option><option value="verified">Quote matched</option><option value="unverified">Needs review</option></select>{questionId && <button className="filter-chip" onClick={onClearQuestion}>Question {questionId.toUpperCase()}<Icon name="x" size={14} /></button>}</div><div className="evidence-definition"><Icon name="info" size={16} />“Quote matched” means text was found in the source excerpt. It is not a fact check.</div>{visible.length ? <div className="evidence-list">{visible.map((claim) => {
    const source = sources.find((item) => item.id === claim.source_id);
    return <button className="evidence-card" key={claim.id} onClick={() => onClaim(claim.id)}><div className="evidence-card-top"><span className="evidence-id">{claim.id.toUpperCase()}</span><Badge tone={claim.evidence_status === 'verified' ? 'green' : 'amber'}>{claim.evidence_status === 'verified' ? <><Icon name="check" size={12} />Quote matched</> : 'Needs review'}</Badge><Icon name="arrow" size={17} /></div><h3>{claim.text}</h3><blockquote>{claim.quote}</blockquote><div className="evidence-source"><Icon name="globe" size={14} /><span>{source?.title || 'Source not available'}</span><span className="quiet">{source?.domain}</span></div></button>;
  })}</div> : <EmptyState icon="search" title={claims.length ? 'No matching evidence.' : 'Evidence will appear here.'}>{claims.length ? 'Try another search or clear your filters.' : 'Accepted claims will be linked to a source and an exact excerpt as the research progresses.'}</EmptyState>}</section>;
}

function SourcesPanel({ sources, claims, onClaim, selectedId }) {
  useEffect(() => {
    if (selectedId) document.getElementById(`source-card-${selectedId}`)?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [selectedId]);
  return <section><div className="panel-heading"><div><h2>Go straight to the source.</h2><p>The original references behind this research, with the excerpts retained for inspection.</p></div><Badge>{sources.length} sources</Badge></div>{sources.length ? <div className="source-grid">{sources.map((source) => {
    const link = safeUrl(source.url), related = claims.filter((claim) => claim.source_id === source.id);
    return <article id={`source-card-${source.id}`} className={`source-card ${selectedId === source.id ? 'source-highlight' : ''}`} key={source.id}><div className="source-top"><span className="source-favicon">{(source.domain || source.title || 'S').replace(/^www\./, '').slice(0, 1).toUpperCase()}</span><div><span>{source.domain}</span><small>{source.kind || 'Web source'}</small></div><span className="source-id">{source.id.toUpperCase()}</span></div><h3>{link ? <a href={link} target="_blank" rel="noopener noreferrer">{source.title}<Icon name="external" size={15} /></a> : source.title}</h3><blockquote>{source.excerpt || 'No excerpt available.'}</blockquote><div className="source-claims"><span>Linked claims</span>{related.length ? related.map((claim) => <button key={claim.id} className="citation" onClick={() => onClaim(claim.id)}>{claim.id.toUpperCase()}</button>) : <span className="quiet">None accepted</span>}</div><footer><span>Snapshot {dateLabel(source.retrieved_at)}</span>{link && <a href={link} target="_blank" rel="noopener noreferrer">Read source <Icon name="arrow" size={14} /></a>}</footer></article>;
  })}</div> : <EmptyState icon="globe" title="No sources collected yet.">The source list will fill as the research collects references.</EmptyState>}</section>;
}

function wrapLabel(text, max = 28, lines = 3) {
  const words = String(text).split(/\s+/), result = [''];
  for (const word of words) {
    const index = result.length - 1;
    if (`${result[index]} ${word}`.trim().length > max && result[index]) {
      if (result.length === lines) { result[index] = `${result[index].replace(/\W+$/, '')}…`; break; }
      result.push(word);
    } else result[index] = `${result[index]} ${word}`.trim();
  }
  return result;
}

function ResearchMap({ run, onClaim, onQuestion, onSource }) {
  const questions = run.questions || [], claims = run.claims || [], sources = run.sources || [];
  const connections = graphConnections(run);
  const height = Math.max(400, Math.max(questions.length, claims.length, sources.length) * 102 + 100);
  const columns = [[questions, 20, 'question', onQuestion], [claims, 343, 'claim', onClaim], [sources, 666, 'source', onSource]];
  const nodes = columns.flatMap(([items, x, kind, onSelect]) => items.map((item, index) => ({ ...item, x, y: 58 + index * (height - 120) / Math.max(1, items.length), kind, onSelect })));
  const nodeMap = new Map(nodes.map((node) => [node.id, node]));
  return <section><div className="panel-heading"><div><h2>Follow the connections.</h2><p>A map of the actual questions, claims, and sources in this run. Select a node to inspect it.</p></div><Badge>{connections.length} connections</Badge></div>{claims.length ? <><div className="map-legend"><span><i className="legend-question" />Research question</span><span><i className="legend-claim" />Evidence claim</span><span><i className="legend-source" />Source reference</span></div><p className="map-mobile-hint">Swipe sideways to explore the full map.</p><div className="map-canvas"><svg viewBox={`0 0 930 ${height}`} width="930" height={height} role="group" aria-label="Research evidence connections"><text x="23" y="27" className="map-column-label">QUESTIONS</text><text x="346" y="27" className="map-column-label">CLAIMS</text><text x="669" y="27" className="map-column-label">SOURCES</text>{connections.map((edge, index) => {
    const from = nodeMap.get(edge.from), to = nodeMap.get(edge.to);
    return <path key={`${edge.from}-${edge.to}-${index}`} d={`M${from.x + 244},${from.y + 36} C${from.x + 285},${from.y + 36} ${to.x - 40},${to.y + 36} ${to.x},${to.y + 36}`} className={`map-edge edge-${edge.type}`} />;
  })}{nodes.map((node) => <g key={`${node.kind}-${node.id}`} className={`map-node map-node-${node.kind}`} role="button" tabIndex={0} aria-label={`Inspect ${node.kind} ${node.id}: ${node.text || node.title}`} onClick={() => node.onSelect(node.id)} onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); node.onSelect(node.id); } }} transform={`translate(${node.x} ${node.y})`}><rect width="244" height="79" rx="8" /><text x="12" y="18" className="map-id">{node.id.toUpperCase()}</text>{wrapLabel(node.text || node.title).map((line, index) => <text key={index} x="12" y={35 + index * 15} className="map-node-label">{line}</text>)}<circle cx="244" cy="36" r="3" /><circle cx="0" cy="36" r="3" /></g>)}</svg></div><p className="map-footnote"><Icon name="info" size={15} />An edge records a citation relationship. It does not independently establish that the claim is correct.</p></> : <EmptyState icon="diagram" title="A map needs evidence.">Once claims have been collected, their connections to the research plan and sources will appear here.</EmptyState>}</section>;
}

function ActivityPanel({ run }) {
  const metrics = run.metrics || {};
  return <section><div className="panel-heading"><div><h2>A transparent research trail.</h2><p>The recorded steps in this run, from the first question to the final report.</p></div><Badge>{run.events?.length || 0} events</Badge></div><div className="activity-overview"><div><span>Recorded duration</span><strong>{durationLabel(metrics.duration_ms)}</strong></div><div><span>Model calls</span><strong>{metrics.llm_calls ?? 0}</strong></div><div><span>Search calls</span><strong>{metrics.search_calls ?? 0}</strong></div><div><span>Input / output tokens</span><strong>{(metrics.input_tokens || 0).toLocaleString()} / {(metrics.output_tokens || 0).toLocaleString()}</strong></div></div>{run.mode === 'demo' && <p className="activity-demo-note">Demo steps replay a curated case; their timing does not measure live research performance.</p>}<ol className="activity-timeline">{(run.events || []).map((event, index) => <li key={event.id ?? index}><span className={`timeline-dot ${event.kind === 'warning' ? 'warning' : ''}`}><Icon name={event.kind === 'warning' ? 'warning' : 'check'} size={12} /></span><div><div className="timeline-heading"><strong>{event.stage?.replace(/_/g, ' ') || 'Research'}</strong><time>{dateLabel(event.at, true)}</time></div><p>{event.message}</p></div></li>)}</ol>{!run.events?.length && <EmptyState icon="activity" title="Waiting for the first event.">The activity trail will update as research begins.</EmptyState>}</section>;
}

function EvidenceDrawer({ claim, source, question, onClose }) {
  const link = safeUrl(source?.url);
  return <Modal title="Inspect the evidence." eyebrow={`EVIDENCE / ${claim.id.toUpperCase()}`} onClose={onClose} className="evidence-drawer"><div className="drawer-status"><Badge tone={claim.evidence_status === 'verified' ? 'green' : 'amber'}>{claim.evidence_status === 'verified' ? <><Icon name="check" size={13} />Quote matched</> : 'Needs review'}</Badge><span>{claim.source_id?.toUpperCase()}</span></div><section className="drawer-section"><span className="eyebrow">THE CLAIM</span><h3>{claim.text}</h3></section><section className="drawer-section"><span className="eyebrow">EXACT SOURCE QUOTE</span><blockquote className="drawer-quote"><Icon name="quote" size={22} /><p>{claim.quote}</p></blockquote><p className="field-help">{claim.reason || (claim.evidence_status === 'verified' ? 'This quoted text was found in the retained source text.' : 'The quoted text could not be matched to the retained source text.')}</p></section>{source && <section className="drawer-section"><span className="eyebrow">ORIGINAL SOURCE</span><div className="drawer-source"><Icon name="globe" size={20} /><div><strong>{source.title}</strong><span>{source.domain}</span></div>{link && <a className="icon-button" href={link} target="_blank" rel="noopener noreferrer" aria-label={`Open source: ${source.title}`}><Icon name="external" size={17} /></a>}</div>{source.excerpt && source.excerpt !== claim.quote && <div className="retained-excerpt"><strong>Retained excerpt</strong><p>{source.excerpt}</p></div>}<span className="quiet">Snapshot: {dateLabel(source.retrieved_at, true)}</span></section>}{question && <section className="drawer-section"><span className="eyebrow">CONNECTED QUESTION</span><p className="drawer-question">{question.text}</p></section>}<div className="note"><Icon name="info" size={18} /><p>A matching quote verifies text presence only. Check the source’s context and whether it actually supports the claim before relying on it.</p></div>{link && <Button icon="external" variant="secondary" onClick={() => window.open(link, '_blank', 'noopener,noreferrer')}>Read the original source</Button>}</Modal>;
}
