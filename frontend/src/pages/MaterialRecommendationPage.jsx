
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import Navbar from "../components/Navbar";
import "./MaterialRecommendationPage.css";

const API_BASE_URL = "http://127.0.0.1:8000";

const INITIAL_PREFERENCES = {
  location: "",
  budget: "standard",
  climate: "unknown",
  style: "modern",
  maintenance: "low",
  eco_friendly: false,
};

const CATEGORY_LABELS = {
  wall: "Wall Material",
  flooring: "Flooring",
  roofing: "Roofing",
  door: "Door Material",
  window: "Window Material",
  wall_finish: "Wall Finish",
  waterproofing: "Waterproofing",
  countertop: "Countertop",
  outdoor_surface: "Outdoor Surface",
};

const ROOM_LABELS = {
  Building: "Building",
  LivingRoom: "Living Room",
  MasterRoom: "Master Bedroom",
  CommonRoom: "Bedroom",
  Kitchen: "Kitchen",
  Bathroom: "Bathroom",
  DiningRoom: "Dining Room",
  PoojaRoom: "Pooja Room",
  Storage: "Storage",
  Garden: "Garden",
  Parking: "Parking",
};

function formatLabel(value) {
  if (!value) return "Not specified";

  return String(value)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase()
    );
}

function MaterialList({ title, items }) {
  if (!Array.isArray(items) || !items.length) {
    return null;
  }

  return (
    <div className="mr-material-list">
      <h4>{title}</h4>

      <ul>
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function MaterialCard({ recommendation }) {
  const material =
    recommendation.primary_recommendation;

  const context = recommendation.context || {};

  const alternatives =
    recommendation.alternatives || [];

  const category =
    CATEGORY_LABELS[recommendation.category] ||
    formatLabel(recommendation.category);

  if (!material) {
    return (
      <article className="mr-result-card mr-unresolved">
        <span className="mr-category">{category}</span>

        <h3>No compatible material found</h3>

        <p>
          The current material catalogue does not contain
          a suitable option for the selected preferences.
        </p>

        <MaterialList
          title="Notes"
          items={recommendation.warnings}
        />
      </article>
    );
  }

  const score = Number(material.score);

  const hasScore =
    material.score != null &&
    Number.isFinite(score);

  return (
    <article className="mr-result-card">

      <div className="mr-result-top">
        <span className="mr-category">
          {category}
        </span>

        <span className="mr-primary-label">
          Primary recommendation
        </span>
      </div>

      <h3>{material.name}</h3>

      {context.door_id && (
        <p className="mr-context">
          {formatLabel(context.door_id)}
          {" · "}
          {formatLabel(context.room_a)}
          {" ↔ "}
          {formatLabel(context.room_b)}
        </p>
      )}

      {context.width_inches != null && (
        <p className="mr-context">
          Opening width: {context.width_inches} inches
        </p>
      )}

      <p className="mr-description">
        {material.description}
      </p>

      {hasScore && (
        <div className="mr-score-section">
          <div className="mr-score-heading">
            <span>Preference compatibility</span>
            <strong>{score.toFixed(1)}/100</strong>
          </div>

          <div
            className="mr-progress-track"
            role="progressbar"
            aria-label="Preference compatibility score"
            aria-valuenow={Math.max(0, Math.min(100, score))}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div
              className="mr-progress-fill"
              style={{
                width: `${Math.max(
                  0,
                  Math.min(100, score)
                )}%`,
              }}
            />
          </div>
        </div>
      )}

      <div className="mr-material-properties">

        <div>
          <span>Catalogue durability</span>
          <strong>
            {material.durability ?? "—"}/5
          </strong>
        </div>

        <div>
          <span>Maintenance</span>
          <strong>
            {formatLabel(material.maintenance)}
          </strong>
        </div>

        <div>
          <span>Eco-friendly candidate</span>
          <strong>
            {material.eco_friendly
              ? "Yes"
              : "Not flagged"}
          </strong>
        </div>

      </div>

      <div className="mr-explanation">

        <h4>Why this material?</h4>

        <p>
          {material.rag_explanation ||
            material.explanation ||
            (material.recommendation_reasons || [])
              .join(" ")}
        </p>

        <span>
          {material.rag_explanation
            ? "AI-generated explanation"
            : "Rule-based explanation"}
        </span>

      </div>

      <MaterialList
        title="Advantages"
        items={material.advantages}
      />

      <div className="mr-limitations">
        <MaterialList
          title="Limitations and precautions"
          items={material.limitations}
        />
      </div>

      {context.note && (
        <p className="mr-context">
          {context.note}
        </p>
      )}

      <details className="mr-alternatives">

        <summary>
          Alternative materials ({alternatives.length})
        </summary>

        {alternatives.length ? (
          alternatives.map((alternative) => (
            <div
              className="mr-alternative-card"
              key={alternative.material_id}
            >

              <div className="mr-alternative-heading">
                <strong>{alternative.name}</strong>

                {alternative.score != null && (
                  <span>{alternative.score}/100</span>
                )}
              </div>

              <p>{alternative.description}</p>

              <MaterialList
                title="Advantages"
                items={alternative.advantages}
              />

              <MaterialList
                title="Limitations"
                items={alternative.limitations}
              />

            </div>
          ))
        ) : (
          <p>
            No additional compatible alternative is
            available in the current catalogue.
          </p>
        )}

      </details>

    </article>
  );
}

function groupRoomRecommendations(recommendations) {
  const groups = {};

  recommendations.forEach((recommendation) => {
    const context = recommendation.context || {};

    const roomId =
      context.room_id ||
      recommendation.room_type;

    if (!groups[roomId]) {
      groups[roomId] = {
        roomId,
        roomType: recommendation.room_type,
        context,
        recommendations: [],
      };
    }

    groups[roomId].recommendations.push(
      recommendation
    );
  });

  return Object.values(groups);
}

function MaterialRecommendationPage({
  generatedImage,
  planDetails,
}) {
  const navigate = useNavigate();

  const [preferences, setPreferences] =
    useState(INITIAL_PREFERENCES);

  const [loading, setLoading] =
    useState(false);

  const [error, setError] =
    useState("");

  const [report, setReport] =
    useState(null);

  const [activeTab, setActiveTab] =
    useState("building");

  const [forceOffline, setForceOffline] =
    useState(false);

  const planId = planDetails?.plan_id;

  function updatePreference(name, value) {
    setPreferences((previous) => ({
      ...previous,
      [name]: value,
    }));

    setError("");
  }

  async function handleRecommend(event) {
    event.preventDefault();

    if (loading) return;

    if (!planId) {
      setError("Please generate a house plan first.");
      return;
    }

    const cleanLocation =
      preferences.location.trim();

    if (cleanLocation.length < 2) {
      setError("Please enter a valid location.");
      return;
    }

    setLoading(true);
    setError("");
    setReport(null);

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/recommend-materials`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            plan_id: planId,

            preferences: {
              ...preferences,
              location: cleanLocation,
            },

            enable_gemini: false,

            force_offline: forceOffline,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        let message = data.detail;

        if (Array.isArray(message)) {
          message = message
            .map((item) => {
              const field = (item.loc || [])
                .slice(1)
                .join(".");

              return `${field}: ${item.msg}`;
            })
            .join("; ");
        }

        throw new Error(
          typeof message === "string"
            ? message
            : "Material recommendation failed."
        );
      }

      const validStatuses = [
        "success",
        "partial_success",
        "no_compatible_materials",
      ];

      if (!validStatuses.includes(data.status)) {
        throw new Error(
          data.message ||
          "Unexpected recommendation response."
        );
      }

      setReport(data);
      setActiveTab("building");

    } catch (err) {
      console.error(err);

      if (err.message === "Failed to fetch") {
        setError(
          "Could not connect to HousePlan AI. " +
          "Make sure FastAPI is running on port 8000."
        );
      } else {
        setError(err.message);
      }

    } finally {
      setLoading(false);
    }
  }

  if (!planId || !generatedImage) {
    return (
      <div className="app">

        <Navbar />

        <main className="empty-details-page">
          <div className="empty-details-card">

            <div className="empty-icon">⌂</div>

            <h1>No generated house plan available</h1>

            <p>
              Generate a house plan before requesting
              personalized material recommendations.
            </p>

            <button
              onClick={() => navigate("/generate")}
            >
              Generate House Plan →
            </button>

          </div>
        </main>

      </div>
    );
  }

  const buildingRecommendations =
    report?.building_recommendations || [];

  const roomRecommendations =
    report?.room_recommendations || [];

  const doorRecommendations =
    report?.door_recommendations || [];

  const unresolvedRequirements =
    report?.unresolved_requirements || [];

  const groupedRooms =
    groupRoomRecommendations(roomRecommendations);

  const summary = report?.summary || {};

  return (
    <div className="app">

      <Navbar />

      <main className="mr-page">

        <button
          className="regenerate-button mr-back-button"
          onClick={() => navigate("/plan-details")}
        >
          ← Back to House Plan Details
        </button>

        <div className="page-intro">

          <span>AI MATERIAL RECOMMENDATION</span>

          <h1>Build with the right materials.</h1>

          <p>
            Discover suitable construction and finishing
            materials personalized to your generated
            house plan and preferences.
          </p>

        </div>

        <section className="mr-workspace">

          {/* GENERATED HOUSE PLAN */}

          <div className="mr-panel">

            <div className="details-card-title">
              <span>01</span>
              <h2>Your Generated House Plan</h2>
            </div>

            <div className="mr-plan-image">
              <img
                src={generatedImage}
                alt="Generated architectural floor plan"
              />
            </div>

            <div className="overview-grid">

              <div className="overview-item">
                <span>House Type</span>
                <strong>
                  {planDetails.house_type || "—"}
                </strong>
              </div>

              <div className="overview-item">
                <span>Plot Size</span>
                <strong>
                  {planDetails.plot_size || "—"}
                </strong>
              </div>

              <div className="overview-item">
                <span>Rooms</span>
                <strong>
                  {planDetails.room_count ??
                    planDetails.rooms?.length ??
                    "—"}
                </strong>
              </div>

              <div className="overview-item">
                <span>Building Area</span>
                <strong>
                  {planDetails.area_summary
                    ?.building_footprint_area_sqft != null
                    ? `${planDetails.area_summary.building_footprint_area_sqft} sq.ft`
                    : "—"}
                </strong>
              </div>

            </div>

            <div className="mr-plan-note">
              Your room types, dimensions, doors and
              window candidates are automatically reused
              from the generated architectural plan.
            </div>

          </div>

          {/* MATERIAL PREFERENCES */}

          <div className="mr-panel">

            <div className="details-card-title">
              <span>02</span>
              <h2>Material Preferences</h2>
            </div>

            <p className="mr-panel-description">
              Customize the recommendations according
              to your construction preferences.
            </p>

            <form onSubmit={handleRecommend}>

              <fieldset
                className="mr-fieldset"
                disabled={loading}
              >

                <div className="mr-form-grid">

                  <label className="mr-field mr-full-width">
                    <span>Construction Location</span>

                    <input
                      type="text"
                      placeholder="Example: Chennai"
                      value={preferences.location}
                      minLength={2}
                      maxLength={100}
                      required
                      onChange={(event) =>
                        updatePreference(
                          "location",
                          event.target.value
                        )
                      }
                    />

                    <small>
                      Enter the location of the proposed
                      house. Local supplier availability
                      is not verified.
                    </small>
                  </label>

                  <label className="mr-field">
                    <span>Budget Preference</span>

                    <select
                      value={preferences.budget}
                      onChange={(event) =>
                        updatePreference(
                          "budget",
                          event.target.value
                        )
                      }
                    >
                      <option value="economy">
                        Economy
                      </option>

                      <option value="standard">
                        Standard
                      </option>

                      <option value="premium">
                        Premium
                      </option>
                    </select>
                  </label>

                  <label className="mr-field">
                    <span>Climate</span>

                    <select
                      value={preferences.climate}
                      onChange={(event) =>
                        updatePreference(
                          "climate",
                          event.target.value
                        )
                      }
                    >
                      <option value="unknown">
                        Not sure
                      </option>

                      <option value="hot_humid">
                        Hot and humid
                      </option>

                      <option value="hot_dry">
                        Hot and dry
                      </option>

                      <option value="moderate">
                        Moderate
                      </option>

                      <option value="cold">
                        Cold
                      </option>

                      <option value="heavy_rainfall">
                        Heavy rainfall
                      </option>
                    </select>
                  </label>

                  <label className="mr-field">
                    <span>Architectural Style</span>

                    <select
                      value={preferences.style}
                      onChange={(event) =>
                        updatePreference(
                          "style",
                          event.target.value
                        )
                      }
                    >
                      <option value="modern">
                        Modern
                      </option>

                      <option value="traditional">
                        Traditional
                      </option>

                      <option value="minimalist">
                        Minimalist
                      </option>

                      <option value="contemporary">
                        Contemporary
                      </option>
                    </select>
                  </label>

                  <label className="mr-field">
                    <span>Maintenance Preference</span>

                    <select
                      value={preferences.maintenance}
                      onChange={(event) =>
                        updatePreference(
                          "maintenance",
                          event.target.value
                        )
                      }
                    >
                      <option value="low">Low</option>

                      <option value="medium">
                        Medium
                      </option>

                      <option value="high">High</option>
                    </select>
                  </label>

                </div>

                <label className="mr-checkbox">

                  <input
                    type="checkbox"
                    checked={preferences.eco_friendly}
                    onChange={(event) =>
                      updatePreference(
                        "eco_friendly",
                        event.target.checked
                      )
                    }
                  />

                  <div>
                    <strong>
                      Prefer eco-friendly materials
                    </strong>

                    <small>
                      Give preference to materials flagged
                      as environmentally favorable in the
                      catalogue.
                    </small>
                  </div>

                </label>

                <label className="mr-checkbox">

                  <input
                    type="checkbox"
                    checked={forceOffline}
                    onChange={(event) =>
                      setForceOffline(event.target.checked)
                    }
                  />

                  <div>
                    <strong>
                      Offline recommendation mode
                    </strong>

                    <small>
                      Use deterministic material rules
                      without semantic retrieval or
                      Gemini requests.
                    </small>
                  </div>

                </label>

                <button
                  type="submit"
                  className="generate-btn mr-submit"
                  disabled={loading}
                >
                  {loading ? (
                    <>
                      <span className="spinner" />
                      Analyzing Materials...
                    </>
                  ) : (
                    <>
                      {report
                        ? "Regenerate Recommendations"
                        : "Recommend Materials"}

                      <span>→</span>
                    </>
                  )}
                </button>

              </fieldset>

            </form>

            {error && (
              <div
                className="error-message"
                role="alert"
              >
                <strong>Recommendation Error</strong>
                <span>{error}</span>
              </div>
            )}

          </div>

        </section>

        {/* LOADING STATE */}

        {loading && (
          <section
            className="mr-loading-panel"
            role="status"
          >
            <div className="large-spinner" />

            <h3>Finding suitable materials...</h3>

            <p>
              Analyzing your house plan, filtering
              compatible materials and ranking
              recommendations.
            </p>

            <small>
              The first semantic recommendation may
              take longer while the embedding model
              initializes.
            </small>

          </section>
        )}

        {/* RECOMMENDATION RESULTS */}

        {report && !loading && (
          <section className="mr-results">

            <div className="mr-results-heading">

              <span>PERSONALIZED MATERIAL GUIDE</span>

              <h2>Your Material Recommendations</h2>

              <p>{report.message}</p>

              <p className="mr-result-preferences">
                {report.preferences?.location}
                {" · "}
                {formatLabel(report.preferences?.budget)}
                {" · "}
                {formatLabel(report.preferences?.climate)}
                {" · "}
                {formatLabel(report.preferences?.style)}
              </p>

            </div>

            <div className="mr-summary-grid">

              <div className="mr-summary-card">
                <span>Total Requirements</span>
                <strong>
                  {summary.total_requirements ?? 0}
                </strong>
              </div>

              <div className="mr-summary-card">
                <span>Recommendations</span>
                <strong>
                  {summary.successful_recommendations ?? 0}
                </strong>
              </div>

              <div className="mr-summary-card">
                <span>Coverage</span>
                <strong>
                  {summary.coverage_percentage ?? "—"}%
                </strong>
              </div>

              <div className="mr-summary-card">
                <span>Unresolved</span>
                <strong>
                  {summary.unresolved_requirements ?? 0}
                </strong>
              </div>

            </div>

            <div className="mr-method-info">

              <span>
                Rule-based material ranking
              </span>

              <span>
                Semantic context:{" "}
                {summary.semantic_retrieval_count > 0
                  ? `${summary.semantic_retrieval_count} applications`
                  : "Not used"}
              </span>

              <span>
                Gemini:{" "}
                {report.rag?.gemini_used
                  ? "Enabled"
                  : "Not used"}
              </span>

            </div>

            <div className="mr-tabs">

              {[
                {
                  id: "building",
                  label: "Building Materials",
                  count: buildingRecommendations.length,
                },
                {
                  id: "rooms",
                  label: "Room-wise Materials",
                  count: roomRecommendations.length,
                },
                {
                  id: "doors",
                  label: "Door Materials",
                  count: doorRecommendations.length,
                },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  aria-pressed={activeTab === tab.id}
                  className={
                    activeTab === tab.id
                      ? "mr-tab mr-tab-active"
                      : "mr-tab"
                  }
                  onClick={() => setActiveTab(tab.id)}
                >
                  {tab.label} ({tab.count})
                </button>
              ))}

            </div>

            {activeTab === "building" && (
              <div className="mr-result-grid">

                {buildingRecommendations.map(
                  (recommendation) => (
                    <MaterialCard
                      key={recommendation.requirement_id}
                      recommendation={recommendation}
                    />
                  )
                )}

              </div>
            )}

            {activeTab === "rooms" && (
              <div className="mr-room-groups">

                {groupedRooms.map((group) => (
                  <section
                    className="mr-room-group"
                    key={group.roomId}
                  >

                    <div className="mr-room-heading">

                      <div>
                        <h3>
                          {ROOM_LABELS[group.roomType] ||
                            formatLabel(group.roomType)}
                        </h3>

                        <span>
                          {formatLabel(group.roomId)}
                        </span>
                      </div>

                      <div className="mr-room-dimensions">

                        {group.context.width_ft != null &&
                          group.context.length_ft != null && (
                            <strong>
                              {group.context.width_ft}
                              {" × "}
                              {group.context.length_ft} ft
                            </strong>
                          )}

                        {group.context.area_sqft != null && (
                          <span>
                            {group.context.area_sqft} sq.ft
                          </span>
                        )}

                      </div>

                    </div>

                    <div className="mr-result-grid">

                      {group.recommendations.map(
                        (recommendation) => (
                          <MaterialCard
                            key={recommendation.requirement_id}
                            recommendation={recommendation}
                          />
                        )
                      )}

                    </div>

                  </section>
                ))}

              </div>
            )}

            {activeTab === "doors" && (
              <div className="mr-result-grid">

                {doorRecommendations.map(
                  (recommendation) => (
                    <MaterialCard
                      key={recommendation.requirement_id}
                      recommendation={recommendation}
                    />
                  )
                )}

              </div>
            )}

            {unresolvedRequirements.length > 0 && (
              <div className="mr-warning-panel">

                <h3>Unresolved Material Requirements</h3>

                <p>
                  No compatible catalogue material was
                  found for the following applications.
                </p>

                <ul>
                  {unresolvedRequirements.map(
                    (item, index) => (
                      <li
                        key={item.requirement_id || index}
                      >
                        {formatLabel(
                          item.context?.room_id ||
                          item.context?.door_id ||
                          item.room_type
                        )}
                        {" — "}
                        {CATEGORY_LABELS[item.category] ||
                          formatLabel(item.category)}
                      </li>
                    )
                  )}
                </ul>

              </div>
            )}

            {report.warnings?.length > 0 && (
              <details className="mr-warning-panel">

                <summary>
                  Important recommendation notes
                </summary>

                <ul>
                  {report.warnings.map(
                    (warning, index) => (
                      <li key={index}>{warning}</li>
                    )
                  )}
                </ul>

              </details>
            )}

            <div className="mr-disclaimer">

              <strong>Professional verification required</strong>

              <p>
                These recommendations are based on a
                preliminary material catalogue and
                preference-matching rules. Compatibility
                scores are not engineering safety ratings.
                Verify product specifications, structural
                suitability, local availability and building
                regulations with qualified professionals
                before construction.
              </p>

            </div>

          </section>
        )}

      </main>

    </div>
  );
}

export default MaterialRecommendationPage;
