import { useState, useEffect, useRef } from 'react';
import { Globe, Check, ChevronDown } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

/*
 * New-style language picker: globe button opening a panel that lists the
 * top 10 Indian languages with their native names. Click-outside, Escape
 * and focus handling included.
 */
export default function LanguagePicker() {
  const { lang, setLang, languages } = useLanguage();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (ref.current && !ref.current.contains(event.target)) setOpen(false);
    };
    const handleKey = (event) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKey);
    };
  }, []);

  const current = languages.find((l) => l.code === lang) || languages[0];

  return (
    <div className="lang-picker" ref={ref}>
      <button
        className={`lang-picker__btn${open ? ' open' : ''}`}
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Language: ${current.english}`}
        title={`Language: ${current.english}`}
      >
        <Globe size={17} />
        <span className="lang-picker__code">{current.code.toUpperCase()}</span>
        <ChevronDown size={14} className={`lang-picker__chev${open ? ' up' : ''}`} />
      </button>

      {open && (
        <div className="lang-picker__panel" role="listbox" aria-label="Select language">
          <p className="lang-picker__heading">भाषा चुनें · Choose language</p>
          {languages.map((l) => (
            <button
              key={l.code}
              role="option"
              aria-selected={l.code === lang}
              className={`lang-picker__item${l.code === lang ? ' active' : ''}`}
              onClick={() => { setLang(l.code); setOpen(false); }}
            >
              <span className="lang-picker__native">{l.native}</span>
              <span className="lang-picker__english">{l.english}</span>
              {l.code === lang && <Check size={15} className="lang-picker__check" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
