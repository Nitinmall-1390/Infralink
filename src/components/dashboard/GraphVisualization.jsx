import { useState, useCallback, useEffect, useRef } from 'react';
import {
  ReactFlow,
  MiniMap,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  Handle,
  Position,
  MarkerType,
  useReactFlow,
  ReactFlowProvider
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { Database, Shield, Plus, Minus, Network, Focus, Building2, AlertCircle, Loader } from 'lucide-react';
import { motion } from 'framer-motion';

const API = 'http://127.0.0.1:8000';

// --- Custom Node Component ---
const Overlay = ({ children }) => (
  <div style={{
    position: 'absolute', inset: 0, zIndex: 20,
    display: 'flex', flexDirection: 'column',
    alignItems: 'center', justifyContent: 'center', gap: '16px',
    background: 'color-mix(in srgb, var(--bg) 88%, transparent)', backdropFilter: 'blur(6px)'
  }}>
    {children}
  </div>
);

function getDescendants(nodeId, allEdges) {
  const children = allEdges.filter(e => e.source === nodeId).map(e => e.target);
  let descendants = [...children];
  for (const child of children) {
    descendants = descendants.concat(getDescendants(child, allEdges));
  }
  return descendants;
}

const CustomNode = ({ data }) => {
  let Icon = Database;
  if (data.type === 'ubid') Icon = Shield;
  if (data.type === 'dept') Icon = Building2;
  if (data.type === 'hub') Icon = Network;

  const isHub = data.type === 'hub';

  return (
    <motion.div
      initial={{ scale: 0.8, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      whileHover={{ scale: 1.05, boxShadow: '0 0 24px rgba(252, 76, 2, 0.22)' }}
      style={{
        padding: isHub ? '18px 24px' : '14px 18px',
        borderRadius: isHub ? '0 12px 0 0' : '8px',
        background: 'var(--surface)',
        border: `${isHub ? '2px' : '1px'} solid ${data.borderColor || 'var(--border-interactive)'}`,
        boxShadow: isHub ? '0 8px 32px rgba(38,38,38,0.14)' : 'var(--shadow)',
        color: 'var(--text-h)',
        minWidth: isHub ? '240px' : '200px',
        position: 'relative',
        cursor: isHub ? 'default' : 'grab'
      }}
    >
      <Handle type="target" position={Position.Top} style={{ background: data.color, border: 'none', width: '8px', height: '8px' }} />

      
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
        <div style={{ 
          padding: '8px', 
          borderRadius: '12px', 
          background: data.iconBg || 'var(--surface2)',
          border: `1px solid ${data.borderColor || 'var(--border2)'}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center'
        }}>
          <Icon size={20} color={data.color} />
        </div>
        
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: '0.85rem', fontWeight: '600', letterSpacing: '0.01em', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '160px', color: 'var(--text-h)' }}>{data.label}</div>
          <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: '2px', letterSpacing: '0.05em' }}>{data.sub}</div>
        </div>
        
        {data.hasChildren && (
          <button 
            onClick={(e) => { e.stopPropagation(); if (data.onToggle) data.onToggle(data.id, data.type); }}
            style={{ 
              background: 'var(--surface2)', 
              border: '1px solid var(--border-interactive)', 
              color: 'var(--text-h)', 
              borderRadius: '8px', 
              width: '28px',
              height: '28px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              transition: 'all 0.2s'
            }}
          >
            {data.isExpanded ? <Minus size={14} /> : <Plus size={14} />}
          </button>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} style={{ background: data.color, border: 'none', width: '8px', height: '8px' }} />
    </motion.div>
  );
};

const nodeTypes = { custom: CustomNode };

function FlowContent() {
  const { fitView } = useReactFlow();
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isDark, setIsDark] = useState(() => (
    typeof document !== 'undefined' && document.body.classList.contains('dark-mode')
  ));

  useEffect(() => {
    const syncTheme = () => setIsDark(document.body.classList.contains('dark-mode'));
    const observer = new MutationObserver(syncTheme);
    observer.observe(document.body, { attributes: true, attributeFilter: ['class'] });
    return () => observer.disconnect();
  }, []);

  // Use a ref so onToggle always has the latest fitView without stale closures
  const fitViewRef = useRef(fitView);
  useEffect(() => { fitViewRef.current = fitView; }, [fitView]);

  const onToggleRef = useRef();
  const toggleHandler = useCallback((id, type) => {
    onToggleRef.current?.(id, type);
  }, []);

  // ── onToggle: defined BEFORE useEffect so it is stable at node-creation time ─
  const onToggle = useCallback(async (id, type) => {
    // ── COLLAPSE ────────────────────────────────────────────────────────────
    let isExpanded = false;
    setNodes(nds => {
      const node = nds.find(n => n.id === id);
      isExpanded = node?.data?.isExpanded ?? false;
      return nds;
    });

    if (isExpanded) {
      setEdges(eds => {
        const descendants = getDescendants(id, eds);
        setNodes(nds =>
          nds
            .filter(n => !descendants.includes(n.id))
            .map(n => n.id === id ? { ...n, data: { ...n.data, isExpanded: false } } : n)
        );
        return eds.filter(e => e.source !== id && !descendants.includes(e.source));
      });
      return;
    }

    // ── EXPAND ──────────────────────────────────────────────────────────────
    let parentNode = null;
    setNodes(nds => { parentNode = nds.find(n => n.id === id); return nds; });
    if (!parentNode) return;

    try {
      let newNodes = [];
      let newEdges = [];

      if (type === 'ubid') {
        const res = await fetch(`${API}/api/ubid/${id}/sources`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const payload = await res.json();
        const records = payload.records || [];

        const depts = [...new Set(records.map(r => r.source_department).filter(Boolean))];
        if (depts.length === 0) return; // nothing to expand

        const spacing = 260;
        const startX = -((depts.length - 1) * spacing) / 2;

        depts.forEach((dept, i) => {
          const deptId = `dept-${id}-${dept.replace(/\s+/g, '_')}`;
          newNodes.push({
            id: deptId,
            type: 'custom',
            position: { x: startX + i * spacing, y: 220 },
            data: {
              id: deptId,
              label: dept,
              sub: 'Department Registry',
              type: 'dept',
              color: 'var(--color-danger-text)',
              iconBg: 'var(--danger-tint)',
              borderColor: 'var(--accent-2-line)',
              miniMapColor: '#C9362D',
              hasChildren: true,
              isExpanded: false,
              onToggle: toggleHandler,
              parentUbid: id
            }
          });
          newEdges.push({
            id: `e-${id}-${deptId}`,
            source: id,
            target: deptId,
            animated: true,
            style: { stroke: 'var(--color-danger-text)', strokeWidth: 2 },
            type: 'smoothstep'
          });
        });

      } else if (type === 'dept') {
        const ubid = parentNode.data.parentUbid;
        const deptName = parentNode.data.label;

        const res = await fetch(`${API}/api/ubid/${ubid}/sources`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const payload = await res.json();
        const records = (payload.records || []).filter(r => r.source_department === deptName);

        if (records.length === 0) return;

        const spacing = 210;
        const startX = -((records.length - 1) * spacing) / 2;

        records.forEach((rec, i) => {
          const recId = `rec-${rec.id}`;
          newNodes.push({
            id: recId,
            type: 'custom',
            position: { x: startX + i * spacing, y: 220 },
            data: {
              id: recId,
              label: rec.name || `Record ${rec.id.substring(0, 8)}`,
              sub: `ID: ${String(rec.id).substring(0, 8)}`,
              type: 'source',
              color: 'var(--text-muted)',
              iconBg: 'var(--surface2)',
              borderColor: 'var(--border2)',
              miniMapColor: '#6B7380',
              hasChildren: false,
              onToggle: toggleHandler
            }
          });
          newEdges.push({
            id: `e-${id}-${recId}`,
            source: id,
            target: recId,
            animated: true,
            style: { stroke: 'var(--border-interactive)', strokeWidth: 2, strokeDasharray: '5,5' },
            type: 'smoothstep',
            markerEnd: { type: MarkerType.ArrowClosed, color: '#8E95A0' }
          });
        });
      }

      // Offset child positions relative to parent
      const absNodes = newNodes.map(n => ({
        ...n,
        position: {
          x: parentNode.position.x + n.position.x,
          y: parentNode.position.y + n.position.y
        }
      }));

      setNodes(nds =>
        nds
          .map(n => n.id === id ? { ...n, data: { ...n.data, isExpanded: true } } : n)
          .concat(absNodes)
      );
      setEdges(eds => [...eds, ...newEdges]);

      setTimeout(() => fitViewRef.current({ padding: 0.2, duration: 800 }), 150);

    } catch (err) {
      console.error('Failed to expand node:', err);
    }
  }, [setEdges, setNodes, toggleHandler]);

  useEffect(() => {
    onToggleRef.current = onToggle;
  }, [onToggle]);

  // ── Initial data load ──────────────────────────────────────────────────────
  useEffect(() => {
    setLoading(true);
    setError(null);

    fetch(`${API}/api/ubid`)
      .then(res => {
        if (!res.ok) throw new Error(`Server responded ${res.status}`);
        return res.json();
      })
      .then(data => {
        const list = Array.isArray(data) ? data : [];
        if (list.length === 0) {
          setLoading(false);
          return;
        }

        // ── Central "UBID Registry" hub node ──────────────────────────────
        const hubNode = {
          id: '__HUB__',
          type: 'custom',
          position: { x: 0, y: 0 },
          data: {
            id: '__HUB__',
            label: 'UBID Registry',
            sub: `${list.length} Entities Registered`,
            type: 'hub',
            color: 'var(--color-accent-surface)',
            iconBg: 'var(--accent-tint)',
            borderColor: 'var(--accent-brand)',
            miniMapColor: '#FC4C02',
            hasChildren: false,
            isExpanded: false,
          }
        };

        // ── Radial layout: all UBID nodes around the hub ─────────────────
        const topUbids = list.slice(0, 12);
        const radius = 380;
        const angleStep = (2 * Math.PI) / topUbids.length;

        const ubidNodes = topUbids.map((ubid, index) => ({
          id: ubid.ubid,
          type: 'custom',
          position: {
            x: Math.cos(index * angleStep - Math.PI / 2) * radius,
            y: Math.sin(index * angleStep - Math.PI / 2) * radius
          },
          data: {
            id: ubid.ubid,
            label: ubid.canonical_name || ubid.ubid,
            sub: `UBID • ${ubid.record_count || 0} records • ${(ubid.source_departments || []).length} depts`,
            type: 'ubid',
            color: 'var(--text-h)',
            iconBg: 'var(--surface2)',
            borderColor: 'var(--border-interactive)',
            miniMapColor: '#6B7380',
            hasChildren: true,
            isExpanded: false,
            onToggle: toggleHandler
          }
        }));

        // ── Edges from hub → each UBID ────────────────────────────────────
        const hubEdges = topUbids.map((ubid) => ({
          id: `hub-${ubid.ubid}`,
          source: '__HUB__',
          target: ubid.ubid,
          style: { stroke: 'var(--accent-line)', strokeWidth: 1.5, strokeDasharray: '6 3' },
          markerEnd: { type: MarkerType.ArrowClosed, color: '#FC4C02' },
          animated: true
        }));

        setNodes([hubNode, ...ubidNodes]);
        setEdges(hubEdges);
        setTimeout(() => fitViewRef.current({ duration: 800, padding: 0.15 }), 150);
        setLoading(false);
      })
      .catch(err => {
        console.error('Knowledge graph load error:', err);
        setError(err.message);
        setLoading(false);
      });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [onToggle]);


  const onNodeDoubleClick = useCallback((event, node) => {
    fitViewRef.current({ nodes: [node], duration: 800, padding: 0.5 });
  }, []);

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        onNodeDoubleClick={onNodeDoubleClick}
        fitView
        colorMode={isDark ? 'dark' : 'light'}
        minZoom={0.2}
        maxZoom={2}
      >
        <Background variant="dots" gap={24} size={1} color={isDark ? '#4B4B4B' : '#D1D5DB'} />
        <Controls style={{
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          boxShadow: 'var(--shadow)'
        }} />
        <MiniMap
          nodeColor={n => n.data?.miniMapColor || '#6B7380'}
          maskColor={isDark ? 'rgba(0, 0, 0, 0.4)' : 'rgba(38, 38, 38, 0.25)'}
          style={{
            background: 'var(--surface)',
            border: '1px solid var(--border)',
            borderRadius: '12px 0 0 0'
          }}
        />
      </ReactFlow>

      {/* Loading state */}
      {loading && (
        <Overlay>
          <Loader size={32} color="var(--color-accent-text)" style={{ animation: 'spin 1s linear infinite' }} />
          <p style={{ color: 'var(--text-muted)', margin: 0 }}>
            Loading Knowledge Graph…
          </p>
          <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
        </Overlay>
      )}

      {/* Error state */}
      {!loading && error && (
        <Overlay>
          <AlertCircle size={36} color="var(--color-danger-text)" />
          <p style={{ color: 'var(--text-h)', margin: 0, fontWeight: 600 }}>
            Could not connect to backend
          </p>
          <p style={{ color: 'var(--text-muted)', margin: 0, fontSize: '0.8rem', textAlign: 'center', maxWidth: 320 }}>
            Make sure the Python backend is running on <code style={{ color: 'var(--color-accent-text)' }}>localhost:8000</code><br />
            <em>{error}</em>
          </p>
        </Overlay>
      )}

      {/* Empty state — backend is up but no data ingested yet */}
      {!loading && !error && nodes.length === 0 && (
        <Overlay>
          <Network size={48} color="var(--color-accent-text)" opacity={0.5} />
          <p style={{ color: 'var(--text-h)', margin: 0, fontWeight: 600, fontSize: '1.1rem' }}>
            No UBID Profiles Found
          </p>
          <p style={{ color: 'var(--text-muted)', margin: 0, fontSize: '0.8rem', textAlign: 'center', maxWidth: 340, lineHeight: 1.6 }}>
            Upload a CSV and run the AI Pipeline to generate UBID profiles.<br />
            The graph will populate automatically once profiles exist.
          </p>
        </Overlay>
      )}

      {/* Helper Legend */}
      {!loading && !error && nodes.length > 0 && (
        <div style={{ position: 'absolute', bottom: 24, left: 24, zIndex: 10, display: 'flex', gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.7rem', color: 'var(--text-muted)', background: 'var(--surface)', padding: '6px 12px', borderRadius: '9999px', border: '1px solid var(--border)', boxShadow: 'var(--shadow)' }}>
            <Focus size={12} /> Double-click to Focus
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.7rem', color: 'var(--text-muted)', background: 'var(--surface)', padding: '6px 12px', borderRadius: '9999px', border: '1px solid var(--border)', boxShadow: 'var(--shadow)' }}>
            <Plus size={12} /> Click + to Expand Node
          </div>
        </div>
      )}
    </div>
  );
}

export default function GraphVisualization() {
  return (
    <div
      className="dashboard-section"
      style={{
        height: '600px',
        background: 'var(--surface)',
        borderRadius: '20px',
        overflow: 'hidden',
        border: '1px solid var(--border)',
        boxShadow: 'var(--shadow)',
        position: 'relative'
      }}
    >
      <div style={{ position: 'absolute', top: 24, left: 24, zIndex: 10, pointerEvents: 'none' }}>
        <h2
          className="dash-card-title"
          style={{
            margin: 0,
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            color: 'var(--text-h)',
            fontSize: '1.2rem',
            fontWeight: '600'
          }}
        >
          <Network size={22} style={{ color: 'var(--color-accent-text)' }} />
          Knowledge Mind-Map
        </h2>
      </div>

      <ReactFlowProvider>
        <FlowContent />
      </ReactFlowProvider>
    </div>
  );
}
