import { useRef } from 'react';
import { motion, useInView } from 'framer-motion';

const INTEL_ITEMS = [
  {
    icon: (
      <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden="true">
        <circle cx="11" cy="11" r="4" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="4" cy="6" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="18" cy="6" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="4" cy="16" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="18" cy="16" r="2" stroke="currentColor" strokeWidth="1.5" />
        <path d="M6 7l3 3M16 7l-3 3M6 15l3-3M16 15l-3-3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    ),
    title: 'Network Graph',
    desc: 'Map relationships between businesses, shared directors, overlapping addresses, and cross-registration patterns.',
  },
  {
    icon: (
      <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden="true">
        <path d="M4 18V8l7-5 7 5v10" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
        <rect x="8" y="12" width="6" height="6" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
    title: 'Compliance Gap Detection',
    desc: 'Identify businesses registered under one department but absent from others. Detect inactive registrations and missing renewals.',
  },
  {
    icon: (
      <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden="true">
        <path d="M3 14l5-5 4 3 5-7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="17" cy="17" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path d="M17 15.5v2l1 1" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    ),
    title: 'Risk & Anomaly Flagging',
    desc: 'Score entities by registration consistency, address validity, and cross-department presence. Flag high-risk clusters automatically.',
  },
  {
    icon: (
      <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden="true">
        <path d="M4 6h14M4 10h10M4 14h6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M14 16l2 2 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
    title: 'Structured Exports',
    desc: 'Export resolved entity lists, match evidence, decision logs, and compliance reports in structured formats.',
  },
];

export default function IntelligenceSection() {
  const headerRef = useRef(null);
  const headerInView = useInView(headerRef, { once: true, margin: '-60px' });

  return (
    <section id="intelligence" className="lp-section lp-section--ivory" aria-labelledby="intel-heading">
      <div className="lp-container">
        <div className="lp-intel__layout">
          <div className="lp-intel__left" ref={headerRef}>
            <motion.div
              className="lp-kicker-tag"
              initial={{ opacity: 0, y: 12 }}
              animate={headerInView ? { opacity: 1, y: 0 } : {}}
              transition={{ duration: 0.5 }}
            >
              Intelligence Layer
            </motion.div>
            <motion.h2
              id="intel-heading"
              className="lp-section__title"
              initial={{ opacity: 0, y: 16 }}
              animate={headerInView ? { opacity: 1, y: 0 } : {}}
              transition={{ duration: 0.5, delay: 0.08 }}
            >
              Beyond duplicate<br />detection.
            </motion.h2>
            <motion.p
              className="lp-section__desc"
              initial={{ opacity: 0, y: 16 }}
              animate={headerInView ? { opacity: 1, y: 0 } : {}}
              transition={{ duration: 0.5, delay: 0.14 }}
            >
              Once businesses are resolved to UBIDs, Infralink enables 
              cross-department intelligence that wasn't previously possible.
            </motion.p>
          </div>

          <div className="lp-intel__right">
            {INTEL_ITEMS.map((item, i) => (
              <IntelItem key={item.title} item={item} index={i} />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function IntelItem({ item, index }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-60px' });
  return (
    <motion.div
      ref={ref}
      className="lp-intel__item"
      initial={{ opacity: 0, x: 24 }}
      animate={inView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.08, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="lp-intel__item-icon">{item.icon}</div>
      <div className="lp-intel__item-body">
        <h3 className="lp-intel__item-title">{item.title}</h3>
        <p className="lp-intel__item-desc">{item.desc}</p>
      </div>
    </motion.div>
  );
}
