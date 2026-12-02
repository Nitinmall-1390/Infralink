import { useRef } from 'react';
import { motion, useInView } from 'framer-motion';

const BANDS = [
  {
    id: 'auto',
    label: 'AUTO-MERGE',
    n: '524,240',
    pct: 90.3,
    desc: 'High-confidence pairs resolved automatically. Score above threshold, evidence strong, no human needed.',
    color: '#B5C6B5',
    textColor: '#2D4A2D',
  },
  {
    id: 'review',
    label: 'HUMAN REVIEW',
    n: '5,277',
    pct: 7.4,
    desc: 'Uncertain cases routed to trained reviewers with full match evidence, source records, and decision history.',
    color: '#D6A46D',
    textColor: '#5A3A10',
  },
  {
    id: 'skip',
    label: 'SKIP / REJECT',
    n: '24,041',
    pct: 2.3,
    desc: 'Low-score or contradictory pairs held separate. Retained for future re-evaluation as new data arrives.',
    color: '#E4E1D8',
    textColor: '#4A4A4A',
  },
];

export default function HumanReviewSection() {
  const headerRef = useRef(null);
  const headerInView = useInView(headerRef, { once: true, margin: '-60px' });

  return (
    <section id="review" className="lp-section lp-section--ivory" aria-labelledby="review-heading">
      <div className="lp-container">
        <div className="lp-section__header" ref={headerRef}>
          <motion.div
            className="lp-kicker-tag"
            initial={{ opacity: 0, y: 12 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            Confidence-Tiered Resolution
          </motion.div>
          <motion.h2
            id="review-heading"
            className="lp-section__title"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.08 }}
          >
            Machines handle certainty.<br />Humans handle ambiguity.
          </motion.h2>
          <motion.p
            className="lp-section__desc"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.14 }}
          >
            Every match pair receives a confidence score. High-confidence pairs 
            resolve automatically. Borderline cases go to human reviewers with 
            full context. Nothing is discarded silently.
          </motion.p>
        </div>

        <div className="lp-review__bands">
          {BANDS.map((band, i) => (
            <ReviewBand key={band.id} band={band} index={i} />
          ))}
        </div>

        <motion.div
          className="lp-review__bar-wrap"
          initial={{ opacity: 0, scaleX: 0 }}
          whileInView={{ opacity: 1, scaleX: 1 }}
          viewport={{ once: true, margin: '-60px' }}
          transition={{ duration: 0.8, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
          style={{ transformOrigin: 'left' }}
        >
          {BANDS.map((band) => (
            <div
              key={band.id}
              className="lp-review__bar-segment"
              style={{ width: `${band.pct}%`, background: band.color }}
              title={`${band.label}: ${band.pct}%`}
            />
          ))}
        </motion.div>
      </div>
    </section>
  );
}

function ReviewBand({ band, index }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-60px' });
  return (
    <motion.div
      ref={ref}
      className="lp-review__band"
      style={{ '--band-color': band.color }}
      initial={{ opacity: 0, x: -20 }}
      animate={inView ? { opacity: 1, x: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="lp-review__band-swatch" style={{ background: band.color }} aria-hidden="true" />
      <div className="lp-review__band-body">
        <div className="lp-review__band-top">
          <span className="lp-review__band-label lp-mono">{band.label}</span>
          <span className="lp-review__band-n">{band.n}</span>
        </div>
        <p className="lp-review__band-desc">{band.desc}</p>
      </div>
    </motion.div>
  );
}
