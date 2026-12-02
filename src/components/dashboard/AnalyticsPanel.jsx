import { useState } from 'react';
import { Search, Filter, AlertCircle, Building, Clock, MapPin, FolderOpen } from 'lucide-react';
import { motion } from 'framer-motion';

export default function AnalyticsPanel() {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  // Form State
  const [status, setStatus] = useState('ACTIVE');
  const [pincode, setPincode] = useState('560001');
  const [missingEventType, setMissingEventType] = useState('Inspection');
  const [missingMonths, setMissingMonths] = useState('18');

  const runQuery = async () => {
    setLoading(true);
    setSearched(true);
    try {
      const response = await fetch('http://127.0.0.1:8000/api/analytics/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status,
          pincode,
          missing_event_type: missingEventType,
          missing_event_months: parseInt(missingMonths)
        })
      });
      const data = await response.json();
      setResults(data.data || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="dashboard-section"
      style={{ display: 'flex', flexDirection: 'column', gap: '32px' }}
    >
      <div className="ubid-header">
        <div>
          <h2 className="dash-card-title" style={{ fontSize: '1.75rem', marginBottom: '8px', letterSpacing: '-0.02em', display: 'flex', alignItems: 'center', gap: '16px' }}>
            <div style={{ padding: '10px', background: 'var(--accent-tint)', border: '1px solid var(--accent-line)', borderRadius: '14px', display: 'flex' }}>
              <Search size={32} style={{ color: 'var(--color-accent-surface)' }} />
            </div>
            Advanced Analytics Query
          </h2>
          <p style={{ color: 'var(--text-subtle)', fontSize: '1.1rem', marginLeft: '66px' }}>Cross-department filtering to identify compliance gaps and operational risks.</p>
        </div>
      </div>

      <div className="dash-card glass-panel" style={{ padding: '32px', border: '1px solid var(--border2)', boxShadow: 'var(--shadow-lift)' }}>
        <h3 className="dash-card-title" style={{ marginBottom: '28px', fontSize: '1.2rem' }}>
          <Filter size={20} style={{ color: 'var(--text-muted)' }} />
          Query Parameters
        </h3>
        
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '32px', marginBottom: '32px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <label className="er-label" style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-muted)' }}>
              <Building size={14} /> Target Business Status
            </label>
            <select 
              className="search-input" 
              style={{ width: '100%', height: '46px' }}
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="ACTIVE">Active Businesses</option>
              <option value="DORMANT">Dormant Businesses</option>
              <option value="CLOSED">Closed Businesses</option>
            </select>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <label className="er-label" style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--text-muted)' }}>
              <Search size={14} /> Target Pincode (Area)
            </label>
            <input 
              type="text" 
              className="search-input" 
              style={{ width: '100%', height: '46px' }} 
              value={pincode}
              onChange={(e) => setPincode(e.target.value)}
              placeholder="e.g. 560058"
            />
          </div>

          <div style={{ 
            gridColumn: '1 / -1', 
            padding: '24px', 
            background: 'var(--danger-tint)', 
            border: '1px solid var(--accent-2-line)', 
            borderRadius: '12px 0 0 0',
            position: 'relative'
          }}>
            <div style={{ position: 'absolute', top: 0, left: 0, width: '4px', height: '100%', background: 'var(--accent-2)' }} />
            
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '24px', color: 'var(--text-h)', fontWeight: '600', fontSize: '0.95rem' }}>
              <AlertCircle size={20} style={{ color: 'var(--color-danger-surface)' }} />
              Missing Compliance Event Filter
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '32px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <label className="er-label" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Clock size={14} /> Event Type Missing
                </label>
                <select 
                  className="search-input" 
                  style={{ width: '100%', height: '46px' }}
                  value={missingEventType}
                  onChange={(e) => setMissingEventType(e.target.value)}
                >
                  <option value="Inspection">Safety Inspection</option>
                  <option value="Renewal">License Renewal</option>
                  <option value="Filing">Tax Filing (GSTR-3B)</option>
                </select>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <label className="er-label" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <Clock size={14} /> Timeframe (Months)
                </label>
                <input 
                  type="number" 
                  className="search-input" 
                  style={{ width: '100%', height: '46px' }} 
                  value={missingMonths}
                  onChange={(e) => setMissingMonths(e.target.value)}
                />
              </div>
            </div>
          </div>
        </div>

        <button className="primary-btn" onClick={runQuery} disabled={loading} style={{ width: '100%', height: '52px', fontSize: '1.1rem', marginTop: '8px' }}>
          {loading ? 'Running Complex Query...' : 'Execute Intelligence Query'}
        </button>
      </div>

      {searched && (
        <div className="dash-card glass-panel" style={{ padding: '32px', border: '1px solid var(--border2)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '32px' }}>
            <h3 className="dash-card-title" style={{ fontSize: '1.2rem' }}>
              <Building size={20} style={{ color: 'var(--color-accent-text)' }} />
              Query Results
            </h3>
            <span className="dash-badge" style={{ padding: '6px 14px', fontSize: '0.85rem' }}>
              {results.length} Entities Found
            </span>
          </div>
          
          {results.length === 0 ? (
            <div style={{ color: 'var(--text-subtle)', textAlign: 'center', padding: '60px', background: 'var(--surface2)', borderRadius: '12px' }}>
              <Search size={48} style={{ opacity: 0.35, marginBottom: '16px', color: 'var(--text-subtle)' }} />
              <p style={{ fontSize: '1.1rem', color: 'var(--text-h)' }}>No businesses match these exact criteria.</p>
              <p style={{ fontSize: '0.85rem', color: 'var(--text-subtle)', marginTop: '4px' }}>Try removing the pincode filter or changing the status.</p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {results.map((ubidProfile) => (
                <div key={ubidProfile.ubid} style={{ 
                  padding: '20px 24px', 
                  background: 'var(--surface)', 
                  borderRadius: '12px 0 0 0', 
                  border: '1px solid var(--border)', 
                  transition: 'all 0.2s',
                  cursor: 'pointer'
                }} className="result-item-hover">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '12px' }}>
                    <div>
                      <div style={{ fontSize: '1.1rem', fontWeight: '600', color: 'var(--text-h)' }}>{ubidProfile.canonical_name || ubidProfile.name}</div>
                      <div style={{ fontSize: '0.8rem', color: 'var(--color-accent-text)', fontFamily: 'JetBrains Mono, monospace', marginTop: '4px' }}>{ubidProfile.ubid}</div>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '6px' }}>
                      {ubidProfile.missing_compliance_events > 0 && (
                        <div className="dash-badge warning" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '5px 10px', fontSize: '0.75rem' }}>
                          <AlertCircle size={12} />
                          Missing {missingEventType}
                        </div>
                      )}
                      <div className="dash-badge" style={{ padding: '5px 10px', fontSize: '0.75rem' }}>
                        {ubidProfile.event_count} events recorded
                      </div>
                    </div>
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}><MapPin size={13} /> {ubidProfile.canonical_address || 'Address not on record'}</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}><FolderOpen size={13} /> {ubidProfile.record_count} records · Risk: {Math.round(ubidProfile.risk_score || 0)}%</div>
                    {ubidProfile.source_departments && ubidProfile.source_departments.length > 0 && (
                      <div style={{ gridColumn: '1/-1', display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <Building size={13} /> Registered in: {ubidProfile.source_departments.join(' · ')}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

    </motion.div>
  );
}

