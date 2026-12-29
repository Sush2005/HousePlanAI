
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import Navbar from "../components/Navbar";
import "./VastuAnalysisPage.css";


const API_BASE_URL = "http://127.0.0.1:8000";

const ROOM_NAMES = {
  LivingRoom: "Living Room",
  MasterRoom: "Master Bedroom",
  CommonRoom: "Common Bedroom",
  Kitchen: "Kitchen",
  Bathroom: "Bathroom",
  DiningRoom: "Dining Room",
  PoojaRoom: "Pooja Room",
  Storage: "Storage",
  Garden: "Garden",
  Parking: "Parking",
};

const DIRECTIONS = {
  N: "North",
  NE: "North-East",
  E: "East",
  SE: "South-East",
  S: "South",
  SW: "South-West",
  W: "West",
  NW: "North-West",
  C: "Centre",
};

function formatLabel(value) {
  if (!value) return "Not available";

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatScore(value) {
  return typeof value === "number" &&
    Number.isFinite(value)
    ? value.toFixed(2)
    : "N/A";
}

function scoreClass(score) {
  if (typeof score !== "number") return "unknown";
  if (score >= 90) return "excellent";
  if (score >= 75) return "good";
  if (score >= 50) return "partial";
  return "low";
}

function resolveUrl(path) {
  if (!path) return "";

  return new URL(path, API_BASE_URL).href;
}

function directionName(direction) {
  return DIRECTIONS[direction] || direction || "Not available";
}

function VastuAnalysisPage({
  generatedImage,
  planDetails,
}) {
  const navigate = useNavigate();

  const [showGrid, setShowGrid] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  const [imageError, setImageError] = useState(false);

  const vastu = planDetails?.vastu;

  if (!vastu?.available) {
    return (
      <div className="app">
        <Navbar />

        <main className="empty-details-page">

          <div className="empty-details-card">

            <div className="empty-icon">⌂</div>

            <h1>No Vastu analysis available</h1>

            <p>
              Generate a house plan with Vastu-based
              planning enabled to view this analysis.
            </p>

            <button
              onClick={() => navigate("/generate")}
            >
              Back to Generator →
            </button>

          </div>

        </main>
      </div>
    );
  }

  const summary = vastu.summary || {};

  const rooms = vastu.room_evaluations || [];

  const suggestions =
    vastu.improvement_suggestions || [];

  const score = vastu.overall_score;

  const imageUrl = showOriginal
    ? generatedImage
    : resolveUrl(
        showGrid
          ? vastu.grid_image_url
          : vastu.image_url
      );

  return (
    <div className="app">

      <Navbar />

      <main className="va-page">

        {/* PAGE INTRODUCTION */}

        <div className="page-intro">

          <span>TRADITIONAL INDIAN HOUSE PLANNING</span>

          <h1>Vastu Analysis</h1>

          <p>
            Understand how your generated house plan
            aligns with selected traditional Vastu
            directional guidelines.
          </p>

        </div>

        <button
          className="va-back-button"
          onClick={() => navigate("/plan-details")}
        >
          ← Back to House Plan Details
        </button>

        {/* OVERVIEW */}

        <section className="va-overview">

          <div className="va-card va-score-card">

            <span className="va-eyebrow">
              OVERALL COMPATIBILITY
            </span>

            <div className="va-score-number">
              {formatScore(score)}
              <small> / 100</small>
            </div>

            <div className="va-progress">

              <div
                className={`va-progress-fill ${scoreClass(score)}`}
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(0, Number(score) || 0)
                  )}%`,
                }}
              />

            </div>

            <span className={`va-status ${scoreClass(score)}`}>
              {formatLabel(summary.compliance_level)}
            </span>

          </div>

          <div className="va-card">

            <span className="va-eyebrow">
              PLOT ORIENTATION
            </span>

            <h2>
              {formatLabel(vastu.plot_facing)} Facing
            </h2>

            <p>
              Mode: {formatLabel(vastu.preferences?.mode)}
            </p>

          </div>

          <div className="va-card">

            <span className="va-eyebrow">
              ROOMS EVALUATED
            </span>

            <h2>
              {summary.evaluated_rooms ?? rooms.length}
              {" / "}
              {summary.total_rooms ?? rooms.length}
            </h2>

            <p>Room-wise directional evaluation</p>

          </div>

          <div className="va-card">

            <span className="va-eyebrow">
              IMPROVEMENT OPPORTUNITIES
            </span>

            <h2>
              {summary.rooms_needing_improvement ?? "N/A"}
            </h2>

            <p>Rooms flagged for review</p>

          </div>

        </section>

        {/* FLOOR PLAN VISUALIZATION */}

        <section className="va-card va-visualization">

          <div className="va-section-heading">

            <div>

              <span className="va-eyebrow">
                FLOOR PLAN VISUALIZATION
              </span>

              <h2>Explore Your Layout</h2>

            </div>

            <div className="va-view-tabs">

              <button
                className={showOriginal ? "active" : ""}
                onClick={() => {
                  setShowOriginal(true);
                  setImageError(false);
                }}
              >
                Architectural Plan
              </button>

              <button
                className={!showOriginal ? "active" : ""}
                onClick={() => {
                  setShowOriginal(false);
                  setImageError(false);
                }}
              >
                Vastu Analysis
              </button>

            </div>

          </div>

          {!showOriginal && (

            <label className="va-grid-toggle">

              <input
                type="checkbox"
                checked={showGrid}
                onChange={(event) => {
                  setShowGrid(event.target.checked);
                  setImageError(false);
                }}
              />

              Show directional grid

            </label>

          )}

          <div className="va-image-container">

            {imageError || !imageUrl ? (

              <div className="va-image-error" role="alert">
                This visualization is unavailable.
                If the backend was restarted, generate
                a fresh house plan.
              </div>

            ) : (

              <img
                key={imageUrl}
                src={imageUrl}
                alt={
                  showOriginal
                    ? "Original architectural floor plan"
                    : showGrid
                    ? "Vastu floor plan with directional grid"
                    : "Clean Vastu compatibility floor plan"
                }
                onError={() => setImageError(true)}
              />

            )}

          </div>

          {!showOriginal && (

            <div className="va-legend">

              <span>
                <i className="excellent" />
                Excellent: 90–100
              </span>

              <span>
                <i className="good" />
                Good: 75–89.99
              </span>

              <span>
                <i className="partial" />
                Partial: 50–74.99
              </span>

              <span>
                <i className="low" />
                Low: Below 50
              </span>

            </div>

          )}

        </section>

        {/* ROOM-WISE EVALUATION */}

        <section className="va-room-section">

          <div className="va-section-heading">

            <div>

              <span className="va-eyebrow">
                DIRECTIONAL COMPATIBILITY
              </span>

              <h2>Room-wise Vastu Analysis</h2>

              <p>
                Each room is evaluated using its
                area coverage across directional zones.
              </p>

            </div>

          </div>

          <div className="va-room-grid">

            {rooms.map((room) => (

              <article
                className="va-card va-room-card"
                key={room.room_id}
              >

                <div className="va-room-heading">

                  <div>

                    <h3>
                      {ROOM_NAMES[room.room_type] ||
                        formatLabel(room.room_type)}
                    </h3>

                    <small>{room.room_id}</small>

                  </div>

                  <strong
                    className={`va-status ${scoreClass(room.score)}`}
                  >
                    {formatScore(room.score)}
                    {" / 100"}
                  </strong>

                </div>

                {room.applicable === false ? (

                  <p>No applicable Vastu rule.</p>

                ) : (

                  <>

                    <div className="va-room-information">

                      <div>
                        <span>Centre Direction</span>
                        <strong>
                          {directionName(room.center_direction)}
                        </strong>
                      </div>

                      <div>
                        <span>Dominant Direction</span>
                        <strong>
                          {directionName(room.dominant_direction)}
                        </strong>
                      </div>

                      <div>
                        <span>Preferred Directions</span>
                        <strong>
                          {(room.preferred_directions || [])
                            .map(directionName)
                            .join(", ") || "None"}
                        </strong>
                      </div>

                      <div>
                        <span>Compatibility</span>
                        <strong>
                          {formatLabel(room.compliance_level)}
                        </strong>
                      </div>

                    </div>

                    <p className="va-explanation">
                      {room.explanation}
                    </p>

                    {room.needs_improvement && (

                      <div className="va-room-suggestions">

                        <strong>Suggested Improvements</strong>

                        <ul>

                          {(room.suggestions || []).map(
                            (suggestion, index) => (
                              <li key={index}>
                                {suggestion}
                              </li>
                            )
                          )}

                        </ul>

                      </div>

                    )}

                  </>

                )}

              </article>

            ))}

          </div>

        </section>

        {/* PRIORITIZED IMPROVEMENTS */}

        <section className="va-card va-improvements">

          <span className="va-eyebrow">
            PLANNING RECOMMENDATIONS
          </span>

          <h2>Priority Improvements</h2>

          {suggestions.length === 0 ? (

            <p>
              No additional directional improvements
              were flagged by the selected rules.
            </p>

          ) : (

            suggestions.map((item, index) => (

              <div
                className="va-improvement-item"
                key={item.room_id}
              >

                <div className="va-priority-number">
                  {String(index + 1).padStart(2, "0")}
                </div>

                <div>

                  <h3>
                    {ROOM_NAMES[item.room_type] ||
                      formatLabel(item.room_type)}
                  </h3>

                  <p>
                    Current dominant direction:{" "}
                    {directionName(item.current_direction)}
                  </p>

                  <p>
                    Preferred:{" "}
                    {(item.preferred_directions || [])
                      .map(directionName)
                      .join(", ")}
                  </p>

                  <ul>

                    {(item.suggestions || []).map(
                      (suggestion, suggestionIndex) => (
                        <li key={suggestionIndex}>
                          {suggestion}
                        </li>
                      )
                    )}

                  </ul>

                </div>

              </div>

            ))

          )}

          <p className="va-advisory">
            Any suggested room relocation requires
            architectural revalidation before it can
            be incorporated into the plan.
          </p>

        </section>

        
{/* REPORT ACTIONS */}

<section className="va-card va-report-actions">

  <div>
    <h2>Vastu Evaluation Report</h2>

    <p>
      View your personalized Vastu compatibility
      report, room-wise findings and recommended
      improvements.
    </p>

    <p>
      You can also print or save the report as a PDF.
    </p>
  </div>

  <div className="vr-action-buttons">

    <button
      className="va-primary-button"
      onClick={() => navigate("/vastu-report")}
    >
      View Full Report →
    </button>

  </div>

</section>


        {/* ADVISORY INFORMATION */}

        <section className="va-disclaimer">

          <h3>About This Evaluation</h3>

          <p>
            The compatibility score represents alignment
            with the selected traditional Vastu rules.
            It is not a measure of structural safety,
            scientific accuracy or construction readiness.
          </p>

          <p>
            Entrance-specific Vastu and detailed central
            space evaluation are not included in the
            current rule set.
          </p>

          {(vastu.warnings || []).length > 0 && (

            <ul>

              {vastu.warnings.map((warning, index) => (

                <li key={index}>{warning}</li>

              ))}

            </ul>

          )}

          <p>
            Consult qualified architectural and structural
            professionals before construction.
          </p>

        </section>

      </main>

    </div>
  );
}

export default VastuAnalysisPage;
