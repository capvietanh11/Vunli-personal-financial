import { Header } from "./Header";
import { Hero } from "./Hero";
import { FeatureGrid } from "./FeatureGrid";
import { HowItWorks } from "./HowItWorks";
import { Pricing } from "./Pricing";
import { TrustApprove } from "./TrustApprove";
import { TrustChat } from "./TrustChat";
import { Faq } from "./Faq";
import { FinalCta } from "./FinalCta";
import { Footer } from "./Footer";
import { BackToTop } from "../BackToTop";

export function LandingPage() {
  return (
    <div className="font-landing-body min-h-screen bg-surface">
      <Header />
      <Hero />
      <FeatureGrid />
      <HowItWorks />
      <Pricing />
      <TrustApprove />
      <TrustChat />
      <Faq />
      <FinalCta />
      <Footer />
      <BackToTop />
    </div>
  );
}
