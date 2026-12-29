import { useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import "./VastuAnalysisPage.css";

const API_BASE_URL = "http://127.0.0.1:8000";

function GeneratePage({
  userPrompt,
  setUserPrompt,
  generatedImage,
  setGeneratedImage,
  planDetails,
  setPlanDetails,
  vastuPreferences,
  setVastuPreferences,
})  {
  const navigate = useNavigate();

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const examplePrompt =
  "Design a 2BHK house on a 40 by 50 feet plot. " +
  "Include a living room, one master bedroom, " +
  "one common bedroom, a kitchen, a dining room, " +
  "an attached bathroom for the master bedroom " +
  "and one common bathroom. " +
  "Place the dining room near the kitchen. " +
  "Preserve bedroom privacy and minimize unused space.";

  
const handleGenerate = async () => {
  const cleanPrompt = userPrompt.trim();

  if (!cleanPrompt) {
    setError(
      "Please describe your house requirements."
    );
    return;
  }

  if (
  vastuPreferences.enabled &&
  !vastuPreferences.plot_facing
) {
  setError(
    "Please select your plot facing direction for Vastu planning."
  );
  return;
}
  setLoading(true);
  setError("");
  setGeneratedImage("");
  setPlanDetails(null);

  try {
    const response = await fetch(
      `${API_BASE_URL}/api/generate-plan`,
      {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
        },

        body: JSON.stringify({
          prompt: cleanPrompt,

          vastu_preferences: {
            enabled: vastuPreferences.enabled,

            plot_facing: vastuPreferences.enabled
              ? vastuPreferences.plot_facing
              : null,

            mode: vastuPreferences.mode,
          },
        }),
      }
    );

    let data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail ||
        "House plan generation failed."
      );
    }

    // -----------------------------------------
    // Offline specification approval
    // -----------------------------------------

    if (data.status === "review_required") {

      const specification = data.specification;

      const roomSummary = specification.rooms
        .map((room, index) => {

          let dimensions = "";

          if (room.dimensions) {
            dimensions =
              ` - ${room.dimensions.width ?? "?"}` +
              ` x ${room.dimensions.length ?? "?"}` +
              ` ${room.dimensions.unit || "ft"}` +
              ` (${room.dimensions.mode || "exact"})`;
          }

          const attachment = room.attached_to
            ? ` attached to ${room.attached_to}`
            : "";

          return (
            `${index + 1}. ${room.id}: ` +
            `${room.type}${dimensions}${attachment}`
          );
        })
        .join("\n");

      const relationshipSummary =
        (specification.relationships || [])
          .map((relationship) =>
            JSON.stringify(relationship)
          )
          .join("\n");

      const assumptions =
        (data.parser_response?.assumptions || [])
          .join("\n");

      const warnings =
        (data.parser_response?.warnings || [])
          .join("\n");

      const approved = window.confirm(
        "OFFLINE SPECIFICATION REVIEW\n\n" +

        `House type: ${specification.house_type}\n` +

        `Plot: ${specification.plot.width} x ` +
        `${specification.plot.length} ` +
        `${specification.plot.unit}\n` +

        `Facing: ${specification.plot.facing || "Not specified"}\n\n` +

        "ROOMS:\n" +
        roomSummary +

        "\n\nRELATIONSHIPS:\n" +
        (relationshipSummary || "None") +

        "\n\nASSUMPTIONS:\n" +
        (assumptions || "None") +

        "\n\nARCHITECTURAL PREFERENCES:\n" +
        JSON.stringify(
          data.architectural_preferences || {},
          null,
          2
        ) +
        "\n\nVASTU PREFERENCES:\n" +
          JSON.stringify(
            data.vastu_preferences || vastuPreferences,
            null,
            2
          ) +

        "\n\nWARNINGS:\n" +
        (warnings || "None") +

        "\n\nClick OK to generate or Cancel to edit."
      );

      const approvalResponse = await fetch(
        `${API_BASE_URL}/api/approve-plan`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            review_id: data.review_id,
            approved: approved,
          }),
        }
      );

      data = await approvalResponse.json();

      if (!approvalResponse.ok) {
        throw new Error(
          data.detail ||
          "Specification approval failed."
        );
      }

      if (!approved) {
        setError(
          "Specification rejected. " +
          "Please edit your requirements."
        );

        return;
      }
    }

    // -----------------------------------------
    // Clarification or generation failure
    // -----------------------------------------

    if (!data.success) {
      throw new Error(
        data.message ||
        "Unable to generate the house plan."
      );
    }

    // -----------------------------------------
    // Generated image
    // -----------------------------------------

    let imageUrl = data.image_url;

    if (!imageUrl) {
      throw new Error(
        "The backend did not return an image."
      );
    }

    if (!imageUrl.startsWith("http")) {
      imageUrl = `${API_BASE_URL}${imageUrl}`;
    }

    const separator = imageUrl.includes("?")
      ? "&"
      : "?";

    setGeneratedImage(
      `${imageUrl}${separator}t=${Date.now()}`
    );

    setPlanDetails({
      ...(data.plan_details || {}),

      plan_id:
        data.plan_id ||
        data.plan_details?.plan_id ||
        null,

      vastu:
        data.vastu ||
        data.plan_details?.vastu ||
        { enabled: false, available: false },
    });

    console.log(
      "Parser used:",
      data.parser_used
    );

    console.log(
      "Fallback used:",
      data.fallback_used
    );

    console.log(
      "Plan details:",
      data.plan_details
    );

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
};


  return (
    <div className="app">
      <Navbar />

      <main className="generator-page">
        <div className="page-intro">
          <span>AI HOUSE PLAN GENERATOR</span>

          <h1>Describe the house you want to build.</h1>

          <p>
            Enter your requirements naturally. The AI will interpret
            your request and generate a validated architectural plan.
          </p>
        </div>

        <div className="generator-workspace">
          {/* LEFT SIDE */}

          <section className="generator-card">
            <div className="card-heading">
              <div className="heading-left">
                <div className="step-number">01</div>
                <h2>Describe Your House</h2>
              </div>

              <button
                className="example-btn"
                onClick={() => {
                  setUserPrompt(examplePrompt);
                  setError("");
                }}
                disabled={loading}
              >
                Use Example
              </button>
            </div>

            <p className="helper-text">
              Include plot size, BHK type, rooms, parking,
              garden and any special room connections.
            </p>
            
            <textarea
              value={userPrompt}
              onChange={(event) => {
                setUserPrompt(event.target.value);

                if (error) {
                  setError("");
                }
              }}
              disabled={loading}
              placeholder="Example: Design a 2BHK house on a 40 by 50 feet plot with a living room, master bedroom, common bedroom, kitchen, dining room and two bathrooms..."
            />

            <div className="textarea-footer">
              <span>{userPrompt.length} characters</span>
              <span>Natural language supported</span>
            </div>

{/* OPTIONAL VASTU PREFERENCES */}

<div className="va-preferences">

  <label className="va-toggle-row">

    <div>
      <strong>Vastu-based Planning</strong>

      <p>
        Include traditional Indian directional
        preferences in your house design.
      </p>
    </div>

    <input
      type="checkbox"
      checked={vastuPreferences.enabled}
      disabled={loading}
      onChange={(event) => {
        setVastuPreferences((previous) => ({
          ...previous,
          enabled: event.target.checked,
        }));

        setError("");
      }}
    />

  </label>

  {vastuPreferences.enabled && (

    <div className="va-preference-fields">

      <label className="va-field">

        <span>Plot Facing Direction</span>

        <select
          value={vastuPreferences.plot_facing}
          disabled={loading}
          onChange={(event) => {
            setVastuPreferences((previous) => ({
              ...previous,
              plot_facing: event.target.value,
            }));

            setError("");
          }}
        >
          <option value="">Select direction</option>
          <option value="north">North Facing</option>
          <option value="east">East Facing</option>
          <option value="south">South Facing</option>
          <option value="west">West Facing</option>
        </select>

      </label>

      <label className="va-field">

        <span>Vastu Preference Level</span>

        <select
          value={vastuPreferences.mode}
          disabled={loading}
          onChange={(event) =>
            setVastuPreferences((previous) => ({
              ...previous,
              mode: event.target.value,
            }))
          }
        >
          <option value="flexible">
            Flexible
          </option>

          <option value="balanced">
            Balanced (Recommended)
          </option>

          <option value="strict">
            Strict
          </option>
        </select>

      </label>

      <div className="va-mode-description">

        {vastuPreferences.mode === "flexible" &&
          "Applies light Vastu preferences while prioritizing architectural requirements."}

        {vastuPreferences.mode === "balanced" &&
          "Balances Vastu compatibility, room placement and architectural requirements."}

        {vastuPreferences.mode === "strict" &&
          "Enforces preferred centre directions for selected high-priority rooms. Some requirements may become infeasible."}

      </div>

      <p className="va-advisory">
        Vastu is a traditional planning preference,
        not a scientifically validated building
        safety standard.
      </p>

    </div>
  )}

</div>


            <button
              className="generate-btn"
              onClick={handleGenerate}
              disabled={loading}
            >
              {loading ? (
                <>
                  <span className="spinner"></span>
                  Generating House Plan...
                </>
              ) : (
                <>
                  Generate House Plan
                  <span>→</span>
                </>
              )}
            </button>

            {error && (
              <div className="error-message">
                <strong>Generation Error</strong>
                <span>{error}</span>
              </div>
            )}
          </section>

          {/* RIGHT SIDE */}

          <section className="generator-card generated-card">
            <div className="card-heading">
              <div className="heading-left">
                <div className="step-number">02</div>
                <h2>Generated Plan</h2>
              </div>
            </div>

            <div className="plan-display">
              {loading ? (
                <div className="plan-placeholder">
                  <div className="large-spinner"></div>

                  <h3>Generating your house plan...</h3>

                  <p>
                  The intelligent parser is understanding your
                  requirements, HouseTune is refining the geometry,
                  and the architectural validation modules are
                  checking the final layout.
                  </p>

                  <span className="loading-note">
                    Local CPU generation may take some time.
                  </span>
                </div>
              ) : generatedImage ? (
                <div className="generated-plan-result">
                  <img
                    src={generatedImage}
                    alt="AI generated house plan"
                    className="generated-plan-image"
                  />

                  <div className="success-message">
                    ✓ House plan generated successfully
                  </div>
                </div>
              ) : (
                <div className="plan-placeholder">
                  <div className="floorplan-placeholder">
                    <div></div>
                    <div></div>
                    <div></div>
                  </div>

                  <h3>Your floor plan will appear here</h3>

                  <p>
                    Enter your house requirements and click
                    Generate House Plan.
                  </p>
                </div>
              )}
            </div>
          </section>
        </div>

        {generatedImage && !loading && (
          <div className="details-action">
            <div>
              <span>PLAN GENERATED</span>
              <h3>Want to know more about your house plan?</h3>
              <p>
                View room information and connect with architecture
                and civil-engineering professionals.
              </p>
            </div>

            <button
              onClick={() => navigate("/plan-details")}
            >
              View House Plan Details →
            </button>
          </div>
        )}
      </main>
    </div>
  );
}

export default GeneratePage;