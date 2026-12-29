
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import Navbar from "../components/Navbar";
import "./VastuReportPage.css";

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

// =========================================
// FORMATTING HELPERS
// =========================================

function formatLabel(value) {
  if (!value) return "Not available";

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function roomName(room) {
  return ROOM_NAMES[room.room_type] ||
    formatLabel(room.room_type);
}

function directionName(direction) {
  return DIRECTIONS[direction] ||
    direction ||
    "Not available";
}

function formatDirections(directions) {
  return (directions || [])
    .map(directionName)
    .join(", ") || "None specified";
}

function formatScore(score) {
  return typeof score === "number" &&
    Number.isFinite(score)
    ? score.toFixed(2)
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

function getOverallDescription(score) {
  if (typeof score !== "number") {
    return "An overall compatibility score is unavailable.";
  }

  if (score >= 90) {
    return "The generated layout demonstrates excellent alignment with the selected traditional Vastu directional guidelines.";
  }

  if (score >= 75) {
    return "The generated layout demonstrates good alignment with the selected traditional Vastu directional guidelines, with some opportunities for improvement.";
  }

  if (score >= 50) {
    return "The generated layout demonstrates partial alignment with the selected traditional Vastu directional guidelines. Some room placements could be reviewed for improved compatibility.";
  }

  return "The generated layout has limited alignment with the selected traditional Vastu directional guidelines. Several room placements may require review if Vastu compatibility is a priority.";
}

// =========================================
// REPORT IMAGE COMPONENT
// =========================================

function ReportImage({ src, alt }) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div className="vr-image-placeholder">
        Visualization is currently unavailable.
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setFailed(true)}
    />
  );
}

// =========================================
// MAIN REPORT COMPONENT
// =========================================

