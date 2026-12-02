import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

export default function NewNavbar({ onLaunch }) {
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const handler = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    if (menuOpen) document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [menuOpen]);

  const scrollTo = (id) => {
    setMenuOpen(false);
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  const navLinks = [
    { label: 'Overview', id: 'hero' },
    { label: 'How it works', id: 'how-it-works' },
    { label: 'Capabilities', id: 'capabilities' },
    { label: 'Results', id: 'results' },
  ];

  return (
    <header
      className={`lp-navbar${scrolled ? ' lp-navbar--scrolled' : ''}`}
      role="banner"
    >
      <div className="lp-navbar__inner">
        <button
          className="lp-navbar__logo"
          onClick={() => scrollTo('hero')}
          aria-label="Infralink — scroll to top"
        >
          <span className="lp-navbar__logo-mark" aria-hidden="true">⬡</span>
          <span className="lp-navbar__logo-text">Infralink</span>
        </button>

        <nav className="lp-navbar__links" aria-label="Primary navigation">
          {navLinks.map((link) => (
            <button
              key={link.id}
              className="lp-navbar__link"
              onClick={() => scrollTo(link.id)}
            >
              {link.label}
            </button>
          ))}
        </nav>

        <div className="lp-navbar__actions">
          <button className="lp-btn lp-btn--primary lp-btn--sm" onClick={onLaunch}>
            Explore platform
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
              <path d="M2.5 7h9M7.5 3l4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>

          {/* Mobile hamburger */}
          <button
            className="lp-navbar__hamburger"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
            ref={menuRef}
          >
            <span /><span /><span />
          </button>
        </div>
      </div>

      <AnimatePresence>
        {menuOpen && (
          <motion.div
            className="lp-navbar__mobile"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.18 }}
          >
            {navLinks.map((link) => (
              <button key={link.id} className="lp-navbar__mobile-link" onClick={() => scrollTo(link.id)}>
                {link.label}
              </button>
            ))}
            <button className="lp-btn lp-btn--primary lp-btn--sm lp-navbar__mobile-cta" onClick={() => { setMenuOpen(false); onLaunch(); }}>
              Explore platform
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
