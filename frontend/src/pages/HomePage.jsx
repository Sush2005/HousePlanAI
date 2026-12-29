import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";

function HomePage() {
  const navigate = useNavigate();

  return (
    <div className="app">
      <Navbar />

      <main>
        {/* HERO SECTION */}

        <section className="landing-hero">
          <div className="landing-badge">
            AI-POWERED HOUSE PLANNING
          </div>

          <h1>
            Turn Your Ideas Into
            <span> Intelligent House Plans.</span>
          </h1>

          <p>
            Describe your plot and house requirements in simple
            language. HousePlan AI understands your needs,
            generates the layout and validates important
            architectural relationships automatically.
          </p>

          <button
            className="hero-generate-btn"
            onClick={() => navigate("/generate")}
          >
            Generate My House Plan
            <span>→</span>
          </button>

          <div className="hero-info">
            <span>✓ Natural Language Input</span>
            <span>✓ AI Layout Generation</span>
            <span>✓ Architectural Validation</span>
          </div>
        </section>

        {/* ABOUT SECTION */}

        <section className="landing-about">
          <div className="section-small-title">
            HOUSEPLAN AI
          </div>

          <h2>
            From a simple description to a structured floor plan
          </h2>

          <p>
            You do not need to manually draw rooms or enter complex
            geometric parameters. Simply describe the house you want.
            Our AI pipeline interprets the requirement, creates the
            room layout, refines the geometry and validates important
            room connections before generating the final plan.
          </p>
        </section>

        {/* HOW IT WORKS */}

        <section className="how-section">
          <div className="section-heading-center">
            <span>USER GUIDE</span>
            <h2>How to Generate Your House Plan</h2>
            <p>
              Follow four simple steps to create your AI-generated
              residential floor plan.
            </p>
          </div>

          <div className="how-grid">
            <div className="how-card">
              <div className="how-number">01</div>

              <div className="how-icon">✎</div>

              <h3>Describe Your House</h3>

              <p>
                Enter the plot size, BHK type, rooms, parking,
                balcony and special room relationships using
                normal language.
              </p>
            </div>

            <div className="how-card">
              <div className="how-number">02</div>

              <div className="how-icon">AI</div>

              <h3>AI Understands Your Needs</h3>

              <p>
                Gemini converts your description into a structured
                architectural specification containing the rooms
                and relationships you requested.
              </p>
            </div>

            <div className="how-card">
              <div className="how-number">03</div>

              <div className="how-icon">⌂</div>

              <h3>Layout & Validation</h3>

              <p>
                Our HouseTune-based geometry model refines the
                layout while architectural modules validate room
                connectivity, entrances and access relationships.
              </p>
            </div>

            <div className="how-card">
              <div className="how-number">04</div>

              <div className="how-icon">✓</div>

              <h3>Get Your House Plan</h3>

              <p>
                View your generated floor plan and continue to the
                detailed view to inspect the rooms and architectural
                information.
              </p>
            </div>
          </div>

          <div className="guide-action">
            <button
              className="secondary-generate-btn"
              onClick={() => navigate("/generate")}
            >
              Start Designing Your House →
            </button>
          </div>
        </section>
      </main>

      <footer className="footer">
        <strong>HousePlan AI</strong>
        <p>
          AI-Powered Residential Floor Plan Generation
        </p>
      </footer>
    </div>
  );
}

export default HomePage;