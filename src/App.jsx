import { useState, useEffect } from 'react';
import NewNavbar from './components/landing/new/NewNavbar';
import HeroSection from './components/landing/new/HeroSection';
import ProblemSection from './components/landing/new/ProblemSection';
import HowItWorksSection from './components/landing/new/HowItWorksSection';
import CapabilitiesSection from './components/landing/new/CapabilitiesSection';
import IntelligenceSection from './components/landing/new/IntelligenceSection';
import HumanReviewSection from './components/landing/new/HumanReviewSection';
import ResultsSection from './components/landing/new/ResultsSection';
import FinalCTASection from './components/landing/new/FinalCTASection';
import NewFooter from './components/landing/new/NewFooter';
import Dashboard from './components/dashboard/Dashboard';
import './App.css';

export default function App() {
  const [page, setPage] = useState('landing');

  useEffect(() => {
    if (page !== 'landing') return;
    if (window.location.hash) {
      setTimeout(() => {
        const el = document.getElementById(window.location.hash.substring(1));
        if (el) el.scrollIntoView({ behavior: 'smooth' });
      }, 300);
    }
  }, [page]);

  if (page === 'dashboard') {
    return <Dashboard onBack={() => setPage('landing')} />;
  }

  return (
    <div className="landing-root">
      <NewNavbar onLaunch={() => setPage('dashboard')} />
      <main>
        <HeroSection onLaunch={() => setPage('dashboard')} />
        <ProblemSection />
        <HowItWorksSection />
        <CapabilitiesSection />
        <IntelligenceSection />
        <HumanReviewSection />
        <ResultsSection />
        <FinalCTASection onLaunch={() => setPage('dashboard')} />
      </main>
      <NewFooter onLaunch={() => setPage('dashboard')} />
    </div>
  );
}
