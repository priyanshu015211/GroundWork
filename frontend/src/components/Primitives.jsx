import React, { useEffect, useRef } from 'react';

const paths = {
  grid: ['M3 3h7v7H3z', 'M14 3h7v7h-7z', 'M3 14h7v7H3z', 'M14 14h7v7h-7z'],
  clock: ['M12 8v5l3 2', 'M21 12a9 9 0 1 1-2.6-6.4', 'M21 3v6h-6'],
  check: ['m5 12 4 4L19 6'],
  shield: ['M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6z', 'm8 12 3 3 5-6'],
  arrow: ['M5 12h14', 'm13 6 6 6-6 6'],
  arrowLeft: ['M19 12H5', 'm11 6-6 6 6 6'],
  plus: ['M12 5v14', 'M5 12h14'],
  file: ['M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z', 'M14 2v6h6', 'M8 13h8', 'M8 17h6'],
  globe: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0', 'M3 12h18', 'M12 3c4 4 4 14 0 18-4-4-4-14 0-18'],
  link: ['M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2', 'M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2'],
  search: ['M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14', 'm16 16 5 5'],
  layers: ['m12 3 10 5-10 5L2 8z', 'm2 12 10 5 10-5', 'm2 16 10 5 10-5'],
  diagram: ['M10 3h4v4h-4z', 'M2 17h5v5H2z', 'M17 17h5v5h-5z', 'M12 7v5', 'M4.5 17v-5h15v5'],
  activity: ['M3 12h4l3-9 4 18 3-9h4'],
  x: ['m6 6 12 12', 'M18 6 6 18'],
  down: ['m6 9 6 6 6-6'],
  external: ['M15 3h6v6', 'm10 14 11-11', 'M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-5'],
  play: ['m8 5 12 7-12 7z'],
  stop: ['M6 6h12v12H6z'],
  trash: ['M3 6h18', 'M9 6V3h6v3', 'm5 6 1 15h12l1-15', 'M10 10v7', 'M14 10v7'],
  download: ['M12 3v12', 'm7 10 5 5 5-5', 'M5 16v5h14v-5'],
  loader: ['M21 12a9 9 0 1 1-9-9'],
  menu: ['M4 6h16', 'M4 12h16', 'M4 18h16'],
  warning: ['m12 3 10 18H2z', 'M12 9v5', 'M12 17h.01'],
  quote: ['M9 5H3v7h5c0 4-2 6-5 7', 'M21 5h-6v7h5c0 4-2 6-5 7'],
  info: ['M12 16v-5', 'M12 7h.01', 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0'],
  key: ['M14 10a5 5 0 1 1-10 0 5 5 0 0 1 10 0', 'm13 13 8 8', 'm18 18 3-3', 'm15 15 3-3'],
  settings: ['M4 7h16', 'M4 17h16', 'M8 4v6', 'M16 14v6'],
  refresh: ['M20 7A9 9 0 0 0 5 5L2 8', 'M2 2v6h6', 'M4 17a9 9 0 0 0 15 2l3-3', 'M22 22v-6h-6'],
  maximize: ['M8 3H3v5', 'M16 3h5v5', 'M3 16v5h5', 'M21 16v5h-5'],
  minimize: ['M8 8H3', 'M8 8V3', 'M16 8h5', 'M16 8V3', 'M8 16H3', 'M8 16v5', 'M16 16h5', 'M16 16v5'],
  spark: ['m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z'],
};

export function Icon({ name, size = 20, className = '', ...props }) {
  return <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={className} {...props}>{(paths[name] || paths.file).map((d, i) => <path key={i} d={d} />)}</svg>;
}

export function Logo({ compact = false }) {
  return <span className={`brand ${compact ? 'compact' : ''}`}><span className="brand-mark"><svg width="25" height="25" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 4h16v5H9v10h6v-4h-3v-4h8v12H4z" fill="currentColor" /></svg></span>{!compact && <span>GroundWork<span className="brand-dot">.</span></span>}</span>;
}

export function Button({ children, variant = 'primary', icon, className = '', loading = false, ...props }) {
  return <button className={`button button-${variant} ${className}`} {...props} disabled={props.disabled || loading}>{loading ? <Icon name="loader" className="spin" size={17} /> : icon && <Icon name={icon} size={17} />}{children}</button>;
}

export function Badge({ children, tone = 'neutral', dot = false }) {
  return <span className={`badge badge-${tone}`}>{dot && <span className="status-dot" />}{children}</span>;
}

export function StatusBadge({ status }) {
  const tone = { completed: 'green', running: 'green', queued: 'neutral', failed: 'red', cancelled: 'amber' }[status] || 'neutral';
  const label = { completed: 'Completed', running: 'In progress', queued: 'Queued', failed: 'Failed', cancelled: 'Cancelled' }[status] || status;
  return <Badge tone={tone} dot>{label}</Badge>;
}

export function ErrorBanner({ message, onRetry, onDismiss }) {
  if (!message) return null;
  return <div className="error-banner" role="alert"><Icon name="warning" /><span>{message}</span>{onRetry && <button className="text-button" onClick={onRetry}>Retry</button>}{onDismiss && <button className="icon-button" onClick={onDismiss} aria-label="Dismiss error"><Icon name="x" size={16} /></button>}</div>;
}

export function EmptyState({ icon = 'file', title, children, action }) {
  return <div className="empty-state"><span className="empty-icon"><Icon name={icon} size={28} /></span><h3>{title}</h3><p>{children}</p>{action}</div>;
}

export function Loader({ label = 'Loading your workspace…' }) {
  return <div className="loading-state" role="status"><Icon name="loader" className="spin" size={28} /><span>{label}</span></div>;
}

export function useDialog(onClose) {
  const ref = useRef(null);
  useEffect(() => {
    const previous = document.activeElement;
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const el = ref.current;
    const focusable = () => [...(el?.querySelectorAll('button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), a[href], [tabindex="0"]') || [])].filter((node) => node.getClientRects().length);
    const timeout = setTimeout(() => (focusable()[0] || el)?.focus(), 30);
    const keydown = (event) => {
      if (event.key === 'Escape') { event.preventDefault(); onClose(); }
      if (event.key !== 'Tab') return;
      const nodes = focusable();
      if (!nodes.length) { event.preventDefault(); el?.focus(); return; }
      const first = nodes[0], last = nodes[nodes.length - 1];
      if (event.shiftKey && (document.activeElement === first || document.activeElement === el)) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', keydown);
    return () => {
      clearTimeout(timeout);
      document.body.style.overflow = oldOverflow;
      document.removeEventListener('keydown', keydown);
      if (previous?.isConnected) previous.focus();
    };
  }, [onClose]);
  return ref;
}

export function Modal({ title, eyebrow, children, onClose, className = '' }) {
  const ref = useDialog(onClose);
  return <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section ref={ref} className={`modal ${className}`} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1}><header className="modal-heading"><div>{eyebrow && <p className="eyebrow">{eyebrow}</p>}<h2>{title}</h2></div><button className="icon-button" onClick={onClose} aria-label="Close dialog"><Icon name="x" /></button></header>{children}</section></div>;
}

export function InlineText({ text = '' }) {
  return <>{String(text).split(/(\*\*[^*]+\*\*)/g).map((part, i) => part.startsWith('**') && part.endsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong> : <React.Fragment key={i}>{part}</React.Fragment>)}</>;
}