function VastuReportPage({
  generatedImage,
  planDetails,
  userPrompt,
}) {
  const navigate = useNavigate();

  const vastu = planDetails?.vastu;

  // ---------------------------------------
  // NO REPORT AVAILABLE
  // ---------------------------------------

  if (!vastu?.available) {
    return (
      <div className="app">
        <Navbar />

        <main className="vr-empty">

          <h1>No Vastu Report Available</h1>

          <p>
            Generate a house plan with Vastu-based
            planning enabled to access this report.
          </p>

          <button
            className="vr-primary-button"
            onClick={() => navigate("/generate")}
          >
            Back to Generator →
          </button>

        </main>
      </div>
    );
  }

  // ---------------------------------------
  // EXTRACT EXISTING EVALUATION DATA
  // ---------------------------------------

  const summary = vastu.summary || {};

  const rooms = vastu.room_evaluations || [];

  const suggestions =
    vastu.improvement_suggestions || [];

  const score = vastu.overall_score;

  const areaSummary =
    planDetails?.area_summary || {};

  const positiveRooms = rooms.filter(
    (room) =>
      room.applicable !== false &&
      typeof room.score === "number" &&
      room.score >= 75
  );

  const evaluatedRooms = rooms.filter(
    (room) =>
      room.applicable !== false &&
      typeof room.score === "number"
  );

  const sortedRooms = [...evaluatedRooms].sort(
    (a, b) => b.score - a.score
  );

  const highestRoom = sortedRooms[0];

  const lowestRoom =
    sortedRooms[sortedRooms.length - 1];

  const reportDate = new Date().toLocaleDateString(
    "en-IN",
    {
      day: "numeric",
      month: "long",
      year: "numeric",
    }
  );

  // ---------------------------------------
  // PRINT / SAVE AS PDF
  // ---------------------------------------

  const handlePrint = async () => {

    // Wait for report images before printing.

    const images = Array.from(
      document.querySelectorAll(".vr-document img")
    );

    await Promise.allSettled(
      images.map((image) => image.decode())
    );

    if (document.fonts?.ready) {
      await document.fonts.ready;
    }

    window.print();
  };

  return (
    <div className="app vr-app">

      <div className="vr-navigation">
        <Navbar />
      </div>

      <main className="vr-page">

        {/* SCREEN-ONLY TOOLBAR */}

        <div className="vr-toolbar">

          <button
            className="vr-secondary-button"
            onClick={() => navigate("/vastu-analysis")}
          >
            ← Back to Vastu Analysis
          </button>

          <div className="vr-action-buttons">

            {vastu.report_url && (
              <a
                className="vr-secondary-button"
                href={resolveUrl(vastu.report_url)}
                target="_blank"
                rel="noopener noreferrer"
              >
                Technical JSON ↗
              </a>
            )}

            <button
              className="vr-primary-button"
              onClick={handlePrint}
            >
              Print / Save as PDF
            </button>

          </div>

        </div>

        {/* PRINTABLE DOCUMENT */}

        <article className="vr-document">

          {/* REPORT HEADER */}

          <header className="vr-header">

            <span className="vr-brand">
              HOUSEPLAN AI
            </span>

            <div className="vr-header-line" />

            <h1>Vastu Evaluation Report</h1>

            <p>
              Personalized Residential Directional Analysis
            </p>

            <div className="vr-header-meta">

              <span>
                Report viewed: {reportDate}
              </span>

              <span>
                {formatLabel(vastu.preferences?.mode)}
                {" "}Vastu Planning
              </span>

            </div>

          </header>

          {/* 1. PROJECT INFORMATION */}

          <section className="vr-section">

            <h2>01. Project Information</h2>

            <div className="vr-info-grid">

              <div className="vr-info-item">
                <span>House Type</span>
                <strong>
                  {planDetails?.house_type || "Residential"}
                </strong>
              </div>

              <div className="vr-info-item">
                <span>Plot Dimensions</span>
                <strong>
                  {planDetails?.plot_size || "Not available"}
                </strong>
              </div>

              <div className="vr-info-item">
                <span>Plot Facing</span>
                <strong>
                  {formatLabel(vastu.plot_facing)}
                </strong>
              </div>

              <div className="vr-info-item">
                <span>Vastu Planning Mode</span>
                <strong>
                  {formatLabel(vastu.preferences?.mode)}
                </strong>
              </div>

              <div className="vr-info-item">
                <span>Total Plot Area</span>
                <strong>
                  {areaSummary.plot_area_sqft != null
                    ? `${areaSummary.plot_area_sqft} sq. ft.`
                    : "Not available"}
                </strong>
              </div>

              <div className="vr-info-item">
                <span>Building Footprint</span>
                <strong>
                  {areaSummary.building_footprint_area_sqft != null
                    ? `${areaSummary.building_footprint_area_sqft} sq. ft.`
                    : "Not available"}
                </strong>
              </div>

            </div>

            {userPrompt && (
              <div className="vr-requirements">

                <h3>Original House Requirements</h3>

                <p>{userPrompt}</p>

              </div>
            )}

          </section>

          {/* 2. EXECUTIVE SUMMARY */}

          <section className="vr-section">

            <h2>02. Executive Summary</h2>

            <div className="vr-score-panel">

              <div className="vr-score-main">

                <span>OVERALL VASTU COMPATIBILITY</span>

                <div className="vr-score-value">

                  {formatScore(score)}

                  <small> / 100</small>

                </div>

                <div className="vr-progress">

                  <div
                    className={`vr-progress-fill ${scoreClass(score)}`}
                    style={{
                      width: `${Math.max(
                        0,
                        Math.min(100, Number(score) || 0)
                      )}%`,
                    }}
                  />

                </div>

                <span
                  className={`vr-status ${scoreClass(score)}`}
                >
                  {formatLabel(summary.compliance_level)}
                </span>

              </div>

              <div className="vr-score-description">

                <p>
                  {getOverallDescription(score)}
                </p>

                <p>
                  This score reflects compatibility
                  with the selected rule-based Vastu
                  knowledge base.
                </p>

              </div>

            </div>

            <div className="vr-stat-grid">

              <div>
                <strong>
                  {summary.total_rooms ?? rooms.length}
                </strong>
                <span>Total Rooms</span>
              </div>

              <div>
                <strong>
                  {summary.evaluated_rooms ??
                    evaluatedRooms.length}
                </strong>
                <span>Rooms Evaluated</span>
              </div>

              <div>
                <strong>
                  {summary.rooms_needing_improvement ?? "N/A"}
                </strong>
                <span>Rooms Flagged for Review</span>
              </div>

            </div>

            {highestRoom && lowestRoom && (
              <div className="vr-key-findings">

                <p>
                  <strong>Highest compatibility: </strong>
                  {roomName(highestRoom)}
                  {" "}({highestRoom.room_id}) —{" "}
                  {formatScore(highestRoom.score)}/100.
                </p>

                <p>
                  <strong>Lowest compatibility: </strong>
                  {roomName(lowestRoom)}
                  {" "}({lowestRoom.room_id}) —{" "}
                  {formatScore(lowestRoom.score)}/100.
                </p>

              </div>
            )}

          </section>

          {/* 3. ARCHITECTURAL FLOOR PLAN */}

          <section className="vr-section vr-image-section">

            <h2>03. Architectural Floor Plan</h2>

            <p>
              The original generated architectural
              layout, including the room arrangement
              and architectural details.
            </p>

            <figure className="vr-figure">

              <ReportImage
                key={generatedImage}
                src={generatedImage}
                alt="Original architectural floor plan"
              />

              <figcaption>
                Figure 1. Generated architectural floor plan.
              </figcaption>

            </figure>

          </section>

          {/* 4. VASTU VISUALIZATION */}

          <section className="vr-section vr-image-section">

            <h2>04. Vastu Compatibility Visualization</h2>

            <p>
              Rooms are colour-coded according to their
              compatibility with the selected traditional
              directional guidelines.
            </p>

            <figure className="vr-figure">

              <ReportImage
                key={vastu.image_url}
                src={resolveUrl(vastu.image_url)}
                alt="Clean Vastu compatibility visualization"
              />

              <figcaption>
                Figure 2. Vastu compatibility analysis.
              </figcaption>

            </figure>

            <div className="vr-legend">

              <span>
                <i className="excellent" />
                Excellent: 90–100
              </span>

              <span>
                <i className="good" />
                Good: 75 to below 90
              </span>

              <span>
                <i className="partial" />
                Partial: 50 to below 75
              </span>

              <span>
                <i className="low" />
                Low: Below 50
              </span>

            </div>

          </section>

          {/* 5. ROOM-WISE EVALUATION */}

          <section className="vr-section">

            <h2>05. Room-wise Compatibility Summary</h2>

            <p>
              The following table compares the current
              directional placement of each room with
              its preferred Vastu directions.
            </p>

            <div className="vr-table-wrapper">

              <table className="vr-table">

                <thead>
                  <tr>
                    <th>Room</th>
                    <th>Centre Direction</th>
                    <th>Dominant Direction</th>
                    <th>Preferred Directions</th>
                    <th>Score / 100</th>
                    <th>Compatibility</th>
                  </tr>
                </thead>

                <tbody>

                  {rooms.map((room) => (

                    <tr key={room.room_id}>

                      <td>
                        <strong>{roomName(room)}</strong>

                        <small>{room.room_id}</small>
                      </td>

                      <td>
                        {directionName(room.center_direction)}
                      </td>

                      <td>
                        {directionName(room.dominant_direction)}
                      </td>

                      <td>
                        {formatDirections(
                          room.preferred_directions
                        )}
                      </td>

                      <td>
                        <strong>
                          {formatScore(room.score)}
                        </strong>
                      </td>

                      <td>
                        <span
                          className={`vr-status ${scoreClass(room.score)}`}
                        >
                          {formatLabel(room.compliance_level)}
                        </span>
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          </section>

          {/* 6. POSITIVE FINDINGS */}

          <section className="vr-section">

            <h2>06. Positive Findings</h2>

            {positiveRooms.length === 0 ? (

              <p>
                No rooms achieved the good or excellent
                compatibility threshold under the current
                evaluation rules.
              </p>

            ) : (

              positiveRooms.map((room) => (

                <div
                  className="vr-positive-finding"
                  key={room.room_id}
                >

                  <div className="vr-finding-heading">

                    <h3>
                      {roomName(room)}
                      {" "}({room.room_id})
                    </h3>

                    <strong>
                      {formatScore(room.score)}/100
                    </strong>

                  </div>

                  <p>
                    Dominant direction:{" "}
                    {directionName(room.dominant_direction)}.
                  </p>

                  <p>
                    {room.explanation}
                  </p>

                </div>

              ))

            )}

          </section>

          {/* 7. DETAILED ROOM ANALYSIS */}

          <section className="vr-section">

            <h2>07. Detailed Room Analysis</h2>

            {rooms.map((room, index) => (

              <div
                className="vr-room-detail"
                key={room.room_id}
              >

                <div className="vr-finding-heading">

                  <h3>
                    {index + 1}. {roomName(room)}
                  </h3>

                  <span
                    className={`vr-status ${scoreClass(room.score)}`}
                  >
                    {formatScore(room.score)}/100
                  </span>

                </div>

                <small className="vr-room-id">
                  {room.room_id}
                </small>

                {room.applicable === false ? (

                  <p>
                    No applicable directional rule is
                    available for this room.
                  </p>

                ) : (

                  <>

                    <div className="vr-room-info">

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
                          {formatDirections(
                            room.preferred_directions
                          )}
                        </strong>
                      </div>

                      <div>
                        <span>Alternative Directions</span>
                        <strong>
                          {formatDirections(
                            room.alternative_directions
                          )}
                        </strong>
                      </div>

                    </div>

                    <p>{room.explanation}</p>

                    {room.needs_improvement &&
                      (room.suggestions || []).length > 0 && (

                        <div className="vr-room-advice">

                          <strong>Recommended Review</strong>

                          <ul>

                            {room.suggestions.map(
                              (suggestion, suggestionIndex) => (
                                <li key={suggestionIndex}>
                                  {suggestion}
                                </li>
                              )
                            )}

                          </ul>

                        </div>

                      )}

                  </>

                )}

              </div>

            ))}

          </section>

          {/* 8. PRIORITY IMPROVEMENTS */}

          <section className="vr-section">

            <h2>08. Recommended Improvements</h2>

            <p>
              The following recommendations are prioritized
              by the existing Vastu evaluation engine.
            </p>

            {suggestions.length === 0 ? (

              <p>
                No additional directional improvements
                were flagged by the current rule set.
              </p>

            ) : (

              suggestions.map((item, index) => (

                <div
                  className="vr-recommendation"
                  key={item.room_id}
                >

                  <div className="vr-priority">
                    {String(index + 1).padStart(2, "0")}
                  </div>

                  <div>

                    <h3>
                      {roomName(item)}
                      {" "}({item.room_id})
                    </h3>

                    <p>
                      <strong>Current direction: </strong>
                      {directionName(item.current_direction)}
                    </p>

                    <p>
                      <strong>Preferred directions: </strong>
                      {formatDirections(
                        item.preferred_directions
                      )}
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

            <div className="vr-note">

              Any suggested room relocation must be
              evaluated again for geometry, accessibility,
              privacy and architectural constraints.

            </div>

          </section>

          {/* 9. EVALUATION METHODOLOGY */}

          <section className="vr-section">

            <h2>09. Evaluation Methodology</h2>

            <p>
              HousePlan AI evaluates the generated floor
              plan using a rule-based traditional Vastu
              knowledge base and directional zoning.
            </p>

            <ol className="vr-methodology">

              <li>
                The user-selected plot orientation
                establishes the compass directions.
              </li>

              <li>
                The reference area is divided into
                nine directional zones.
              </li>

              <li>
                Indoor rooms are evaluated relative to
                the building footprint. Outdoor spaces
                are evaluated relative to the plot.
              </li>

              <li>
                Each room's area coverage across the
                directional zones is calculated.
              </li>

              <li>
                Compatibility factors are assigned
                according to the applicable room rule.
              </li>

              <li>
                Room scores are combined using
                predefined importance weights.
              </li>

            </ol>

            <table className="vr-table vr-method-table">

              <thead>
                <tr>
                  <th>Directional Classification</th>
                  <th>Compatibility Factor</th>
                </tr>
              </thead>

              <tbody>
                <tr>
                  <td>Preferred</td>
                  <td>1.0</td>
                </tr>
                <tr>
                  <td>Alternative</td>
                  <td>0.7</td>
                </tr>
                <tr>
                  <td>Neutral</td>
                  <td>0.4</td>
                </tr>
                <tr>
                  <td>Discouraged</td>
                  <td>0.0</td>
                </tr>
              </tbody>

            </table>

            <p className="vr-small-text">
              These factors are predefined heuristic
              values used by the HousePlan AI rule engine.
              They are not scientifically established
              measurements.
            </p>

          </section>

          {/* 10. LIMITATIONS */}

          <section className="vr-section">

            <h2>10. Limitations and Advisory Information</h2>

            <div className="vr-disclaimer">

              <p>
                Vastu Shastra is a traditional Indian
                planning system. This report measures
                compatibility with selected directional
                guidelines and does not establish
                scientific accuracy or building safety.
              </p>

              <ul>

                <li>
                  The report is not an engineering
                  or structural safety certification.
                </li>

                <li>
                  Entrance-specific Vastu and detailed
                  central-space evaluation are not
                  included in the current rule set.
                </li>

                <li>
                  Traditional interpretations may vary
                  between practitioners.
                </li>

                <li>
                  Suggested changes are advisory and
                  have not been independently verified
                  as feasible modifications.
                </li>

                <li>
                  Consult qualified architectural and
                  structural professionals before
                  construction.
                </li>

              </ul>

              {(vastu.warnings || []).length > 0 && (

                <>

                  <h3>Evaluation Notes</h3>

                  <ul>

                    {vastu.warnings.map(
                      (warning, index) => (
                        <li key={index}>{warning}</li>
                      )
                    )}

                  </ul>

                </>

              )}

            </div>

          </section>

          {/* REPORT FOOTER */}

          <footer className="vr-footer">

            <strong>HOUSEPLAN AI</strong>

            <p>
              AI-Assisted Residential Planning
            </p>

            <small>
              Automatically prepared from the generated
              floor plan and existing Vastu evaluation.
            </small>

            <small>
              Advisory report — Not a construction approval.
            </small>

          </footer>

        </article>

      </main>

    </div>
  );
}

export default VastuReportPage;
