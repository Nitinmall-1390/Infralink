export default function NewFooter({ onLaunch }) {
  const year = new Date().getFullYear();
  const scrollTo = (id) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <footer className="lp-footer" role="contentinfo">
      <div className="lp-container">
        <div className="lp-footer__inner">
          <div className="lp-footer__brand">
            <button
              className="lp-footer__logo"
              onClick={() => scrollTo('hero')}
              aria-label="Scroll to top"
            >
              <span className="lp-footer__logo-mark" aria-hidden="true">⬡</span>
              <span>Infralink</span>
            </button>
            <p className="lp-footer__tagline">
              Unified Business Identity &amp; Active Intelligence Platform<br />
              for Government Registries.
            </p>
          </div>

          <nav className="lp-footer__links" aria-label="Footer navigation">
            <div className="lp-footer__link-group">
              <div className="lp-footer__link-heading">Platform</div>
              {[
                { label: 'Overview', id: 'hero' },
                { label: 'How it works', id: 'how-it-works' },
                { label: 'Capabilities', id: 'capabilities' },
                { label: 'Results', id: 'results' },
              ].map((l) => (
                <button key={l.id} className="lp-footer__link" onClick={() => scrollTo(l.id)}>
                  {l.label}
                </button>
              ))}
            </div>
            <div className="lp-footer__link-group">
              <div className="lp-footer__link-heading">Resources</div>
              <button className="lp-footer__link" onClick={onLaunch}>
                Open Dashboard
              </button>
            </div>
          </nav>
        </div>

        <div className="lp-footer__bottom">
          <span className="lp-footer__copy">© {year} Infralink. Research prototype.</span>
          <span className="lp-footer__notice">
            All business data shown is fictional for demonstration purposes.
          </span>
        </div>
      </div>
    </footer>
  );
}
