import React, { useMemo, useState } from 'react';
import { Badge, Button, ErrorBanner, Icon, Modal } from './Primitives.jsx';
import { errorMessage } from '../lib/utils.js';

export default function ResearchDialog({ examples, health, initialExample, onClose, onCreate, onSettings }) {
  const [mode, setMode] = useState('demo');
  const [exampleId, setExampleId] = useState(initialExample || examples[0]?.id || '');
  const [topic, setTopic] = useState('');
  const providers = Object.entries(health?.providers || {}).filter(([name]) => name !== 'demo');
  const [provider, setProvider] = useState(providers.find(([, config]) => config.configured)?.[0] || 'gemini');
  const [rounds, setRounds] = useState(2);
  const [sources, setSources] = useState(8);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const selected = useMemo(() => examples.find((item) => item.id === exampleId), [examples, exampleId]);
  const liveAvailable = Boolean(health?.live_enabled && health?.search_configured && health?.providers?.[provider]?.configured);
  const canSubmit = mode === 'demo' ? Boolean(selected) : liveAvailable && topic.trim().length >= 10;

  async function submit(event) {
    event.preventDefault();
    if (!canSubmit || pending) return;
    setPending(true); setError('');
    try {
      await onCreate({ topic: mode === 'demo' ? selected.topic : topic.trim(), mode, provider: mode === 'demo' ? 'demo' : provider, example_id: mode === 'demo' ? exampleId : null, max_rounds: rounds, max_sources: sources });
    } catch (err) { setError(errorMessage(err)); setPending(false); }
  }

  return <Modal title="Start with a good question." eyebrow="NEW RESEARCH" onClose={onClose} className="research-modal">
    <p className="modal-intro">Explore a curated case, or investigate your own question with live research.</p>
    <form onSubmit={submit}>
      <div className="mode-switch" role="group" aria-label="Research mode">
        <button type="button" className={mode === 'demo' ? 'selected' : ''} onClick={() => { setMode('demo'); setError(''); }}><Icon name="play" size={17} /><span>Curated demo<small>Explore without API keys</small></span>{mode === 'demo' && <Icon name="check" size={16} />}</button>
        <button type="button" className={mode === 'live' ? 'selected' : ''} onClick={() => { setMode('live'); setError(''); }}><Icon name="globe" size={18} /><span>Live research<small>Ask your own question</small></span>{mode === 'live' && <Icon name="check" size={16} />}</button>
      </div>
      {mode === 'demo' ? <div className="demo-selector">
        <label className="field-label" htmlFor="research-example">Choose a research case</label>
        <select id="research-example" value={exampleId} onChange={(event) => setExampleId(event.target.value)}>{examples.map((item) => <option value={item.id} key={item.id}>{item.title}</option>)}</select>
        {selected && <div className="selected-case"><Badge tone="green">CURATED CASE</Badge><h3>{selected.topic}</h3><p>{selected.description}</p><div className="case-meta"><Icon name="file" size={15} />{selected.source_count} source snapshots <span>·</span> No external API calls</div></div>}
        <div className="note"><Icon name="info" size={17} /><p>The demo replays a fixed research case with curated source excerpts. It does not search the web or answer new topics.</p></div>
      </div> : <div className="live-fields">
        <label className="field-label" htmlFor="research-topic">What would you like to investigate?</label>
        <textarea id="research-topic" placeholder="For example: When should a small engineering team choose a modular monolith over microservices?" value={topic} onChange={(event) => setTopic(event.target.value)} maxLength={500} rows={4} required={mode === 'live'} minLength={10} />
        <div className="input-caption"><span>Be specific about the decision and context.</span><span>{topic.length}/500</span></div>
        <div className="form-grid"><div><label className="field-label" htmlFor="research-provider">Research model</label><select id="research-provider" value={provider} onChange={(event) => setProvider(event.target.value)}>{providers.length ? providers.map(([name, config]) => <option key={name} value={name}>{name === 'gemini' ? 'Gemini' : 'Claude'}{!config.configured ? ' · not configured' : ''}</option>) : <><option value="gemini">Gemini</option><option value="anthropic">Claude</option></>}</select></div><div><label className="field-label" htmlFor="research-rounds">Research rounds</label><select id="research-rounds" value={rounds} onChange={(event) => setRounds(Number(event.target.value))}><option value={1}>1 · Focused</option><option value={2}>2 · Balanced</option><option value={3}>3 · Extended</option></select></div></div>
        <label className="field-label" htmlFor="research-sources">Source limit <span>{sources} sources</span></label>
        <input id="research-sources" type="range" min={3} max={12} value={sources} onChange={(event) => setSources(Number(event.target.value))} />
        {!liveAvailable ? <div className="note note-amber"><Icon name="key" size={18} /><div><strong>Live research needs a connection.</strong><p>Configure a supported model and search provider on the server, and enable live mode.</p><button className="text-button" type="button" onClick={onSettings}>View connection settings <Icon name="arrow" size={14} /></button></div></div> : <div className="note"><Icon name="info" size={17} /><p>Live research uses your server’s provider accounts. Provider usage charges and limits apply. More rounds may use more requests.</p></div>}
      </div>}
      <ErrorBanner message={error} />
      <div className="modal-footer"><span className="quiet">{mode === 'demo' ? 'A complete, inspectable walkthrough.' : 'Your keys stay on the server.'}</span><Button type="submit" icon="arrow" loading={pending} disabled={!canSubmit}>{mode === 'demo' ? 'Start demo research' : 'Start live research'}</Button></div>
    </form>
  </Modal>;
}

