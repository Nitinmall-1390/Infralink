import { useState, useRef } from 'react';
import { UploadCloud, CheckCircle2, AlertTriangle, FileSpreadsheet, GitMerge, Network, Users, Layers, Download, Table } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const API = 'http://127.0.0.1:8000';

// The sample CSV content — matches exactly what the backend expects
const SAMPLE_CSV_CONTENT = `name,address,department,phone,pan,gst
Sharma Electronics Pvt Ltd,"12 MG Road, Bangalore, Karnataka 560001",GST,9876543210,AABCS1234A,29AABCS1234A1Z5
Sharma Electronics Private Limited,"12 M.G. Road, Bengaluru, Karnataka 560001",MCA,9876543210,AABCS1234A,
Sharma Electronics,"MG Road Bangalore 560001",LABOUR,,AABCS1234A,
Reliance Retail Limited,"3rd Floor, One BKC, Bandra Kurla Complex, Mumbai, Maharashtra 400051",GST,9999888877,AAACR5055K,27AAACR5055K1Z3
Reliance Retail Ltd,"BKC Mumbai 400051",MUNICIPAL,9999888877,,
Reliance Retail,"One BKC Bandra Kurla Complex Mumbai",MCA,,AAACR5055K,
Infosys Technologies Ltd,"Electronics City, Hosur Road, Bangalore, Karnataka 560100",GST,8088123456,AAACI1681G,29AAACI1681G1Z4
Infosys Technologies Limited,"Electronics City Bangalore 560100",MCA,8088123456,AAACI1681G,
Infosys Ltd,"Hosur Road Bangalore",LABOUR,,,
Tata Consultancy Services Limited,"TCS House, Raveline Street, Fort, Mumbai, Maharashtra 400001",GST,7766554433,AAACT2727Q,27AAACT2727Q1Z8
TCS Limited,"Raveline Street Fort Mumbai",MUNICIPAL,7766554433,AAACT2727Q,
Tata Consultancy Services,"TCS House Mumbai 400001",MCA,,AAACT2727Q,
Mahindra & Mahindra Ltd,"Gateway Building, Apollo Bunder, Mumbai, Maharashtra 400001",GST,2244668800,AABCM9030D,27AABCM9030D1Z1
Mahindra and Mahindra Limited,"Apollo Bunder Mumbai",MCA,2244668800,AABCM9030D,
Mahindra Mahindra,"Gateway Building Apollo Bunder Mumbai 400001",LABOUR,,,
Wipro Limited,"Doddakannelli, Sarjapur Road, Bangalore, Karnataka 560035",GST,9933774455,AAACW4786H,29AAACW4786H1Z2
Wipro Ltd,"Sarjapur Road Bangalore 560035",MCA,9933774455,AAACW4786H,
WIPRO,"Doddakannelli Bangalore",LABOUR,,,
HCL Technologies Ltd,"Plot No. 3A, Sector 126, Noida, Uttar Pradesh 201301",GST,9818273645,AAACH2702H,09AAACH2702H1Z7
HCL Technologies Limited,"Sector 126 Noida 201301",MCA,9818273645,AAACH2702H,
HCL Tech,"Plot 3A Sector 126 Noida",MUNICIPAL,,,
Bajaj Auto Limited,"Mumbai-Pune Road, Akurdi, Pune, Maharashtra 411035",GST,9090807060,AAACB4849H,27AAACB4849H1Z6
Bajaj Auto Ltd,"Akurdi Pune 411035",MCA,9090807060,AAACB4849H,
Bajaj Auto,"Mumbai Pune Road Akurdi Pune",LABOUR,,,
Sun Pharmaceutical Industries Ltd,"Sun House, CTS No 201 B/1, Western Express Highway, Goregaon, Mumbai 400063",GST,8855441122,AAACS4594Q,27AAACS4594Q1Z9
Sun Pharma Industries Limited,"Western Express Highway Goregaon Mumbai",MCA,8855441122,AAACS4594Q,
Sun Pharmaceutical,"Sun House Mumbai 400063",LABOUR,,,
Larsen & Toubro Limited,"L&T House, Ballard Estate, Mumbai, Maharashtra 400001",GST,7744332211,AAACL0579N,27AAACL0579N1Z3
L&T Limited,"Ballard Estate Mumbai 400001",MCA,7744332211,AAACL0579N,
Larsen and Toubro,"L and T House Ballard Estate Mumbai",MUNICIPAL,,,
Asian Paints Limited,"6A, Shantinagar, Santacruz East, Mumbai, Maharashtra 400055",GST,6655443322,AAACA0615C,27AAACA0615C1Z4
Asian Paints Ltd,"Santacruz East Mumbai 400055",MCA,6655443322,AAACA0615C,
Asian Paints,"Shantinagar Santacruz Mumbai",LABOUR,,,
ITC Limited,"Virginia House, 37 Jawaharlal Nehru Road, Kolkata, West Bengal 700071",GST,5544332211,AAACI3607G,19AAACI3607G1Z2
ITC Ltd,"JN Road Kolkata 700071",MCA,5544332211,AAACI3607G,
ITC,"Virginia House Kolkata",LABOUR,,,`;

