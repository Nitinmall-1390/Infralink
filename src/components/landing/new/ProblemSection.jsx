import { motion } from 'framer-motion';
import { useInView } from 'framer-motion';
import { useRef } from 'react';

const RECORDS = [
  {
    source: 'GST Registry',
    name: 'Siliguri Flower Pvt Ltd',
    address: '12-B, Hill Cart Rd, Siliguri',
    phone: '+91-353-2543221',
    id: 'GST-29AAXCS1234F1Z5',
    color: '#3F6658',
  },
  {
    source: 'Municipal Licence',
    name: 'S. Flower & Sons',
    address: 'Hill Cart Road, Siliguri - 734001',
    phone: '353-254-3221',
    id: 'MUN-SLG-2019-04421',
    color: '#548C82',
  },
  {
    source: 'Labour Registration',
    name: 'Siliguri Flower Private Limited',
    address: '12/B Hill Cart Road, Siliguri WB',
    phone: '03532543221',
    id: 'LBR-WB-SLG-7892-A',
    color: '#D6A46D',
  },
  {
    source: 'Industry Records',
    name: 'Siliguri Flower Pvt. Ltd.',
    address: 'Siliguri, Darjeeling District',
    phone: '+91 353 254 3221',
    id: 'IND-SLG-FL-2021-883',
    color: '#B5C6B5',
  },
];

function ProblemCard({ rec, index }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-80px' });
  return (
    <motion.div
      ref={ref}
      className="lp-problem__card"
      style={{ '--card-accent': rec.color }}
      initial={{ opacity: 0, y: 24 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.5, delay: index * 0.1, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="lp-problem__card-source" style={{ color: rec.color }}>
        {rec.source}
      </div>
      <div className="lp-problem__card-row">
        <span className="lp-problem__field-label">Name</span>
        <span className="lp-problem__field-value">{rec.name}</span>
      </div>
      <div className="lp-problem__card-row">
        <span className="lp-problem__field-label">Address</span>
        <span className="lp-problem__field-value">{rec.address}</span>
      </div>
      <div className="lp-problem__card-row">
        <span className="lp-problem__field-label">Phone</span>
        <span className="lp-problem__field-value lp-mono">{rec.phone}</span>
      </div>
      <div className="lp-problem__card-row">
        <span className="lp-problem__field-label">Registry ID</span>
        <span className="lp-problem__field-value lp-mono lp-text-xs">{rec.id}</span>
      </div>
    </motion.div>
  );
}

export default function ProblemSection() {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: '-80px' });

  return (
    <section id="problem" className="lp-section lp-section--cream" aria-labelledby="problem-heading">
      <div className="lp-container">
        <div className="lp-section__header" ref={ref}>
          <motion.div
            className="lp-kicker-tag"
            initial={{ opacity: 0, y: 12 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5 }}
          >
            The Problem
          </motion.div>
          <motion.h2
            id="problem-heading"
            className="lp-section__title"
            initial={{ opacity: 0, y: 16 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.08 }}
          >
            India's business data<br />is fragmented.
          </motion.h2>
          <motion.p
            className="lp-section__desc"
            initial={{ opacity: 0, y: 16 }}
            animate={inView ? { opacity: 1, y: 0 } : {}}
            transition={{ duration: 0.5, delay: 0.14 }}
          >
            The same real-world business can appear as four different entities 
            across government departments. Names are abbreviated, addresses vary, 
            phone numbers use different formats. The result: duplicates, compliance 
            gaps, and unreliable cross-department intelligence.
          </motion.p>
        </div>

        <div className="lp-problem__grid">
          {RECORDS.map((rec, i) => (
            <ProblemCard key={rec.source} rec={rec} index={i} />
          ))}
        </div>

        <motion.div
          className="lp-problem__footnote"
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true, margin: '-60px' }}
          transition={{ duration: 0.6, delay: 0.4 }}
        >
          <span className="lp-problem__footnote-icon" aria-hidden="true">↑</span>
          Four different registry records. One real-world business.
        </motion.div>
      </div>
    </section>
  );
}
