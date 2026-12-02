import { useRef, useState, useEffect } from 'react';
import { motion, useInView, useReducedMotion } from 'framer-motion';

const METRICS = [
  { n: 1732500, label: 'Records ingested', suffix: '', format: (n) => n.toLocaleString('en-IN') },
  { n: 1562667, label: 'UBIDs assigned', suffix: '', format: (n) => n.toLocaleString('en-IN') },
  { n: 524240,  label: 'Auto-merged', suffix: '', format: (n) => n.toLocaleString('en-IN') },
  { n: 5277,    label: 'Human reviewed', suffix: '', format: (n) => n.toLocaleString('en-IN') },
  { n: 7737427, label: 'Scored record links', suffix: '', format: (n) => n.toLocaleString('en-IN') },
];

function CountUp({ target, format, inView, reduced }) {
  const [display, setDisplay] = useState(0);
  const rafRef = useRef(null);

  useEffect(() => {
    if (!inView || reduced) {
      setDisplay(target);
      return;
    }
    const duration = 1600;
    const start = performance.now();

    const tick = (now) => {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(Math.floor(eased * target));
      if (progress < 1) rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  }, [inView, target, reduced]);

  return <span>{format(display)}</span>;
}

export default function ResultsSection() {
  const headerRef = useRef(null);
  const headerInView = useInView(headerRef, { once: true, margin: '-60px' });
  const metricsRef = useRef(null);
  const metricsInView = useInView(metricsRef, { once: true, margin: '-60px' });
  const reduced = useReducedMotion();

  return (
    <section id="results" className="lp-section lp-section--forest" aria-labelledby="results-heading">
      <div className="lp-container">
        <div className="lp-section__header" ref={headerRef}>
          <motion.div
            className="lp-kicker-tag lp-kicker-tag--light"
            initial={{ opacity: 0, y: 12 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            Project Metrics
          </motion.div>
          <motion.h2
            id="results-heading"
            className="lp-section__title lp-section__title--light"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.08 }}
          >
            Numbers from the<br />running system.
          </motion.h2>
          <motion.p
            className="lp-section__desc lp-section__desc--light"
            initial={{ opacity: 0, y: 16 }}
            animate={headerInView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.14 }}
          >
            These are live project figures. No projections, no extrapolations.
          </motion.p>
        </div>

        <div className="lp-results__grid" ref={metricsRef}>
          {METRICS.map((m, i) => (
            <motion.div
              key={m.label}
              className="lp-results__card"
              initial={{ opacity: 0, y: 24 }}
              animate={metricsInView ? { opacity: 1, y: 0 } : {}}
              transition={{ duration: 0.5, delay: i * 0.08, ease: [0.16, 1, 0.3, 1] }}
            >
              <div className="lp-results__n">
                <CountUp target={m.n} format={m.format} inView={metricsInView} reduced={reduced} />
                {m.suffix}
              </div>
              <div className="lp-results__label">{m.label}</div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
