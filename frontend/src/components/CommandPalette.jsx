import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Icon, Modal } from './Primitives.jsx';

/** Keyboard-accessible quick navigation without fetching extra data. */
export default function CommandPalette({ runs, examples, onClose, onNavigate, onNew, onOpenRun }) {
  const [query, setQuery] = useState('');
  const inputRef = useRef(null);
  useEffect(() => {
    // The shared Modal initially focuses its close control; move focus to search afterward.
    const timer = setTimeout(() => inputRef.current?.focus(), 60);
    return () => clearTimeout(timer);
  }, []);

  const commands = useMemo(() => [
    { id: 'new', label: 'Start new research', description: 'Investigate a question or explore a curated case', icon: 'plus', group: 'Actions', action: () => onNew() },
    { id: 'workspace', label: 'Workspace overview', description: 'Return to the research dashboard', icon: 'grid', group: 'Navigate', action: () => onNavigate('workspace') },
    { id: 'history', label: 'Research history', description: 'Find and reopen previous reports', icon: 'clock', group: 'Navigate', action: () => onNavigate('history') },
    { id: 'evaluation', label: 'Evidence evaluation', description: 'Inspect quote and citation checks', icon: 'shield', group: 'Navigate', action: () => onNavigate('evaluation') },
    ...examples.map((example) => ({ id: `demo-${example.id}`, label: example.title, description: 'Open curated research case', icon: 'spark', group: 'Try a demo', action: () => onNew(example.id) })),
    ...runs.slice(0, 8).map((run) => ({ id: `run-${run.id}`, label: run.topic, description: `${run.mode === 'demo' ? 'Curated demo' : 'Live research'} · ${run.status}`, icon: 'file', group: 'Recent research', action: () => onOpenRun(run.id) })),
  ], [runs, examples, onNavigate, onNew, onOpenRun]);

  const visible = useMemo(() => commands.filter((item) => `${item.label} ${item.description} ${item.group}`.toLowerCase().includes(query.trim().toLowerCase())), [commands, query]);
  const choose = (item) => { onClose(); item.action(); };
  const groups = [...new Set(visible.map((item) => item.group))];

  return <Modal title="Jump to anything." eyebrow="QUICK ACTIONS" onClose={onClose} className="command-modal">
    <div className="command-search"><Icon name="search" size={20} /><input ref={inputRef} type="search" aria-label="Search commands and research" placeholder="Find a page, report, or research case…" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && visible[0]) { event.preventDefault(); choose(visible[0]); } }} /><kbd>ESC</kbd></div>
    <div className="command-results">{visible.length ? groups.map((group) => <section className="command-group" key={group}><h3>{group}</h3>{visible.filter((item) => item.group === group).map((item) => <button key={item.id} onClick={() => choose(item)}><span className="command-icon"><Icon name={item.icon} size={18}/></span><span className="command-copy"><strong>{item.label}</strong><small>{item.description}</small></span><Icon name="arrow" size={17}/></button>)}</section>) : <div className="command-empty"><Icon name="search" size={25} /><strong>No matches found</strong><span>Try a different keyword or search your research history.</span></div>}</div>
    <div className="command-footer"><span><kbd>↵</kbd> Open first result</span><span><kbd>Ctrl</kbd> + <kbd>K</kbd> Open quick actions</span></div>
  </Modal>;
}
