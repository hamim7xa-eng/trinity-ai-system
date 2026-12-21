'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { getArtifactUrl, TRINITY_API_URL, type TrinityResult } from '@/lib/api/trinity';
import ArtifactPanel from '@/components/trinity/ArtifactPanel';
import GeometryViewer from '@/components/trinity/GeometryViewer';
import ValidationPanel from '@/components/trinity/ValidationPanel';

type TemplateField = {
  name: string;
  label: string;
  unit?: string;
  type?: string;
  min?: number | null;
  max?: number | null;
  default?: number | string | boolean | null;
  help_text?: string;
  min_exclusive?: boolean;
  allowed_values?: Array<number | string> | null;
};

type Template = {
  id: string;
  kind: 'cad' | 'pcb';
  title: string;
  description: string;
  fields: TemplateField[];
  requires_native: boolean;
};

type PcbResult = {
  success?: boolean;
  kind?: string;
  template_id?: string;
  record?: { record_id?: string; [key: string]: unknown };
  error?: string;
};

type FieldErrors = Record<string, string>;

export default function CreatePage() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [values, setValues] = useState<Record<string, string>>({});
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cadResult, setCadResult] = useState<TrinityResult | null>(null);
  const [pcbResult, setPcbResult] = useState<PcbResult | null>(null);
  const [nativeMissingReason, setNativeMissingReason] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const res = await fetch(`${TRINITY_API_URL}/templates`, { cache: 'no-store' });
        const data = (await res.json()) as Template[];
        setTemplates(data);
        const first = data.find((t) => t.kind === 'cad') || data[0];
        if (first) selectTemplate(first, data);
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Failed to load templates.');
      }
    })();
    (async () => {
      try {
        const res = await fetch(`${TRINITY_API_URL}/health`, { cache: 'no-store' });
        const body = await res.json();
        const native = body?.native;
        if (native?.state === 'NATIVE_MISSING') setNativeMissingReason('Native engine (Trinity.exe) is not installed.');
        else if (native?.state === 'NATIVE_BROKEN') setNativeMissingReason(`Native engine unavailable: ${native?.detail || 'broken'}`);
        else setNativeMissingReason(null);
      } catch {
        // ignore health probe failure in UI
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selected = useMemo(() => templates.find((t) => t.id === selectedId) ?? null, [templates, selectedId]);
  const cadTemplates = useMemo(() => templates.filter((t) => t.kind === 'cad'), [templates]);
  const pcbTemplates = useMemo(() => templates.filter((t) => t.kind === 'pcb'), [templates]);

  function selectTemplate(t: Template, all = templates) {
    setSelectedId(t.id);
    const next: Record<string, string> = {};
    for (const f of t.fields) next[f.name] = f.default == null ? '' : String(f.default);
    setValues(next);
    setFieldErrors({});
    setError(null);
    setCadResult(null);
    setPcbResult(null);
    if (!all.length) void all;
  }

  function validateLocal(t: Template): { ok: boolean; errors: FieldErrors; payload: Record<string, number | string> } {
    const errors: FieldErrors = {};
    const payload: Record<string, number | string> = {};
    for (const f of t.fields) {
      const raw = values[f.name] ?? '';
      if (raw === '') {
        errors[f.name] = `${f.label} is required.`;
        continue;
      }
      if (f.type === 'integer' || f.type === 'number') {
        const n = Number(raw);
        if (!Number.isFinite(n)) {
          errors[f.name] = `${f.label} must be a number.`;
          continue;
        }
        const min = f.min;
        const max = f.max;
        if (min != null) {
          const bad = f.min_exclusive ? n <= min : n < min;
          if (bad) errors[f.name] = `${f.label} must be ${f.min_exclusive ? '>' : '>='} ${min}${f.unit ? ` ${f.unit}` : ''} (got ${n}).`;
        }
        if (max != null && n > max) {
          errors[f.name] = `${f.label} must be <= ${max}${f.unit ? ` ${f.unit}` : ''} (got ${n}).`;
        }
        if (!errors[f.name]) payload[f.name] = f.type === 'integer' ? Math.trunc(n) : n;
      } else {
        payload[f.name] = raw;
      }
    }
    return { ok: Object.keys(errors).length === 0, errors, payload };
  }

  async function generate() {
    if (!selected) return;
    const local = validateLocal(selected);
    setFieldErrors(local.errors);
    setError(null);
    setCadResult(null);
    setPcbResult(null);
    if (!local.ok) return;
    setBusy(true);
    try {
      const res = await fetch(`${TRINITY_API_URL}/templates/${encodeURIComponent(selected.id)}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ values: local.payload }),
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        // Template 422 shape: {field, allowed_range, value_received, message}
        if (body && typeof body === 'object' && body.field && body.allowed_range) {
          const f = selected.fields.find((x) => x.name === body.field);
          const range = body.allowed_range;
          const min = range?.min;
          const max = range?.max;
          const name = f?.label || body.field;
          const msg = body.message || `${name} is out of range: allowed ${min}..${max}${f?.unit ? ` ${f.unit}` : ''}, got ${body.value_received}.`;
          setFieldErrors({ [body.field]: String(msg) });
          setError(null);
          return;
        }
        const msg = (body?.errors?.[0]?.message) || body?.message || body?.detail || `Request failed (${res.status})`;
        setError(String(msg));
        return;
      }
      if (selected.kind === 'cad') {
        setCadResult(body as TrinityResult);
      } else {
        // Real PCB board templates return a ToolResponse-shaped result.
        if (body && typeof body === 'object' && ('result' in body || 'artifacts' in body) && !('record' in body)) {
          setCadResult(body as TrinityResult);
        } else {
          setPcbResult(body as PcbResult);
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Generation failed.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="app-shell">
      <div className="app-scroll">
        <section className="container" style={{ paddingTop: 32, paddingBottom: 48 }}>
          <div className="section-label">GUIDED CREATE</div>
          <div className="systems-head" style={{ marginBottom: 24 }}>
            <div>
              <h1 style={{ marginBottom: 8 }}>Create from a template</h1>
              <p className="lede" style={{ margin: 0 }}>Pick a template, enter values, generate real artifacts. No chat, no fake results.</p>
            </div>
            <Link href="/chat" className="btn">Chat (Experimental)</Link>
          </div>

          {error ? <p className="ws-error" role="alert">{error}</p> : null}

          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 340px) minmax(0, 1fr)', gap: 20, alignItems: 'start' }}>
            <aside className="ws-panel" aria-label="Template picker">
              <h2 style={{ marginTop: 0 }}>Templates</h2>
              <div style={{ marginBottom: 16 }}>
                <div className="section-label" style={{ marginBottom: 8 }}>CAD</div>
                <div style={{ display: 'grid', gap: 8 }}>
                  {cadTemplates.map((t) => (
                    <button key={t.id} type="button" className={`ws-choice ${selectedId === t.id ? 'is-active' : ''}`} onClick={() => selectTemplate(t)} style={{ textAlign: 'left' }}>
                      <strong>{t.title}</strong>
                      <div className="ws-muted" style={{ fontSize: 12 }}>{t.description}</div>
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <div className="section-label" style={{ marginBottom: 8 }}>PCB</div>
                <div style={{ display: 'grid', gap: 8 }}>
                  {pcbTemplates.map((t) => (
                    <button key={t.id} type="button" className={`ws-choice ${selectedId === t.id ? 'is-active' : ''}`} onClick={() => selectTemplate(t)} style={{ textAlign: 'left' }}>
                      <strong>{t.title}</strong>
                      <div className="ws-muted" style={{ fontSize: 12 }}>{t.id.replace(/^pcb-/, '')}</div>
                    </button>
                  ))}
                </div>
              </div>
            </aside>

            <div style={{ display: 'grid', gap: 20 }}>
              <section className="ws-panel" aria-label="Template form">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'start', flexWrap: 'wrap' }}>
                  <div>
                    <div className="section-label">{selected?.kind?.toUpperCase() || 'TEMPLATE'}</div>
                    <h2 style={{ margin: '6px 0 6px' }}>{selected?.title || 'Select a template'}</h2>
                    <p className="ws-empty" style={{ margin: 0 }}>{selected?.description || ''}</p>
                  </div>
                  <button type="button" className="btn btn-primary" onClick={generate} disabled={!selected || busy}>
                    {busy ? 'Generating…' : 'Generate'}
                  </button>
                </div>

                {selected ? (
                  <div style={{ display: 'grid', gap: 12, marginTop: 20 }}>
                    {selected.fields.map((f) => {
                      const err = fieldErrors[f.name];
                      return (
                        <label key={f.name} style={{ display: 'grid', gap: 6 }}>
                          <span style={{ fontWeight: 600 }}>
                            {f.label} {f.unit ? <span className="ws-muted">({f.unit})</span> : null}
                          </span>
                          {f.allowed_values && f.type !== 'number' && f.type !== 'integer' ? (
                            <select
                              aria-label={f.label}
                              name={f.name}
                              value={values[f.name] ?? ''}
                              onChange={(e) => {
                                setValues((prev) => ({ ...prev, [f.name]: e.target.value }));
                                setFieldErrors((prev) => { const n = { ...prev }; delete n[f.name]; return n; });
                              }}
                              className="ws-input"
                            >
                              {f.allowed_values.map((v) => <option key={String(v)} value={String(v)}>{String(v)}</option>)}
                            </select>
                          ) : (
                          <input
                            aria-label={f.label}
                            name={f.name}
                            value={values[f.name] ?? ''}
                            onChange={(e) => {
                              setValues((prev) => ({ ...prev, [f.name]: e.target.value }));
                              setFieldErrors((prev) => { const n = { ...prev }; delete n[f.name]; return n; });
                            }}
                            inputMode={f.type === 'integer' ? 'numeric' : 'decimal'}
                            className="ws-input"
                            placeholder={f.default == null ? '' : String(f.default)}
                          />
                          )}
                          <span className="ws-muted" style={{ fontSize: 12 }}>
                            {f.min != null || f.max != null ? <>Range: {f.min != null ? `${f.min_exclusive ? '>' : '>='} ${f.min}` : 'any'} to {f.max != null ? `<= ${f.max}` : 'any'}{f.unit ? ` ${f.unit}` : ''}. </> : null}
                            {f.help_text || ''}
                          </span>
                          {err ? <span role="alert" style={{ color: '#b43a3a', fontSize: 13 }}>{err}</span> : null}
                        </label>
                      );
                    })}
                  </div>
                ) : null}
              </section>

              {busy ? <div className="ws-panel"><p className="ws-empty">Generating… running real engine checks.</p></div> : null}

              {cadResult ? (
                <>
                  <section className="ws-panel">
                    <div className="section-label">RESULT</div>
                    <h2 style={{ marginTop: 6 }}>Generated {String(cadResult.result?.type || selected?.title || 'CAD part')}</h2>
                    <p className="ws-empty" style={{ marginBottom: 0 }}>
                      {cadResult.success ? 'Generation completed.' : 'Generation reported issues.'} {cadResult.validation?.status ? `Validation: ${cadResult.validation.status}.` : ''}
                    </p>
                  </section>
                  <div className="live-grid">
                    <GeometryViewer result={cadResult} />
                    <ValidationPanel result={cadResult} />
                    <ArtifactPanel result={cadResult} error={null} />
                  </div>
                  <section className="ws-panel">
                    <div className="section-label">DOWNLOADS</div>
                    <h3 style={{ marginTop: 6 }}>Artifacts</h3>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      {(cadResult.artifacts || []).map((a) => {
                        const t = String(a.type).toLowerCase();
                        const needsNative = ['gerber', 'drill', 'kicad_pcb'].includes(t);
                        if (needsNative && nativeMissingReason) {
                          return <button key={a.artifact_id} type="button" className="btn" disabled title={nativeMissingReason}>Download {String(a.type).toUpperCase()} (needs native engine)</button>;
                        }
                        return (
                          <a key={a.artifact_id} className="btn-download" href={getArtifactUrl(a.artifact_id)} target="_blank" rel="noopener noreferrer" download>
                            Download {String(a.type).toUpperCase()}
                          </a>
                        );
                      })}
                      {(!cadResult.artifacts || cadResult.artifacts.length === 0) ? <span className="ws-muted">No artifacts.</span> : null}
                    </div>
                  </section>
                </>
              ) : null}

              {pcbResult ? (
                <section className="ws-panel">
                  <div className="section-label">PCB RESULT</div>
                  <h2 style={{ marginTop: 6 }}>{pcbResult.success ? 'Reference design project created' : 'PCB template failed'}</h2>
                  {pcbResult.record?.record_id ? (
                    <p className="ws-empty">Record ID: <span className="mono">{String(pcbResult.record.record_id)}</span></p>
                  ) : null}
                  {pcbResult.record?.record_id ? (
                    <Link className="btn" href={`/designs/view?id=${encodeURIComponent(String(pcbResult.record.record_id))}`}>Open in Design View</Link>
                  ) : null}
                  <pre style={{ marginTop: 12, whiteSpace: 'pre-wrap', fontSize: 12 }}>{JSON.stringify(pcbResult, null, 2)}</pre>
                </section>
              ) : null}
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