function downloadSampleCSV() {
  const blob = new Blob([SAMPLE_CSV_CONTENT], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'infralink_sample_businesses.csv';
  a.click();
  URL.revokeObjectURL(url);
}

export default function CSVUpload({ onUploadSuccess }) {
  const [dragActive, setDragActive] = useState(false);
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [analysisData, setAnalysisData] = useState(null);
  const [showRecords, setShowRecords] = useState(false);
  const inputRef = useRef(null);

  const handleDrag = function(e) {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") setDragActive(true);
    else if (e.type === "dragleave") setDragActive(false);
  };

  const handleDrop = function(e) {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const handleChange = function(e) {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0]);
    }
  };

  const handleFile = (selectedFile) => {
    if (selectedFile.type === 'text/csv' || selectedFile.name.endsWith('.csv')) {
      setFile(selectedFile);
      setResult(null);
      setAnalysisData(null);
    } else {
      setResult({ error: 'Please upload a valid CSV file.' });
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setResult(null);
    setAnalysisData(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch(`${API}/api/upload`, {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok) {
        setResult({ success: data.message });
        setAnalysisData(data);
        setFile(null);
        if (onUploadSuccess) onUploadSuccess();
      } else {
        setResult({ error: data.detail || data.error || 'Upload failed' });
      }
    } catch {
      setResult({ error: `Network error: make sure backend is running on port 8000` });
    } finally {
      setUploading(false);
    }
  };

  return (
    <motion.div 
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="dash-card" style={{ marginBottom: '32px' }}
    >
      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
        <h3 className="dash-card-title" style={{ margin: 0 }}>
          <FileSpreadsheet size={18} /> Bulk Data Ingestion
        </h3>
        <button
          onClick={(e) => { e.stopPropagation(); downloadSampleCSV(); }}
          style={{
            display: 'flex', alignItems: 'center', gap: '6px',
            background: 'var(--surface2)', border: '1px solid var(--border-interactive)',
            borderRadius: '8px', padding: '7px 14px', cursor: 'pointer',
            fontSize: '0.78rem', fontWeight: '600', color: 'var(--color-accent-surface)',
            transition: 'all 0.2s'
          }}
          title="Download a working sample CSV you can upload directly"
        >
          <Download size={14} /> Download Sample CSV
        </button>
      </div>

      {/* Column guide */}
      <div style={{
        background: 'var(--surface2)', border: '1px solid var(--border)',
        borderRadius: '8px', padding: '10px 14px', marginBottom: '14px',
        fontSize: '0.75rem', color: 'var(--text-subtle)', display: 'flex', gap: '8px', flexWrap: 'wrap'
      }}>
        <span style={{ fontWeight: '600', color: 'var(--text-subtle)' }}>Required columns:</span>
        {['name', 'address', 'department'].map(c => (
          <span key={c} style={{ background: 'var(--accent-tint)', color: 'var(--color-accent-surface)', borderRadius: '4px', padding: '1px 7px', fontFamily: 'JetBrains Mono, monospace', fontWeight: '600' }}>{c}</span>
        ))}
        <span style={{ fontWeight: '600', color: 'var(--text-subtle)', marginLeft: '4px' }}>Optional:</span>
        {['phone', 'pan', 'gst'].map(c => (
          <span key={c} style={{ background: 'var(--surface)', color: 'var(--text-muted)', border: '1px solid var(--border)', borderRadius: '4px', padding: '1px 7px', fontFamily: 'JetBrains Mono, monospace' }}>{c}</span>
        ))}
      </div>
      
      <div 
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => inputRef.current.click()}
        style={{
          border: `2px dashed ${dragActive ? 'var(--accent-brand)' : 'var(--border-interactive)'}`,
          borderRadius: '12px 0 0 0', padding: '40px 24px', textAlign: 'center',
          background: dragActive ? 'var(--accent-tint)' : 'var(--surface2)',
          cursor: 'pointer', transition: 'all 0.2s ease', position: 'relative'
        }}
      >
        <input 
          ref={inputRef} type="file" accept=".csv" 
          onChange={handleChange} style={{ display: 'none' }} 
        />
        
        {!file ? (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
            <UploadCloud size={36} color={dragActive ? 'var(--color-accent-surface)' : 'var(--text-subtle)'} />
            <div>
              <p style={{ fontWeight: '600', marginBottom: '4px', color: 'var(--text-h)' }}>Drag & Drop your CSV file here</p>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-subtle)' }}>or click to browse from your computer</p>
            </div>
            <p style={{ fontSize: '0.72rem', color: 'var(--text-subtle)', marginTop: '4px' }}>
              Download the sample CSV above to see the exact format expected
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
            <FileSpreadsheet size={36} color="var(--color-accent-surface)" />
            <p style={{ fontWeight: '600', color: 'var(--color-accent-surface)' }}>{file.name}</p>
            <p style={{ fontSize: '0.8rem', color: 'var(--text-subtle)' }}>{(file.size / 1024).toFixed(1)} KB — Ready to process</p>
          </div>
        )}
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '20px' }}>
        <div style={{ flex: 1 }}>
          {result?.success && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--color-accent-text)', fontSize: '0.85rem' }}>
              <CheckCircle2 size={16} /> {result.success}
            </div>
          )}
          {result?.error && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--color-danger-text)', fontSize: '0.85rem' }}>
              <AlertTriangle size={16} /> {result.error}
            </div>
          )}
        </div>
        
        <div 
          className={`animated-border-container ${uploading ? 'animating' : ''}`}
          style={{
            position: 'relative',
            borderRadius: '9999px',
            padding: '2px',
            overflow: 'hidden',
            display: 'inline-block',
            cursor: (!file && !uploading) ? 'not-allowed' : 'pointer'
          }}
          onClick={(e) => {
            if (!file || uploading) return;
            handleUpload(e);
          }}
        >
          {uploading && (
            <div className="animated-border-gradient" />
          )}
          <button 
            disabled={!file || uploading}
            className="btn btn--primary"
            style={{ 
              position: 'relative',
              padding: '12px 24px',
              zIndex: 2,
              width: '100%',
              minWidth: '180px',
              boxShadow: uploading ? 'none' : undefined
            }}
          >
            {uploading ? 'Running AI Pipeline...' : 'Upload & Process'}
          </button>
        </div>
      </div>

      {/* ── Live Analysis Results Panel ─────────────────────────────────────── */}
      <AnimatePresence>
        {analysisData && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            style={{ marginTop: '24px', overflow: 'hidden' }}
          >
            <div style={{
              background: 'var(--accent-tint)',
              border: '1px solid var(--accent-line)',
              borderRadius: '12px 0 0 0',
              padding: '20px'
            }}>
              <h4 style={{ fontSize: '0.9rem', color: 'var(--color-accent-surface)', marginBottom: '16px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <CheckCircle2 size={16} /> AI Pipeline Completed — Live Analysis
              </h4>
              
              {/* Stats row */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', marginBottom: '20px' }}>
                <div style={{ background: 'var(--surface)', borderRadius: '10px', padding: '12px', textAlign: 'center', border: '1px solid var(--border)' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: '700', color: 'var(--text-h)', fontFamily: 'JetBrains Mono, monospace' }}>
                    {analysisData.records_ingested || 0}
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '4px' }}>Records Ingested</div>
                </div>
                <div style={{ background: 'var(--surface)', borderRadius: '10px', padding: '12px', textAlign: 'center', border: '1px solid var(--border)' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: '700', color: 'var(--text-h)', fontFamily: 'JetBrains Mono, monospace' }}>
                    {analysisData.matching?.auto_merged || 0}
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '4px' }}>Auto-Merged</div>
                </div>
                <div style={{ background: 'var(--surface)', borderRadius: '10px', padding: '12px', textAlign: 'center', border: '1px solid var(--border)' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: '700', color: 'var(--text-h)', fontFamily: 'JetBrains Mono, monospace' }}>
                    {analysisData.matching?.pending_review || 0}
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '4px' }}>Pending Review</div>
                </div>
                <div style={{ background: 'var(--surface)', borderRadius: '10px', padding: '12px', textAlign: 'center', border: '1px solid var(--border)' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: '700', color: 'var(--text-h)', fontFamily: 'JetBrains Mono, monospace' }}>
                    {analysisData.clustering?.ubid_profiles_total || 0}
                  </div>
                  <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '4px' }}>UBID Profiles</div>
                </div>
              </div>

              {/* Ingested records table */}
              {analysisData.data?.length > 0 && (
                <div style={{ marginBottom: '20px' }}>
                  <div
                    style={{ fontSize: '0.8rem', color: 'var(--text-subtle)', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', userSelect: 'none', fontWeight: '500' }}
                    onClick={() => setShowRecords(r => !r)}
                  >
                    <Table size={14} />
                    {showRecords ? 'Hide' : 'Show'} Ingested Records ({analysisData.data.length})
                    <span style={{ marginLeft: '4px', fontSize: '0.7rem' }}>{showRecords ? '▲' : '▼'}</span>
                  </div>
                  {showRecords && (
                    <div style={{ overflowX: 'auto', maxHeight: '240px', overflowY: 'auto', borderRadius: '8px', border: '1px solid var(--border)', background: 'var(--surface)' }}>
                      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                        <thead>
                          <tr style={{ background: 'var(--surface2)', position: 'sticky', top: 0 }}>
                            <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-subtle)', fontWeight: '600', borderBottom: '1px solid var(--border)' }}>#</th>
                            <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-subtle)', fontWeight: '600', borderBottom: '1px solid var(--border)' }}>Business Name</th>
                            <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-subtle)', fontWeight: '600', borderBottom: '1px solid var(--border)' }}>Record ID</th>
                          </tr>
                        </thead>
                        <tbody>
                          {analysisData.data.map((r, i) => (
                            <tr key={r.id} style={{ borderBottom: '1px solid var(--border)', background: i % 2 === 0 ? 'var(--surface)' : 'var(--surface2)' }}>
                              <td style={{ padding: '7px 12px', color: 'var(--text-subtle)' }}>{i + 1}</td>
                              <td style={{ padding: '7px 12px', color: 'var(--text-h)', fontWeight: '500' }}>{r.name}</td>
                              <td style={{ padding: '7px 12px', color: 'var(--text-subtle)', fontFamily: 'JetBrains Mono, monospace', fontSize: '0.7rem' }}>{r.id?.substring(0, 8)}…</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {/* UBID clusters generated */}
              {analysisData.clustering?.profiles?.length > 0 && (
                <div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-subtle)', marginBottom: '10px', display: 'flex', alignItems: 'center', gap: '6px', fontWeight: '500' }}>
                    <Network size={14} /> Unified Business Identities Created
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '200px', overflowY: 'auto' }}>
                    {analysisData.clustering.profiles.map((p) => (
                      <div key={p.ubid} style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        background: 'var(--surface)',
                        border: '1px solid var(--border)',
                        borderRadius: '8px',
                        padding: '10px 14px'
                      }}>
                        <div>
                          <div style={{ fontWeight: '600', fontSize: '0.85rem', color: 'var(--text-h)' }}>{p.canonical_name}</div>
                          <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'JetBrains Mono, monospace' }}>{p.ubid}</div>
                        </div>
                        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexShrink: 0 }}>
                          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                            <Layers size={12} /> {p.record_count} records
                          </span>
                          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                            <Users size={12} /> {(p.departments || []).join(', ') || '—'}
                          </span>
                          <span className="dash-badge success" style={{ fontSize: '0.65rem' }}>
                            <GitMerge size={10} style={{ display: 'inline', marginRight: 3 }} />
                            Merged
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* No merges message */}
              {analysisData.clustering?.ubid_profiles_total === 0 && (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.82rem', padding: '12px', background: 'var(--surface)', borderRadius: '8px', border: '1px solid var(--border)' }}>
                  <AlertTriangle size={14} style={{ display: 'inline', marginRight: '6px', verticalAlign: 'middle' }} />
                  No businesses were auto-merged — check the Review Queue tab for pending matches that need human approval.
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <style>{`
        .animated-border-container {
          transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .animated-border-container:not(.animating):hover {
          transform: translateY(-2px);
          box-shadow: var(--shadow-lift);
        }
        .animated-border-gradient {
          position: absolute;
          top: -50%;
          left: -50%;
          width: 200%;
          height: 200%;
          background: conic-gradient(transparent, transparent, transparent, var(--accent), var(--accent-2), var(--gray-300), var(--accent));
          animation: spin-border 2s linear infinite;
          z-index: 1;
        }
        @keyframes spin-border {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </motion.div>
  );
}