export function SettingsDialog({ health, tokenPresent, onSaveToken, onRefresh, onClose }) {
  const [token, setToken] = useState('');
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function refresh() {
    setPending(true); setError('');
    try { await onRefresh(); setMessage('Connection status refreshed.'); }
    catch (err) { setError(errorMessage(err)); }
    finally { setPending(false); }
  }

  return <Modal title="Your research connections." eyebrow="SETTINGS" onClose={onClose}>
    <p className="modal-intro">Curated demos are ready without keys. Live research uses model and search connections configured on your server.</p>
    <div className="provider-list">
      {[['demo', 'Curated demos', 'Source snapshots included'], ['gemini', 'Google Gemini', health?.providers?.gemini?.model || 'Model configured on server'], ['anthropic', 'Anthropic Claude', health?.providers?.anthropic?.model || 'Model configured on server'], ['search', 'Tavily search', 'Web sources and page excerpts']].map(([key, name, description]) => {
        const connected = key === 'search' ? health?.search_configured : health?.providers?.[key]?.configured;
        return <div className="provider-row" key={key}><span className="provider-icon"><Icon name={key === 'search' ? 'search' : key === 'demo' ? 'layers' : 'spark'} /></span><div><strong>{name}</strong><span>{description}</span></div><Badge tone={connected ? 'green' : 'neutral'} dot>{connected ? 'Configured' : 'Not configured'}</Badge></div>;
      })}
    </div>
    <div className="note"><Icon name="info" size={17} /><p>Configuration status means credentials are present; it does not confirm provider access or available quota. Set provider credentials in the server’s <code>.env</code> file. Never add them to frontend code.</p></div>
    <div className="token-form"><label className="field-label" htmlFor="owner-token">Live access token <Badge tone="neutral">{health?.auth_required ? 'Required for live runs' : 'Not configured on server'}</Badge></label><p className="field-help">Enter the server’s owner token to authorize live research. Curated demos do not need it. The token stays in memory for this tab and is cleared on reload.</p><div className="token-input"><input id="owner-token" type="password" autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)} placeholder={tokenPresent ? 'A token is set for this tab' : 'Live access token'} /><Button variant="secondary" onClick={() => { onSaveToken(token); setToken(''); setMessage(token.trim() ? 'Token set for this tab.' : 'Token cleared.'); }}>Apply</Button></div></div>
    {message && <p className="success-message" role="status"><Icon name="check" size={16} />{message}</p>}
    <ErrorBanner message={error} />
    <div className="modal-footer"><span className="quiet">Live mode is {health?.live_enabled ? 'enabled' : 'disabled'} on this server.</span><Button variant="secondary" icon="refresh" onClick={refresh} loading={pending}>Refresh status</Button></div>
  </Modal>;
}
