import { createContext, useState, useContext, useEffect } from 'react';
import { LANGUAGES, translations } from '../i18n/translations';

const LanguageContext = createContext();
const VALID_CODES = LANGUAGES.map((l) => l.code);

export const LanguageProvider = ({ children }) => {
  const [lang, setLangState] = useState(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('app_lang');
      if (saved && VALID_CODES.includes(saved)) return saved;
    }
    return 'en';
  });

  useEffect(() => {
    document.documentElement.lang = lang;
    // Indic scripts need relaxed tracking / line-height on display type
    document.body.classList.toggle('indic', lang !== 'en');
  }, [lang]);

  const setLang = (code) => {
    if (!VALID_CODES.includes(code)) return;
    setLangState(code);
    localStorage.setItem('app_lang', code);
  };

  const t = (key) => {
    return translations[lang]?.[key] ?? translations.en[key] ?? key;
  };

  return (
    <LanguageContext.Provider value={{ lang, setLang, t, languages: LANGUAGES }}>
      {children}
    </LanguageContext.Provider>
  );
};

export const useLanguage = () => useContext(LanguageContext);
