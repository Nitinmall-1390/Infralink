import { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion, AnimatePresence } from 'framer-motion';

const RECORDS = [
  {
    source: 'GST Registry',
    id: 'GST-29AAXCS1234F1Z5',
    name: 'Siliguri Flower Pvt Ltd',
    address: '12-B, Hill Cart Rd, Siliguri',
    phone: '+91-353-2543221',
    color: '#3F6658',
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <rect x="2" y="2" width="12" height="12" rx="2" stroke="currentColor" strokeWidth="1.5" />
        <path d="M5 8h6M5 5.5h6M5 10.5h4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    source: 'Municipal Licence',
    id: 'MUN-SLG-2019-04421',
    name: 'S. Flower & Sons',
    address: 'Hill Cart Road, Siliguri - 734001',
    phone: '353-254-3221',
    color: '#548C82',
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path d="M8 2L2 6v8h4v-4h4v4h4V6L8 2z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    source: 'Labour Registration',
    id: 'LBR-WB-SLG-7892-A',
    name: 'Siliguri Flower Private Limited',
    address: '12/B Hill Cart Road, Siliguri WB',
    phone: '03532543221',
    color: '#D6A46D',
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <circle cx="8" cy="5" r="2.5" stroke="currentColor" strokeWidth="1.5" />
        <path d="M3 13c0-2.76 2.24-5 5-5s5 2.24 5 5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    source: 'Industry Records',
    id: 'IND-SLG-FL-2021-883',
    name: 'Siliguri Flower Pvt. Ltd.',
    address: 'Siliguri, Darjeeling District',
    phone: '+91 353 254 3221',
    color: '#B5C6B5',
    icon: (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <path d="M2 12V7l4-4 4 2 4-2v9" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M6 12V9h4v3" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
  },
];

const STAGES = ['fragmented', 'normalizing', 'resolving', 'merging', 'unified'];
const STAGE_DURATION = 2200;
const PAUSE_AFTER_UNIFIED = 2800;

function useAnimationCycle(reduced) {
  const [stage, setStage] = useState(0);
  const timerRef = useRef(null);

  useEffect(() => {
    if (reduced) return;

    const advance = () => {
      setStage((s) => {
        const next = s + 1;
        if (next >= STAGES.length) {
          timerRef.current = setTimeout(() => setStage(0), PAUSE_AFTER_UNIFIED);
          return STAGES.length - 1;
        }
        timerRef.current = setTimeout(advance, next === STAGES.length - 1 ? PAUSE_AFTER_UNIFIED : STAGE_DURATION);
        return next;
      });
    };

    timerRef.current = setTimeout(advance, STAGE_DURATION);
    return () => clearTimeout(timerRef.current);
  }, [reduced]);

  return stage;
}

export default function DatabaseMergeViz() {
  const reduced = useReducedMotion();
  const stage = useAnimationCycle(reduced);

  const isUnified = stage === 4;
  const isMerging = stage === 3;
  const isResolving = stage >= 2;
  const isNormalizing = stage >= 1;

  const stageLabels = [
    'Fragmented Records',
    'Normalising…',
    'Resolving…',
    'Merging…',
    'Unified Identity',
  ];

  return (
    <div className="dbviz" role="img" aria-label="Four database records resolving to a single Unique Business Identifier">
      {/* Stage label */}
      <div className="dbviz__stage-row" aria-live="polite" aria-atomic="true">
        <span className="dbviz__stage-dot" data-stage={STAGES[stage]} />
        <span className="dbviz__stage-label">{stageLabels[stage]}</span>
      </div>

      <AnimatePresence mode="wait">
        {!isUnified ? (
          <motion.div
            key="panels"
            className="dbviz__panels"
            initial={false}
            exit={{ opacity: 0, scale: 0.96 }}
            transition={{ duration: 0.3 }}
          >
            {RECORDS.map((rec, i) => (
              <motion.div
                key={rec.source}
                className="dbviz__panel"
                style={{ '--panel-color': rec.color }}
                animate={
                  reduced
                    ? {}
                    : isMerging
                    ? { scale: 0.9, opacity: 0.6, x: i < 2 ? 20 : -20 }
                    : isNormalizing
                    ? { scale: 1, opacity: 1 }
                    : { scale: 1, opacity: 1 }
                }
                transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
              >
                <div className="dbviz__panel-header">
                  <span className="dbviz__panel-icon" style={{ color: rec.color }}>
                    {rec.icon}
                  </span>
                  <span className="dbviz__panel-source">{rec.source}</span>
                </div>
                <div className="dbviz__panel-body">
                  <div className="dbviz__field">
                    <span className="dbviz__label">Name</span>
                    <span
                      className={`dbviz__value${isNormalizing ? ' dbviz__value--normalized' : ''}`}
                    >
                      {isResolving ? 'Siliguri Flower Pvt Ltd' : rec.name}
                    </span>
                  </div>
                  <div className="dbviz__field">
                    <span className="dbviz__label">ID</span>
                    <span className="dbviz__value dbviz__value--mono">{rec.id}</span>
                  </div>
                  {isNormalizing && (
                    <motion.div
                      className="dbviz__badge dbviz__badge--ok"
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: 0.2 }}
                    >
                      ✓ Normalised
                    </motion.div>
                  )}
                </div>
              </motion.div>
            ))}
          </motion.div>
        ) : (
          <motion.div
            key="unified"
            className="dbviz__unified"
            initial={{ opacity: 0, scale: 0.9, y: 16 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          >
            <div className="dbviz__unified-mark" aria-hidden="true">⬡</div>
            <div className="dbviz__unified-label">Verified Business Identity</div>
            <div className="dbviz__unified-name">Siliguri Flower Pvt Ltd</div>
            <div className="dbviz__unified-ubid">
              <span className="dbviz__ubid-label">UBID</span>
              <span className="dbviz__ubid-value">IN-7K4M2Q9X5T6A</span>
            </div>
            <div className="dbviz__unified-sources">
              {RECORDS.map((r) => (
                <span key={r.source} className="dbviz__unified-source-chip" style={{ '--chip-color': r.color }}>
                  {r.source}
                </span>
              ))}
            </div>
            <div className="dbviz__unified-demo">DEMONSTRATION DATA</div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
