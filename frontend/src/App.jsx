import React, { useCallback, useEffect, useRef, useState } from 'react';
import { api, hasOwnerToken, setOwnerToken } from './lib/api.js';
import { errorMessage, exportFilename, isActive } from './lib/utils.js';
import { Badge, Button, ErrorBanner, Icon, Loader, Logo, Modal } from './components/Primitives.jsx';
import ResearchDialog, { SettingsDialog } from './components/ResearchDialog.jsx';
import Workspace from './components/Workspace.jsx';
import Welcome from './components/WelcomeEditorial.jsx';
import History from './components/History.jsx';
import Evaluation from './components/Evaluation.jsx';
import CommandPalette from './components/CommandPalette.jsx';

const NAV = [['workspace', 'Workspace', 'grid'], ['history', 'Research history', 'clock'], ['evaluation', 'Evaluation', 'shield']];

export default function App() {
  const [page, setPage] = useState('workspace');
  const [health, setHealth] = useState(null);
  const [examples, setExamples] = useState([]);
  const [runs, setRuns] = useState([]);
  const [run, setRun] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [pollingError, setPollingError] = useState('');
  const [busy, setBusy] = useState('');
  const [newResearch, setNewResearch] = useState(false);
  const [initialExample, setInitialExample] = useState('');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [tokenPresent, setTokenPresent] = useState(false);
  const [howOpen, setHowOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [focusMode, setFocusMode] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [toast, setToast] = useState(null);
  const loadSequence = useRef(0);

  useEffect(() => {
    const quickActions = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        // Do not stack dialogs on top of research, settings, or delete confirmations.
        if (document.querySelector('[role=dialog]') && !document.querySelector('.command-modal')) return;
        event.preventDefault();
        setCommandOpen((open) => !open);
      }
    };
    document.addEventListener('keydown', quickActions);
    return () => document.removeEventListener('keydown', quickActions);
  }, []);
  useEffect(() => { if (page !== 'workspace' || !run) setFocusMode(false); }, [page, run?.id]);

  const notify = useCallback((message, tone = 'success') => setToast({ message, tone }), []);
  useEffect(() => { if (!toast) return; const timeout = setTimeout(() => setToast(null), 6500); return () => clearTimeout(timeout); }, [toast]);

  const refreshRuns = useCallback(async () => { const value = await api.runs(); setRuns(value.runs || []); }, []);
  const refreshHealth = useCallback(async () => { const value = await api.health(); setHealth(value); return value; }, []);
  const boot = useCallback(async () => {
    setLoading(true); setError('');
    try {
      // Establish the session cookie before fetching session-scoped history.
      await refreshHealth();
      const [exampleResult, runsResult] = await Promise.allSettled([api.examples(), api.runs()]);
      if (exampleResult.status === 'fulfilled') setExamples(exampleResult.value.examples || []);
      if (runsResult.status === 'fulfilled') setRuns(runsResult.value.runs || []);
      const failure = [exampleResult, runsResult].find((item) => item.status === 'rejected');
      if (failure) throw failure.reason;
    } catch (err) { setError(errorMessage(err)); }
    finally { setLoading(false); }
  }, [refreshHealth]);
  useEffect(() => { boot(); }, [boot]);
  useEffect(() => { document.title = run && page === 'workspace' ? `${run.topic} — GroundWork` : `${page === 'history' ? 'Research history' : page === 'evaluation' ? 'Evaluation' : 'Research you can trace'} — GroundWork`; }, [page, run?.topic]);

  useEffect(() => {
    if (!run || !isActive(run)) return;
    let stopped = false, timeout;
    const controller = new AbortController();
    async function poll() {
      try {
        const next = await api.run(run.id, controller.signal);
        if (stopped) return;
        setRun(next); setPollingError('');
        if (!isActive(next)) { refreshRuns().catch(() => {}); return; }
      } catch (err) {
        if (stopped) return;
        setPollingError(`${errorMessage(err)} Your run may still be continuing on the server.`);
      }
      if (!stopped) timeout = setTimeout(poll, 1000);
    }
    timeout = setTimeout(poll, 650);
    return () => { stopped = true; controller.abort(); clearTimeout(timeout); };
  }, [run?.id, run?.status, refreshRuns]);

  const closeResearch = useCallback(() => setNewResearch(false), []);
  const closeSettings = useCallback(() => setSettingsOpen(false), []);
  const closeHow = useCallback(() => setHowOpen(false), []);
  const closeDelete = useCallback(() => setDeleteTarget(null), []);

  function navigate(next) { setPage(next); setMobileMenu(false); window.scrollTo({ top: 0, behavior: 'instant' }); }
  function navigateOverview(next) { if (next === 'workspace') setRun(null); navigate(next); }
  function startNew(exampleId = '') { setInitialExample(typeof exampleId === 'string' ? exampleId : ''); setNewResearch(true); }

  async function openRun(id) {
    const sequence = ++loadSequence.current;
    setBusy('open'); setError('');
    try { const next = await api.run(id); if (sequence === loadSequence.current) { setRun(next); setPollingError(''); navigate('workspace'); } }
    catch (err) { notify(errorMessage(err), 'error'); }
    finally { if (sequence === loadSequence.current) setBusy(''); }
  }

  async function createRun(request) {
    const next = await api.create(request);
    ++loadSequence.current;
    setRun(next); setPollingError(''); setNewResearch(false); navigate('workspace');
    refreshRuns().catch((err) => notify(errorMessage(err), 'error'));
  }

  async function cancelRun() {
    setBusy('cancel');
    try { setRun(await api.cancel(run.id)); await refreshRuns(); notify('Cancellation requested. Any collected evidence remains available.'); }
    catch (err) { notify(errorMessage(err), 'error'); }
    finally { setBusy(''); }
  }

  async function deleteRun() {
    if (!deleteTarget) return;
    setBusy('delete');
    try { await api.delete(deleteTarget.id); setRuns((items) => items.filter((item) => item.id !== deleteTarget.id)); if (run?.id === deleteTarget.id) setRun(null); setDeleteTarget(null); notify('Research run deleted from this workspace.'); }
    catch (err) { notify(errorMessage(err), 'error'); }
    finally { setBusy(''); }
  }

  async function exportRun(format) {
    try {
      const response = await api.export(run.id, format);
      const blob = await response.blob(), url = URL.createObjectURL(blob);
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = exportFilename(run.topic, format);
      document.body.appendChild(anchor); anchor.click(); anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      notify(format === 'html' ? 'Printable report downloaded. Open it in your browser to print or save as PDF.' : 'Your research export is ready.');
    } catch (err) { notify(errorMessage(err), 'error'); }
  }

  async function refreshHistory() { setBusy('history'); try { await refreshRuns(); } catch (err) { notify(errorMessage(err), 'error'); } finally { setBusy(''); } }
  async function reconnectRun() { try { setRun(await api.run(run.id)); setPollingError(''); } catch (err) { setPollingError(errorMessage(err)); } }
  function saveToken(value) { setOwnerToken(value); setTokenPresent(hasOwnerToken()); }

  return <div className={`app-shell ${focusMode ? 'focus-mode' : ''}`}>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    {mobileMenu && <button className="sidebar-backdrop" onClick={() => setMobileMenu(false)} aria-label="Close navigation" />}
    <aside className={`sidebar ${mobileMenu ? 'sidebar-open' : ''}`}>
      <button className="brand-link" onClick={() => { setRun(null); navigate('workspace'); }} aria-label="GroundWork home"><Logo /></button>
      <div className="workspace-label"><span className="workspace-symbol">G</span><div><strong>Research studio</strong><span>Your evidence workspace</span></div><span className="workspace-dot" /></div>
      <span className="nav-label">WORKSPACE</span>
      <nav aria-label="Main navigation">{NAV.map(([key, label, icon]) => <button key={key} className={`nav-item ${page === key ? 'active' : ''}`} aria-current={page === key ? 'page' : undefined} onClick={() => navigateOverview(key)}><Icon name={icon} size={19} /><span>{label}</span>{key === 'history' && runs.length > 0 && <span className="nav-count">{runs.length}</span>}{key === 'workspace' && page === key && <span className="nav-active-dot" />}</button>)}</nav>
      {runs.length > 0 && <div className="sidebar-recent"><span className="nav-label">RECENT QUESTIONS</span>{runs.slice(0, 3).map((item) => <button key={item.id} onClick={() => { openRun(item.id); setMobileMenu(false); }} className={run?.id === item.id && page === 'workspace' ? 'selected' : ''}><span className={`recent-dot ${item.status}`} /><span>{item.topic}</span></button>)}</div>}
      <div className="sidebar-bottom"><div className="sidebar-tip"><span className="tip-icon"><Icon name="spark" size={20} /></span><h3>Curiosity, with receipts.</h3><p>Every research case includes its evidence trail.</p><button onClick={() => startNew(examples[0]?.id)}>Explore a demo <Icon name="arrow" size={15} /></button></div><button className="sidebar-settings" onClick={() => setSettingsOpen(true)}><Icon name="settings" size={18} />Connection settings<Icon name="arrow" size={15} /></button><div className="sidebar-footer"><span className="avatar">G</span><div><strong>GroundWork Studio</strong><span>Evidence-first research</span></div><span className="footer-leaf">↗</span></div></div>
    </aside>
    <div className="main-shell"><header className="topbar"><div className="topbar-left"><button className="icon-button mobile-menu-button" onClick={() => setMobileMenu(true)} aria-label="Open navigation"><Icon name="menu" /></button><button className="topbar-workspace topbar-brand" onClick={() => navigateOverview('workspace')} aria-label="GroundWork overview">GroundWork</button><span className="breadcrumb-slash">/</span><span>{page === 'workspace' ? (run ? 'Research' : 'Overview') : page === 'history' ? 'History' : 'Evaluation'}</span></div><nav className="editorial-topnav" aria-label="Workspace navigation">{NAV.map(([key, label]) => <button key={key} onClick={() => navigateOverview(key)} aria-current={page === key ? 'page' : undefined} className={page === key ? 'current' : ''}>{key === 'workspace' ? 'Overview' : key === 'history' ? 'History' : 'Evaluation'}</button>)}</nav><div className="topbar-right"><button className="command-trigger" onClick={() => setCommandOpen(true)} aria-label="Search pages and research (Control K)"><Icon name="search" size={16} /><span>Quick search</span><kbd>Ctrl K</kbd></button><span className={`connection-state ${health ? 'connected' : ''}`}><span />{health ? 'Demo ready' : 'Connecting'}</span><span className="topbar-divider" /><button className="topbar-help" onClick={() => setHowOpen(true)}><Icon name="info" size={17} /><span>How it works</span></button>{run && page === 'workspace' && <button className={`focus-button ${focusMode ? 'is-focused' : ''}`} onClick={() => setFocusMode((value) => !value)} aria-pressed={focusMode} aria-label={focusMode ? 'Exit focused reading mode' : 'Enter focused reading mode'} title={focusMode ? 'Exit focused reading' : 'Focused reading'}><Icon name={focusMode ? 'minimize' : 'maximize'} size={17} /><span>{focusMode ? 'Exit focus' : 'Focus'}</span></button>}<button className="topbar-new" aria-label="Start new research" title="Start new research" onClick={() => startNew()}><Icon name="plus" size={16} /><span>New research</span></button><button className="icon-button topbar-settings" onClick={() => setSettingsOpen(true)} aria-label="Open connection settings"><Icon name="settings" size={19} /></button></div></header>
      <main id="main-content" tabIndex={-1}><ErrorBanner message={error} onRetry={boot} onDismiss={() => setError('')} />{loading ? <Loader /> : page === 'workspace' ? run ? <Workspace key={run.id} run={run} onNew={startNew} onCancel={cancelRun} onExport={exportRun} busy={busy} pollingError={pollingError} onRefresh={reconnectRun} /> : <Welcome examples={examples} runs={runs} onNew={startNew} onOpenRun={openRun} onHistory={() => navigate('history')} onHow={() => setHowOpen(true)} /> : page === 'history' ? <History runs={runs} onOpen={openRun} onDelete={setDeleteTarget} onNew={() => startNew()} onRefresh={refreshHistory} loading={busy === 'history'} /> : <Evaluation />}</main>
    </div>
    {busy === 'open' && <div className="opening-indicator" role="status"><Icon name="loader" className="spin" size={16} />Opening research…</div>}
    {commandOpen && <CommandPalette runs={runs} examples={examples} onClose={() => setCommandOpen(false)} onNavigate={navigateOverview} onNew={startNew} onOpenRun={openRun} />}
    {newResearch && <ResearchDialog examples={examples} health={health} initialExample={initialExample} onClose={closeResearch} onCreate={createRun} onSettings={() => { setNewResearch(false); setSettingsOpen(true); }} />}
    {settingsOpen && <SettingsDialog health={health} tokenPresent={tokenPresent} onSaveToken={saveToken} onRefresh={refreshHealth} onClose={closeSettings} />}
    {deleteTarget && <Modal title="Delete this research run?" eyebrow="RESEARCH HISTORY" onClose={closeDelete} className="delete-modal"><p className="modal-intro">This removes the report, collected evidence, and activity from this browser’s workspace.</p><div className="delete-subject"><Icon name="file" size={20} /><strong>{deleteTarget.topic}</strong></div><div className="modal-footer"><Button variant="secondary" onClick={closeDelete}>Keep research</Button><Button variant="danger" icon="trash" loading={busy === 'delete'} onClick={deleteRun}>Delete run</Button></div></Modal>}
    {howOpen && <Modal title="From a question to its evidence." eyebrow="HOW GROUNDWORK WORKS" onClose={closeHow} className="how-modal"><p className="modal-intro">A research report is more useful when you can inspect the path to its conclusions.</p><ol className="how-steps">{[['layers', 'Plan the question', 'Break the topic into focused questions that make the research inspectable.'], ['search', 'Collect sources', 'Search for relevant material, retain source excerpts, and keep the original references.'], ['quote', 'Build an evidence ledger', 'Extract claims with exact quotes and check whether those quotes appear in the retained text.'], ['shield', 'Review the gaps', 'Track unresolved questions and possible tensions before writing the synthesis.'], ['file', 'Write with references', 'Link report statements to claim IDs so a reader can go from conclusion to quote to source.']].map(([icon, title, text], index) => <li key={title}><span><Icon name={icon} size={20} /></span><div><small>0{index + 1}</small><h3>{title}</h3><p>{text}</p></div></li>)}</ol><div className="note"><Icon name="info" size={18} /><p>Curated demos replay fixed evidence. Live research uses configured providers. Quote matching and reference checks support inspection; neither is a guarantee of factual accuracy.</p></div><div className="modal-footer"><Button variant="secondary" icon="shield" onClick={() => { setHowOpen(false); navigate('evaluation'); }}>Inspect the checks</Button><Button icon="arrow" onClick={() => { setHowOpen(false); startNew(); }}>Try a research case</Button></div></Modal>}
    {toast && <div className={`toast toast-${toast.tone}`} role={toast.tone === 'error' ? 'alert' : 'status'}><Icon name={toast.tone === 'error' ? 'warning' : 'check'} size={18} /><span>{toast.message}</span><button className="icon-button" onClick={() => setToast(null)} aria-label="Dismiss notification"><Icon name="x" size={15} /></button></div>}
  </div>;
}
