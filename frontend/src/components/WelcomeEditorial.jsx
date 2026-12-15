import React from 'react';
import { Button, Icon, StatusBadge } from './Primitives.jsx';
import { dateLabel } from '../lib/utils.js';

export default function Welcome({ examples, runs, onNew, onOpenRun, onHistory, onHow }) {
  return <div className="welcome editorial-welcome page-enter">
    <section className="editorial-lead" aria-labelledby="welcome-title">
      <div className="editorial-lead-copy">
        <p className="eyebrow">A GOOD PLACE TO BEGIN</p>
        <h1 id="welcome-title">Put a question to <em>work.</em></h1>
      </div>
      <button className="curated-pill" onClick={() => document.getElementById('curated-cases')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>Curated research cases <Icon name="down" size={15} /></button>
    </section>
    <section className="example-section" id="curated-cases" aria-label="Curated research cases">
      <div className="example-grid">{examples.map((example, index) => <button className="example-card" key={example.id} onClick={() => onNew(example.id)}>
        <svg className="case-wave" viewBox="0 0 520 150" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path d={[
          'M125 0H520V104C426 141 339 132 246 88C187 58 160 20 125 0Z',
          'M0 0H520V110C406 117 363 76 277 96C169 121 79 35 0 18Z',
          'M38 0H520V119C401 132 348 135 241 85C149 42 92 24 38 0Z',
        ][index % 3]} /></svg>
        <div className="example-top"><span className="case-number">{String(index + 1).padStart(2, '0')}</span><span className={`case-glyph case-glyph-${index % 3}`}><Icon name={['layers', 'diagram', 'spark'][index % 3]} size={23} /></span></div>
        <div className="case-tags">{(example.tags || []).slice(0, 2).map((tag) => <span key={tag}>{tag}</span>)}</div>
        <h3>{example.title}</h3><p>{example.description}</p>
        <div className="example-footer"><span>{example.source_count} source snapshots</span><span className="case-arrow" aria-hidden="true"><Icon name="arrow" size={18} /></span></div>
      </button>)}</div>
      {!examples.length && <div className="curated-empty">No curated examples are available right now. <button className="text-button" onClick={() => onNew()}>Start a research project <Icon name="arrow" size={14} /></button></div>}
    </section>
    <aside className="integrity-home-promo"><span className="integrity-home-promo-mark"><Icon name="shield" size={23}/></span><div><p className="eyebrow">BEYOND CITATIONS</p><h2>Can your research survive a challenge?</h2><p>Open a curated case, then use Integrity Lab to stress-test its evidence trail - no model credits required.</p></div><button onClick={() => onNew(examples[0]?.id)} disabled={!examples.length}>Explore Integrity Lab <Icon name="arrow" size={16}/></button></aside>
    <section className="recent-section"><div className="section-heading"><div><p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p><h2>Recent research</h2></div>{runs.length > 0 && <button className="text-button" onClick={onHistory}>View all research <Icon name="arrow" size={16} /></button>}</div>
      {runs.length ? <div className="recent-list">{runs.slice(0, 3).map((run) => <button className="recent-row" key={run.id} onClick={() => onOpenRun(run.id)}><span className="row-icon"><Icon name="file" /></span><div className="row-main"><strong>{run.topic}</strong><span>{run.mode === 'demo' ? 'Curated demo' : 'Live research'} <span className="inline-dot">·</span> {dateLabel(run.created_at, true)}</span></div><StatusBadge status={run.status} /><Icon name="arrow" size={18} /></button>)}</div> : <div className="first-run-card"><span className="first-run-icon"><Icon name="clock" size={27} /></span><div><h3>Your research, kept in one place.</h3><p>Run a case to build your first report. You can return to the evidence and export it any time.</p></div><Button variant="secondary" icon="arrow" onClick={() => onNew(examples[0]?.id)}>Try a case</Button></div>}
    </section>
    <div className="editorial-footnote"><span><Icon name="shield" size={16} /> Evidence-first by design</span><button className="text-button" onClick={onHow}>See how GroundWork works <Icon name="arrow" size={15} /></button></div>
  </div>;
}

