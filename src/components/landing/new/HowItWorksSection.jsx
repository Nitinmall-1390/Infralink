import { useRef } from 'react';
import { motion, useInView } from 'framer-motion';

const STEPS = [
  {
    num: '01',
    label: 'INGEST',
    title: 'Ingest heterogeneous records',
    desc: 'Pull structured and semi-structured registrations from GST, municipal, labour, and industry databases. No source-system modification required.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M4 7h16M4 12h16M4 17h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="20" cy="17" r="3" stroke="currentColor" strokeWidth="1.5" />
        <path d="M20 15v2l1 1" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    num: '02',
    label: 'NORMALISE',
    title: 'Normalise inconsistent data',
    desc: 'Standardise business names, resolve abbreviations, unify address formats, and format phone numbers across all registries.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M4 6h16M4 10h12M4 14h8M12 18h8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M18 16l2 2-2 2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    num: '03',
    label: 'RESOLVE',
    title: 'Resolve matching entities',
    desc: 'Score record pairs using a multi-signal matching pipeline — name similarity, address proximity, identifier overlap — to determine which records describe the same business.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="8" cy="12" r="4" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="16" cy="12" r="4" stroke="currentColor" strokeWidth="1.5" />
        <path d="M12 9v6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    num: '04',
    label: 'IDENTIFY',
    title: 'Assign permanent UBIDs',
    desc: 'Assign a Unique Business Identifier to each resolved entity cluster. The UBID persists across record updates and links all source IDs under one canonical identity.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M12 2l3 7h7l-5.5 4 2 7L12 16l-6.5 4 2-7L2 9h7L12 2z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    num: '05',
    label: 'GOVERN',
    title: 'Route uncertain matches for review',
    desc: 'High-confidence pairs auto-merge. Uncertain cases route to human reviewers with full evidence. All decisions are auditable and reversible.',
    icon: (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M9 12l2 2 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
];

export default function HowItWorksSection() {
  const headerRef = useRef(null);
  const headerInView = useInView(headerRef, { once: true, margin: '-60px' });

  return (
    <section id="how-it-works" className="lp-section lp-section--ivory" aria-labelledby="hiw-heading">
      <div className="lp-container">
        <div className="lp-section__header" ref={headerRef}>
          <motion.div
            className="lp-kicker-tag"
            initial={{ opacity: 0, y: 12 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            How it works
          </motion.div>
          <motion.h2
            id="hiw-heading"
            className="lp-section__title"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.08 }}
          >
            From fragmented registrations<br />to one verified identity.
          </motion.h2>
          <motion.p
            className="lp-section__desc"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.14 }}
          >
            A five-stage pipeline that runs entirely within your infrastructure, 
            without exposing source data to external services.
          </motion.p>
        </div>

        <div className="lp-hiw__steps">
          {STEPS.map((step, i) => (
            <StepCard key={step.num} step={step} index={i} />
          ))}
        </div>
      </div>
    </section>
  );
}

function StepCard({ step, index }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-60px' });
  return (
    <motion.div
      ref={ref}
      className="lp-hiw__step"
      initial={{ opacity: 0, x: -24 }}
      animate={inView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.07, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="lp-hiw__step-left">
        <div className="lp-hiw__step-icon">{step.icon}</div>
        {index < STEPS.length - 1 && <div className="lp-hiw__step-line" aria-hidden="true" />}
      </div>
      <div className="lp-hiw__step-right">
        <div className="lp-hiw__step-kicker">
          <span className="lp-hiw__step-num lp-mono">{step.num}</span>
          <span className="lp-hiw__step-label">{step.label}</span>
        </div>
        <h3 className="lp-hiw__step-title">{step.title}</h3>
        <p className="lp-hiw__step-desc">{step.desc}</p>
      </div>
    </motion.div>
  );
}
