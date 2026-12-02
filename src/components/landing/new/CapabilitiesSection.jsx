import { useRef } from 'react';
import { motion, useInView } from 'framer-motion';

const CAPS = [
  {
    size: 'large',
    title: 'Entity Resolution Engine',
    desc: 'Multi-signal matching across name, address, phone, and identifiers. Configurable confidence thresholds. Fully explainable match scores.',
    icon: (
      <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">
        <circle cx="10" cy="14" r="6" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="18" cy="14" r="6" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    ),
    accent: '#3F6658',
  },
  {
    size: 'medium',
    title: 'UBID Registry',
    desc: 'Permanent identifiers that survive record updates and name changes.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M12 2l3 7h7l-5.5 4 2 7L12 16l-6.5 4 2-7L2 9h7z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    ),
    accent: '#548C82',
  },
  {
    size: 'medium',
    title: 'Human Review Queue',
    desc: 'Uncertain matches routed to reviewers with full evidence context.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="8" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path d="M6 20c0-3.31 2.69-6 6-6s6 2.69 6 6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
    accent: '#D6A46D',
  },
  {
    size: 'small',
    title: 'Audit Trail',
    desc: 'Every merge, split, and decision is recorded and reversible.',
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <path d="M4 5h12M4 10h8M4 15h6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
    accent: '#B5C6B5',
  },
  {
    size: 'small',
    title: 'Analytics & Exports',
    desc: 'Compliance queries, anomaly detection, risk flagging, and CSV exports.',
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
        <path d="M3 14l5-5 4 3 5-7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
    accent: '#C98268',
  },
  {
    size: 'wide',
    title: 'Graph Intelligence',
    desc: 'Visualise business relationships, shared addresses, common directors, and network clusters. Surface hidden connections across department silos.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="4" cy="6" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="20" cy="6" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="4" cy="18" r="2" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="20" cy="18" r="2" stroke="currentColor" strokeWidth="1.5" />
        <path d="M6 7l4 4M18 7l-4 4M6 17l4-4M18 17l-4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
    accent: '#3F6658',
  },
];

function CapCard({ cap, index }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-60px' });
  return (
    <motion.div
      ref={ref}
      className={`lp-caps__card lp-caps__card--${cap.size}`}
      style={{ '--cap-accent': cap.accent }}
      initial={{ opacity: 0, y: 20 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.06, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="lp-caps__card-icon" style={{ color: cap.accent }}>
        {cap.icon}
      </div>
      <h3 className="lp-caps__card-title">{cap.title}</h3>
      <p className="lp-caps__card-desc">{cap.desc}</p>
    </motion.div>
  );
}

export default function CapabilitiesSection() {
  const headerRef = useRef(null);
  const headerInView = useInView(headerRef, { once: true, margin: '-60px' });

  return (
    <section id="capabilities" className="lp-section lp-section--cream" aria-labelledby="caps-heading">
      <div className="lp-container">
        <div className="lp-section__header" ref={headerRef}>
          <motion.div
            className="lp-kicker-tag"
            initial={{ opacity: 0, y: 12 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            Capabilities
          </motion.div>
          <motion.h2
            id="caps-heading"
            className="lp-section__title"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.08 }}
          >
            Everything you need to build<br />a reliable business registry.
          </motion.h2>
        </div>

        <div className="lp-caps__grid">
          {CAPS.map((cap, i) => (
            <CapCard key={cap.title} cap={cap} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}
