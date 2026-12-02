import { motion } from 'framer-motion';
import DatabaseMergeViz from './DatabaseMergeViz';

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  show: (i = 0) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, ease: [0.16, 1, 0.3, 1], delay: i * 0.08 },
  }),
};

export default function HeroSection({ onLaunch }) {
  return (
    <section id="hero" className="lp-hero" aria-labelledby="hero-heading">
      <div className="lp-hero__inner lp-container">
        <div className="lp-hero__content">
          <motion.div
            className="lp-hero__kicker"
            variants={fadeUp}
            custom={0}
            initial="hidden"
            animate="show"
          >
            <span className="lp-kicker-dot" aria-hidden="true" />
            Government Registry Intelligence
          </motion.div>

          <motion.h1
            id="hero-heading"
            className="lp-hero__heading"
            variants={fadeUp}
            custom={1}
            initial="hidden"
            animate="show"
          >
            One business.<br />
            Four records.<br />
            <span className="lp-hero__heading-accent">One identity.</span>
          </motion.h1>

          <motion.p
            className="lp-hero__sub"
            variants={fadeUp}
            custom={2}
            initial="hidden"
            animate="show"
          >
            Infralink ingests heterogeneous departmental registrations, normalises 
            inconsistent names and addresses, and resolves every record to a single 
            Unique Business Identifier — without modifying source systems.
          </motion.p>

          <motion.div
            className="lp-hero__actions"
            variants={fadeUp}
            custom={3}
            initial="hidden"
            animate="show"
          >
            <button className="lp-btn lp-btn--primary lp-btn--lg" onClick={onLaunch}>
              Explore the platform
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            <button
              className="lp-btn lp-btn--outline lp-btn--lg"
              onClick={() => {
                const el = document.getElementById('how-it-works');
                if (el) el.scrollIntoView({ behavior: 'smooth' });
              }}
            >
              See how it works
            </button>
          </motion.div>

          <motion.div
            className="lp-hero__metrics"
            variants={fadeUp}
            custom={4}
            initial="hidden"
            animate="show"
          >
            {[
              { n: '1.73M', label: 'records ingested' },
              { n: '1.56M', label: 'UBIDs assigned' },
              { n: '7.74M', label: 'scored links' },
            ].map(({ n, label }) => (
              <div className="lp-hero__metric" key={label}>
                <span className="lp-hero__metric-n">{n}</span>
                <span className="lp-hero__metric-l">{label}</span>
              </div>
            ))}
          </motion.div>
        </div>

        <motion.div
          className="lp-hero__visual"
          initial={{ opacity: 0, x: 32 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.8, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
          aria-hidden="false"
        >
          <DatabaseMergeViz />
        </motion.div>
      </div>

      {/* Decorative background rings */}
      <div className="lp-hero__bg" aria-hidden="true">
        <div className="lp-hero__ring lp-hero__ring--1" />
        <div className="lp-hero__ring lp-hero__ring--2" />
      </div>
    </section>
  );
}
