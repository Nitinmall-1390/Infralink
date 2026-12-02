import { useState, useEffect } from 'react';
import { FileSearch, CheckCircle2, AlertTriangle, ArrowRight, GitMerge, Fingerprint } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import CSVUpload from './CSVUpload';

const API = 'http://127.0.0.1:8000';

export default function EntityResolution() {
  const [matches, setMatches] = useState([]);    // all pending pairs
  const [matchIdx, setMatchIdx] = useState(0);   // which pair we're on
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [successResult, setSuccessResult] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = (msg, type = 'success') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3500);
  };

  const fetchData = () => {
    setLoading(true);
    setSuccessResult(null);
    setMatchIdx(0);
    fetch(`${API}/api/review/pending?limit=50`)
      .then(res => res.json())
      .then(data => {
        // backend2 returns an array directly
        const arr = Array.isArray(data) ? data : (data.items || []);
        setMatches(arr);
        setLoading(false);
      })
      .catch(err => {
        console.error(err);
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchData();
  }, []);

  const match = matches[matchIdx] || null;
  const recordA = match?.record1;
  const recordB = match?.record2;

  const handleMerge = async () => {
    if (!match) return;
    setActionLoading(true);
    try {
      const res = await fetch(`${API}/api/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          link_id: match.id,
          decision: 'APPROVE'
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Merge failed');

      const profile = data.resultingProfile;
      setSuccessResult({
        ubid: profile?.ubid || 'Generated',
        anchor: profile?.anchor_type || 'NAME',
        name: profile?.canonical_name || recordA?.name || 'Unknown',
        departments: profile?.source_departments || [],
      });
      showToast(`Merged "${recordA?.name}" ↔ "${recordB?.name}"`, 'success');
    } catch (err) {
      console.error(err);
      showToast(err.message || 'Merge failed', 'error');
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!match) return;
    setActionLoading(true);
    try {
      const res = await fetch(`${API}/api/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          link_id: match.id,
          decision: 'REJECT'
        })
      });
      if (!res.ok) throw new Error('Reject failed');
      showToast(`Kept "${recordA?.name}" and "${recordB?.name}" separate`, 'info');
      // Move to next pair
      if (matchIdx + 1 < matches.length) {
        setMatchIdx(i => i + 1);
      } else {
        fetchData();
      }
    } catch (err) {
      console.error(err);
      showToast(err.message || 'Reject failed', 'error');
    } finally {
      setActionLoading(false);
    }
  };

  const handleContinue = () => {
    setSuccessResult(null);
    if (matchIdx + 1 < matches.length) {
      setMatchIdx(i => i + 1);
    } else {
      fetchData();
    }
  };

  if (loading) return (
    <div style={{ padding: '40px', color: 'var(--text-subtle)', display: 'flex', alignItems: 'center', gap: '12px' }}>
      <div style={{ width: '20px', height: '20px', border: '2px solid var(--border2)', borderTopColor: 'var(--color-accent-surface)', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
      Loading AI Engine…
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="dashboard-section"
    >
      {/* Toast */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            style={{
              position: 'fixed', top: '80px', left: '50%', transform: 'translateX(-50%)',
              zIndex: 9999,
              background: toast.type === 'success' ? 'var(--btn-primary-bg)' : toast.type === 'error' ? 'var(--danger-solid)' : 'var(--surface)',
              color: toast.type === 'info' ? 'var(--text-h)' : 'var(--white)',
              border: toast.type === 'info' ? '1px solid var(--border-interactive)' : 'none',
              padding: '10px 20px', borderRadius: '9999px',
              fontSize: '0.85rem', fontWeight: '600', boxShadow: 'var(--shadow-lift)',
              display: 'flex', alignItems: 'center', gap: '8px'
            }}
          >
            {toast.type === 'success' ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
            {toast.msg}
          </motion.div>
        )}
      </AnimatePresence>

      {/* CSV Upload always visible at top */}
      <CSVUpload onUploadSuccess={fetchData} />

      {/* Success state */}
      <AnimatePresence>
        {successResult && (
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            className="dash-card"
            style={{ textAlign: 'center', padding: '48px 40px', border: '1px solid var(--accent-line)', background: 'var(--accent-tint)', marginBottom: '24px' }}
          >
            <div style={{ display: 'inline-flex', padding: '20px', borderRadius: '50%', background: 'var(--surface)', border: '1px solid var(--accent-line)', color: 'var(--color-accent-text)', marginBottom: '20px' }}>
              <GitMerge size={44} />
            </div>
            <h2 style={{ fontSize: '1.4rem', marginBottom: '12px', color: 'var(--text-h)' }}>Businesses Successfully Merged</h2>
            <p style={{ color: 'var(--text-subtle)', marginBottom: '28px', maxWidth: '420px', margin: '0 auto 28px' }}>
              Both department records now share a single authoritative UBID in the national registry.
            </p>

            <div style={{ background: 'var(--surface2)', padding: '20px', borderRadius: '12px', border: '1px solid var(--border)', display: 'inline-block', textAlign: 'left', marginBottom: '28px' }}>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-subtle)', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '1px' }}>Canonical UBID Generated</div>
              <div style={{ fontSize: '1.2rem', color: 'var(--color-accent-surface)', fontWeight: 700, fontFamily: 'JetBrains Mono, monospace', marginBottom: '4px' }}>{successResult.ubid}</div>
              <div style={{ color: 'var(--text-h)', fontWeight: 600, marginBottom: '10px' }}>{successResult.name}</div>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <span className="dash-badge success">Anchor: {successResult.anchor}</span>
                {successResult.departments.map(d => (
                  <span key={d} className="dash-badge">{d}</span>
                ))}
              </div>
            </div>

            <div>
              <button onClick={handleContinue} className="btn btn--primary btn--lg">
                Continue to Next Review <ArrowRight size={18} style={{ marginLeft: '8px' }} />
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* No pending matches */}
      {!match && !successResult && !loading && (
        <div className="dash-card" style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
          <CheckCircle2 size={40} style={{ margin: '0 auto 16px', color: 'var(--color-accent-text)' }} />
          <p style={{ fontWeight: '600', marginBottom: '8px', color: 'var(--text-h)' }}>Review Queue is Empty</p>
          <p style={{ fontSize: '0.85rem' }}>
            Upload a CSV above to ingest business records — the AI pipeline will automatically find matches
            and queue them here for review.
          </p>
        </div>
      )}

      {/* Match review card */}
      {match && !successResult && (
        <>
          <div className="dash-card-header">
            <h2 className="dash-card-title">
              <FileSearch size={20} style={{ color: 'var(--color-accent-surface)' }} />
              AI Entity Resolution
            </h2>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span className="dash-badge success">Live Analysis</span>
              <span style={{ fontSize: '0.78rem', color: 'var(--text-subtle)', fontWeight: 500 }}>
                {matchIdx + 1} / {matches.length} pairs
              </span>
            </div>
          </div>
          <p style={{ color: 'var(--text-subtle)', marginBottom: '28px' }}>
            Comparing raw incoming records using blocking keys, TF-IDF embeddings, and fuzzy phonetic matching.
          </p>

          <div className="er-grid">
            {/* Record A */}
            <div className="er-record">
              <div className="dash-badge" style={{ marginBottom: '12px', display: 'inline-block' }}>{recordA?.source_department || 'Unknown Dept'}</div>
              <div style={{ fontSize: '0.68rem', color: 'var(--text-subtle)', marginBottom: '8px', fontFamily: 'JetBrains Mono, monospace' }}>
                <Fingerprint size={10} style={{ display: 'inline', marginRight: '4px' }} />
                {recordA?.ubid || 'No UBID yet'}
              </div>
              <div className="er-field">
                <div className="er-label">Business Name</div>
                <div className="er-value er-match">{recordA?.name}</div>
              </div>
              <div className="er-field">
                <div className="er-label">Registered Address</div>
                <div className="er-value er-diff" style={{ fontSize: '0.8rem' }}>{recordA?.address || '—'}</div>
              </div>
              <div className="er-field">
                <div className="er-label">PAN</div>
                <div className="er-value er-match">{recordA?.pan || 'N/A'}</div>
              </div>
              {recordA?.gst && (
                <div className="er-field">
                  <div className="er-label">GST</div>
                  <div className="er-value" style={{ fontSize: '0.75rem', fontFamily: 'JetBrains Mono, monospace' }}>{recordA.gst}</div>
                </div>
              )}
            </div>

            {/* AI Score */}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px', justifyContent: 'center' }}>
              <div className="er-score-circle">
                <div className="er-score-value">{(match.similarity_score * 100).toFixed(0)}<span style={{ fontSize: '1rem' }}>%</span></div>
                <div className="er-score-label">Match Prob.</div>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', alignItems: 'center' }}>
                {(match.matched_fields?.fields || []).includes('name') && (
                  <span className="dash-badge success"><CheckCircle2 size={11} style={{ display: 'inline', marginRight: 3 }} />Name</span>
                )}
                {(match.matched_fields?.fields || []).includes('address') && (
                  <span className="dash-badge success"><CheckCircle2 size={11} style={{ display: 'inline', marginRight: 3 }} />Address</span>
                )}
              </div>
              {match.decision_reason && (
                <div style={{ fontSize: '0.68rem', color: 'var(--text-subtle)', textAlign: 'center', maxWidth: '140px', lineHeight: 1.4 }}>
                  {match.decision_reason}
                </div>
              )}
            </div>

            {/* Record B */}
            <div className="er-record">
              <div className="dash-badge" style={{ marginBottom: '12px', display: 'inline-block' }}>{recordB?.source_department || 'Unknown Dept'}</div>
              <div style={{ fontSize: '0.68rem', color: 'var(--text-subtle)', marginBottom: '8px', fontFamily: 'JetBrains Mono, monospace' }}>
                <Fingerprint size={10} style={{ display: 'inline', marginRight: '4px' }} />
                {recordB?.ubid || 'No UBID yet'}
              </div>
              <div className="er-field">
                <div className="er-label">Business Name</div>
                <div className="er-value er-diff">{recordB?.name}</div>
              </div>
              <div className="er-field">
                <div className="er-label">Registered Address</div>
                <div className="er-value er-diff" style={{ fontSize: '0.8rem' }}>{recordB?.address || '—'}</div>
              </div>
              <div className="er-field">
                <div className="er-label">PAN</div>
                <div className="er-value er-match">{recordB?.pan || 'N/A'}</div>
              </div>
              {recordB?.gst && (
                <div className="er-field">
                  <div className="er-label">GST</div>
                  <div className="er-value" style={{ fontSize: '0.75rem', fontFamily: 'JetBrains Mono, monospace' }}>{recordB.gst}</div>
                </div>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '16px', marginTop: '28px' }}>
            <button
              onClick={handleMerge}
              disabled={actionLoading}
              className="btn btn--primary btn--lg"
              style={{ flex: 1, justifyContent: 'center' }}
            >
              <GitMerge size={18} />
              {actionLoading ? 'Merging…' : 'Resolve & Merge into Single UBID'}
            </button>
            <button
              onClick={handleReject}
              disabled={actionLoading}
              className="btn btn--outline btn--lg"
              style={{ flex: 1, justifyContent: 'center' }}
            >
              <ArrowRight size={18} />
              Ignore & Keep Separate
            </button>
          </div>

          {/* Confidence Breakdown */}
          {match.matched_fields?.breakdown && Object.keys(match.matched_fields.breakdown).some(k => typeof match.matched_fields.breakdown[k] === 'number') && (
            <div className="dash-card" style={{ marginTop: '24px', background: 'var(--bg2)' }}>
              <h3 style={{ fontSize: '0.9rem', marginBottom: '16px', color: 'var(--text-subtle)' }}>Confidence Breakdown</h3>
              <div style={{ display: 'flex', gap: '16px', alignItems: 'center', flexWrap: 'wrap' }}>
                {Object.entries(match.matched_fields.breakdown)
                  .filter(([, v]) => typeof v === 'number')
                  .map(([field, score]) => {
                    let color = 'var(--color-danger-surface)';
                    let icon = <AlertTriangle size={14} />;
                    if (score >= 90) { color = 'var(--text-h)'; icon = <CheckCircle2 size={14} />; }
                    else if (score >= 50) { color = 'var(--color-accent-surface)'; icon = <ArrowRight size={14} />; }
                    return (
                      <div key={field} style={{ flex: 1, minWidth: '120px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px', fontSize: '0.8rem', textTransform: 'capitalize', color: 'var(--text-h)' }}>
                          <span style={{ display: 'flex', alignItems: 'center', gap: '4px', color }}>{icon} {field}</span>
                          <span>{score}%</span>
                        </div>
                        <div style={{ height: '6px', background: 'var(--border2)', borderRadius: '4px', overflow: 'hidden' }}>
                          <div style={{ height: '100%', width: `${score}%`, background: color, borderRadius: '4px' }} />
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>
          )}

          {/* Explanation Engine */}
          <div className="dash-card" style={{ marginTop: '16px', background: 'var(--bg2)' }}>
            <h3 style={{ fontSize: '0.9rem', marginBottom: '12px', color: 'var(--text-subtle)' }}>Explanation Engine</h3>
            <div style={{ display: 'flex', gap: '24px', flexWrap: 'wrap' }}>
              <div style={{ flex: 1, minWidth: '200px' }}>
                <div className="er-label">Semantic Similarity</div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-h)' }}>Score: {(match.similarity_score * 100).toFixed(1)}% — {match.similarity_score >= 0.70 ? 'High confidence match' : 'Moderate confidence'}</div>
              </div>
              <div style={{ flex: 1, minWidth: '200px' }}>
                <div className="er-label">Matched Fields</div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-h)' }}>{(match.matched_fields?.fields || ['name', 'address']).join(', ')}</div>
              </div>
              <div style={{ flex: 1, minWidth: '200px' }}>
                <div className="er-label">Decision Reason</div>
                <div style={{ fontSize: '0.82rem', fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-subtle)' }}>
                  {match.decision_reason || 'Blocking key + fuzzy match'}
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </motion.div>
  );
}
