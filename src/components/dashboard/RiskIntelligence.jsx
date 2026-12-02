import { useState, useEffect } from 'react';
import { AlertTriangle, ShieldAlert, Shield, ShieldCheck } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api';

export default function RiskIntelligence() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);

  const fetchAnomalies = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/anomalies`);
      const json = await res.json();
      setData(json);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnomalies();
  }, []);

  const evaluateAnomalies = async () => {
    setEvaluating(true);
    try {
      await fetch(`${API_BASE}/anomalies/evaluate`, { method: 'POST' });
      await fetchAnomalies();
    } catch (err) {
      console.error(err);
    } finally {
      setEvaluating(false);
    }
  };

  const renderRiskScore = (score) => {
    let color = 'var(--border-interactive)'; // low risk
    if (score >= 80) color = 'var(--color-danger-text)'; // high risk
    else if (score >= 50) color = 'var(--color-accent-text)'; // medium risk

    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <div style={{ 
          width: '40px', height: '40px', borderRadius: '50%', 
          background: `conic-gradient(${color} ${score}%, transparent 0)`,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          position: 'relative'
        }}>
          <div style={{ width: '32px', height: '32px', borderRadius: '50%', background: 'var(--surface)', color: 'var(--text-h)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.75rem', fontWeight: 'bold', fontFamily: 'JetBrains Mono, monospace' }}>
            {score}
          </div>
        </div>
      </div>
    );
  };

  if (loading && !data) {
    return <div className="panel" style={{ padding: '24px' }}>Loading Risk Intelligence...</div>;
  }

  const { stats = { total: 0, high: 0, medium: 0, low: 0 }, data: anomalies = [] } = data || {};

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>Anomaly Detection & Fraud Prevention</h2>
        <button 
          onClick={evaluateAnomalies} 
          disabled={evaluating}
          className="btn btn--primary"
        >
          {evaluating ? 'Running Scanner...' : 'Run Risk Scanner'}
        </button>
      </div>

      {/* Stat Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px' }}>
        <div className="dash-card" style={{ borderLeft: '4px solid var(--accent-2)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '8px' }}>
            <div style={{ padding: '8px', background: 'var(--danger-tint)', borderRadius: '8px', color: 'var(--color-danger-surface)' }}>
              <ShieldAlert size={20} />
            </div>
            <h3 style={{ margin: 0, fontSize: '1rem', color: 'var(--text-muted)', fontWeight: 500 }}>High Risk</h3>
          </div>
          <p style={{ fontSize: '2rem', fontWeight: '600', margin: 0, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-h)' }}>{stats.high}</p>
        </div>
        
        <div className="dash-card" style={{ borderLeft: '4px solid var(--accent)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '8px' }}>
            <div style={{ padding: '8px', background: 'var(--accent-tint)', borderRadius: '8px', color: 'var(--color-accent-surface)' }}>
              <AlertTriangle size={20} />
            </div>
            <h3 style={{ margin: 0, fontSize: '1rem', color: 'var(--text-muted)', fontWeight: 500 }}>Medium Risk</h3>
          </div>
          <p style={{ fontSize: '2rem', fontWeight: '600', margin: 0, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-h)' }}>{stats.medium}</p>
        </div>
        
        <div className="dash-card" style={{ borderLeft: '4px solid var(--border-interactive)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '8px' }}>
            <div style={{ padding: '8px', background: 'var(--surface2)', borderRadius: '8px', color: 'var(--text-subtle)' }}>
              <Shield size={20} />
            </div>
            <h3 style={{ margin: 0, fontSize: '1rem', color: 'var(--text-muted)', fontWeight: 500 }}>Low Risk</h3>
          </div>
          <p style={{ fontSize: '2rem', fontWeight: '600', margin: 0, fontFamily: 'JetBrains Mono, monospace', color: 'var(--text-h)' }}>{stats.low}</p>
        </div>
      </div>

      {/* Table */}
      <div className="dash-card">
        <h3 style={{ marginBottom: '16px', fontSize: '1.1rem', color: 'var(--text-h)', fontWeight: 600 }}>Detected Anomalies</h3>
        {anomalies.length === 0 ? (
          <div style={{ padding: '32px', textAlign: 'center', color: 'var(--text-muted)' }}>
            <ShieldCheck size={48} style={{ margin: '0 auto 16px', opacity: 0.65, color: 'var(--color-accent-text)' }} />
            <p>No anomalies detected in the system.</p>
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table className="data-table" style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ textAlign: 'left' }}>
                  <th style={{ padding: '12px 16px' }}>UBID</th>
                  <th style={{ padding: '12px 16px' }}>Risk Score</th>
                  <th style={{ padding: '12px 16px' }}>Anomaly Type</th>
                  <th style={{ padding: '12px 16px' }}>Reason</th>
                  <th style={{ padding: '12px 16px' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {anomalies.map(anomaly => (
                  <tr key={anomaly.id}>
                    <td style={{ padding: '12px 16px', fontFamily: 'JetBrains Mono, monospace' }}>{anomaly.ubid || 'N/A'}</td>
                    <td style={{ padding: '12px 16px' }}>{renderRiskScore(anomaly.risk_score)}</td>
                    <td style={{ padding: '12px 16px', fontWeight: '500', color: 'var(--text-h)' }}>{anomaly.anomaly_type}</td>
                    <td style={{ padding: '12px 16px', fontSize: '0.9rem', color: 'var(--text-muted)', maxWidth: '300px' }}>{anomaly.reason}</td>
                    <td style={{ padding: '12px 16px' }}>
                      <span className="dash-badge warning">{anomaly.status}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
