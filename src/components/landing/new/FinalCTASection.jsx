import { useRef } from 'react';
import { motion, useInView } from 'framer-motion';

export default function FinalCTASection({ onLaunch }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-80px' });

  return (
    <section id="cta" className="lp-section lp-section--cream lp-cta" aria-labelledby="cta-heading" ref={ref}>
      <div className="lp-container">
        <div className="lp-cta__inner">
          <motion.div
            className="lp-kicker-tag"
            initial={{ opacity: 0, y: 12 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            Get started
          </motion.div>
          <motion.h2
            id="cta-heading"
            className="lp-cta__heading"
            initial={{ opacity: 0, y: 20 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.08 }}
          >
            Every business deserves<br />one trusted identity.
          </motion.h2>
          <motion.p
            className="lp-cta__sub"
            initial={{ opacity: 0, y: 20 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.14 }}
          >
            Explore the live Infralink platform — entity resolution, graph intelligence, 
            human review queue, analytics and more.
          </motion.p>
          <motion.div
            className="lp-cta__actions"
            initial={{ opacity: 0, y: 20 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.2 }}
          >
            <button className="lp-btn lp-btn--primary lp-btn--lg" onClick={onLaunch}>
              Open the platform
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
          </motion.div>

          <motion.div
            className="lp-cta__ubid-demo"
            initial={{ opacity: 0, y: 16 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.6, delay: 0.28 }}
          >
            <span className="lp-cta__ubid-label">Sample UBID</span>
            <span className="lp-cta__ubid-value lp-mono">IN-7K4M2Q9X5T6A</span>
            <span className="lp-cta__ubid-note">DEMONSTRATION DATA</span>
          </motion.div>
        </div>

        {/* Decorative corner marks */}
        <div className="lp-cta__corner lp-cta__corner--tl" aria-hidden="true" />
        <div className="lp-cta__corner lp-cta__corner--br" aria-hidden="true" />
      </div>
    </section>
  );
}
