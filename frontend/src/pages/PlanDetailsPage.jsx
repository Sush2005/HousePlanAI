import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import Navbar from "../components/Navbar";
import ProfessionalCard from "../components/ProfessionalCard";
import ProfessionalModal from "../components/ProfessionalModal";

const professionals = [
  {
    id: 1,
    initials: "PS",
    name: "Ar. Priya Subramaniam",
    company: "Priya Design Studio",
    type: "Architect",
    rating: "4.8",
    experience: "12 yrs",
    projects: "85+",
    specialities: [
      "Modern",
      "Residential",
      "Space Planning",
    ],
    about:
      "Residential architect specializing in modern home planning, functional room organization and efficient use of residential spaces.",
    avatarColor: "#d6aa39",
  },

  {
    id: 2,
    initials: "RK",
    name: "Ar. Ramesh Kumar",
    company: "Kumar Architects",
    type: "Architect",
    rating: "4.6",
    experience: "18 yrs",
    projects: "140+",
    specialities: [
      "Traditional",
      "Residential",
      "Planning",
    ],
    about:
      "Architect experienced in residential planning, traditional home layouts and practical space organization for different plot sizes.",
    avatarColor: "#438bc2",
  },

  {
    id: 3,
    initials: "DM",
    name: "Er. Divya Menon",
    company: "Spacewright Constructions",
    type: "Civil Engineer",
    rating: "4.9",
    experience: "9 yrs",
    projects: "52+",
    specialities: [
      "RCC Design",
      "Foundation",
      "Structural",
    ],
    about:
      "Civil engineer focusing on residential structural systems, RCC design, foundation planning and construction feasibility.",
    avatarColor: "#42a976",
  },

  {
    id: 4,
    initials: "SR",
    name: "Ar. Senthil Raj",
    company: "Raj & Associates",
    type: "Architect",
    rating: "4.5",
    experience: "14 yrs",
    projects: "96+",
    specialities: [
      "Residential",
      "Contemporary",
      "Interior Planning",
    ],
    about:
      "Architect with experience in residential layouts, contemporary planning and practical interior space organization.",
    avatarColor: "#df6868",
  },

  {
    id: 5,
    initials: "AK",
    name: "Er. Anitha Krishnan",
    company: "AK Structural Works",
    type: "Civil Engineer",
    rating: "4.7",
    experience: "11 yrs",
    projects: "73+",
    specialities: [
      "Structural",
      "RCC",
      "Site Planning",
    ],
    about:
      "Civil engineer experienced in structural planning, RCC residential structures and site-level engineering coordination.",
    avatarColor: "#8267cf",
  },

  {
    id: 6,
    initials: "VC",
    name: "Ar. Vijay Chandrasekhar",
    company: "VijayChand Design",
    type: "Architect",
    rating: "4.8",
    experience: "16 yrs",
    projects: "118+",
    specialities: [
      "Modern",
      "Residential",
      "Space Optimization",
    ],
    about:
      "Residential architect specializing in modern homes, compact plot planning and space optimization.",
    avatarColor: "#efa83b",
  },
];

function inferPromptDetails(prompt) {
  if (!prompt) {
    return {
      plotSize: "Not available",
      houseType: "Not available",
      rooms: [],
      features: [],
    };
  }

  const plotMatch = prompt.match(
    /(\d+(?:\.\d+)?)\s*[×xX*]\s*(\d+(?:\.\d+)?)\s*(ft|feet|m|meter|meters)?/i
  );

  const bhkMatch = prompt.match(
    /(\d+)\s*BHK/i
  );

  const roomPatterns = [
    ["Living Room", /living room/i],
    ["Master Bedroom", /master bedroom/i],
    ["Common Bedroom", /common bedroom/i],
    ["Bedroom", /\bbedroom\b/i],
    ["Attached Bathroom", /attached bathroom/i],
    ["Common Bathroom", /common bathroom/i],
    ["Kitchen", /\bkitchen\b/i],
    ["Dining Room", /dining room|dining area/i],
    ["Pooja Room", /pooja room|prayer room/i],
    ["Balcony", /\bbalcony\b/i],
    ["Storage", /\bstorage\b/i],
  ];

  const rooms = [];

  roomPatterns.forEach(([name, regex]) => {
    if (regex.test(prompt)) {
      rooms.push(name);
    }
  });

  /*
    Avoid showing generic Bedroom when specific bedroom
    categories are already identified.
  */

  const filteredRooms = rooms.filter(
    (room) =>
      room !== "Bedroom" ||
      (!rooms.includes("Master Bedroom") &&
        !rooms.includes("Common Bedroom"))
  );

  const features = [];

  if (/parking|car parking/i.test(prompt)) {
    features.push("Car Parking");
  }

  if (/main entrance.*living|entrance.*living/i.test(prompt)) {
    features.push("Main entrance connected to Living Room");
  }

  if (/balcony.*common bedroom|common bedroom.*balcony/i.test(prompt)) {
    features.push("Balcony access from Common Bedroom");
  }

  if (/master bedroom.*attached bathroom|attached bathroom.*master bedroom/i.test(prompt)) {
    features.push("Attached bathroom for Master Bedroom");
  }

  if (/kitchen.*dining|dining.*kitchen/i.test(prompt)) {
    features.push("Kitchen and Dining relationship requested");
  }

  return {
    plotSize: plotMatch
      ? `${plotMatch[1]} × ${plotMatch[2]} ${
          plotMatch[3] || "ft"
        }`
      : "Not specified",

    houseType: bhkMatch
      ? `${bhkMatch[1]}BHK`
      : "Not specified",

    rooms: filteredRooms,

    features,
  };
}

function PlanDetailsPage({
  generatedImage,
  planDetails,
  userPrompt,
}) {
  const navigate = useNavigate();

  const [selectedProfessional, setSelectedProfessional] =
    useState(null);

  const inferredDetails = useMemo(
    () => inferPromptDetails(userPrompt),
    [userPrompt]
  );

  if (!generatedImage) {
    return (
      <div className="app">
        <Navbar />

        <main className="empty-details-page">
          <div className="empty-details-card">
            <div className="empty-icon">⌂</div>

            <h1>No generated house plan yet</h1>

            <p>
              Generate a house plan first to view its complete
              details.
            </p>

            <button onClick={() => navigate("/generate")}>
              Generate House Plan →
            </button>
          </div>
        </main>
      </div>
    );
  }

  /*
    Prefer actual backend values whenever they are available.
  */

  const plotSize =
    planDetails?.plot_size ||
    planDetails?.plotSize ||
    inferredDetails.plotSize;

  const houseType =
    planDetails?.house_type ||
    planDetails?.houseType ||
    inferredDetails.houseType;

  const backendRooms =
    planDetails?.rooms &&
    Array.isArray(planDetails.rooms)
      ? planDetails.rooms
      : null;

  return (
    <div className="app">
      <Navbar />

      <main className="details-page">
        <div className="page-intro">
          <span>YOUR HOUSE PLAN</span>

          <h1>House Plan Details</h1>

          <p>
            Review your generated plan and the architectural
            information associated with your requirement.
          </p>
        </div>

        <section className="plan-details-layout">
          {/* LEFT PLAN */}

          <div className="details-plan-card">
            <div className="details-card-title">
              <span>01</span>
              <h2>Generated House Plan</h2>
            </div>

            <div className="details-image-container">
              <img
                src={generatedImage}
                alt="Generated house plan"
              />
            </div>

            <button
              className="regenerate-button"
              onClick={() => navigate("/generate")}
            >
              ← Back to Generator
            </button>
          </div>

          {/* RIGHT DETAILS */}

          <div className="house-information-card">
            <div className="details-card-title">
              <span>02</span>
              <h2>Plan Information</h2>
            </div>

            <div className="overview-grid">
              <div className="overview-item">
                <span>Plot Size</span>
                <strong>{plotSize}</strong>
              </div>

              <div className="overview-item">
                <span>House Type</span>
                <strong>{houseType}</strong>
              </div>

              <div className="overview-item">
                <span>Rooms Identified</span>

                <strong>
                  {backendRooms
                    ? backendRooms.length
                    : inferredDetails.rooms.length}
                </strong>
              </div>

              <div className="overview-item">
                <span>Plan Status</span>
                <strong className="validated-text">
                  Generated
                </strong>
              </div>
            </div>

            <div className="information-section">
              <h3>Rooms</h3>

              {backendRooms ? (
                <div className="room-detail-list">
                  {backendRooms.map((room, index) => (
                    <div
                      className="room-detail-row"
                      key={room.id || room.name || index}
                    >
                      <div>
                        <span className="room-index">
                          {String(index + 1).padStart(2, "0")}
                        </span>

                        <strong>
                          
                          {typeof room === "string"
                            ? room
                            : room.name ||
                              room.type ||
                              room.room_type ||
                              `Room ${index + 1}`}
                        </strong>
                      </div>

                      {room.width && room.length ? (
                        <span>
                          {room.width} × {room.length}
                          {room.unit ? ` ${room.unit}` : ""}
                        </span>
                      ) : (
                        <span>Included</span>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <>
                  <div className="room-chip-container">
                    {inferredDetails.rooms.length > 0 ? (
                      inferredDetails.rooms.map((room) => (
                        <span key={room}>{room}</span>
                      ))
                    ) : (
                      <p className="details-muted">
                        Room details will appear here when
                        structured plan information is returned
                        by the backend.
                      </p>
                    )}
                  </div>

                  <p className="dimension-note">
                    Exact room dimensions are not displayed until
                    they are returned from the generated geometry.
                    No dimensions are estimated or invented.
                  </p>
                </>
              )}
            </div>

            <div className="information-section">
              <h3>Requested Relationships & Features</h3>

              {inferredDetails.features.length > 0 ? (
                <div className="feature-detail-list">
                  {inferredDetails.features.map((feature) => (
                    <div
                      className="feature-detail-item"
                      key={feature}
                    >
                      <span>✓</span>
                      {feature}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="details-muted">
                  No additional relationships were identified
                  from the requirement.
                </p>
              )}
            </div>

            <div className="original-requirement">
              <span>ORIGINAL REQUIREMENT</span>
              <p>{userPrompt}</p>
            </div>
          </div>
        </section>

{/* MATERIAL RECOMMENDATION ACTION */}

<section className="details-action">
  <div>
    <span>AI MATERIAL RECOMMENDATION</span>

    <h3>Choose suitable materials for your house</h3>

    <p>
      Explore personalized building materials based on
      your floor plan, budget, climate, architectural
      style and maintenance preferences.
    </p>

    {!planDetails?.plan_id && (
      <p style={{ marginTop: "8px", color: "#a63229" }}>
        Please generate a fresh house plan to enable
        material recommendations.
      </p>
    )}
  </div>

  <button
    disabled={!planDetails?.plan_id}
    style={{
      opacity: planDetails?.plan_id ? 1 : 0.5,
      cursor: planDetails?.plan_id
        ? "pointer"
        : "not-allowed",
    }}
    onClick={() =>
      navigate("/material-recommendations")
    }
  >
    Get Material Recommendations →
  </button>
</section>


{/* OPTIONAL VASTU ANALYSIS */}

{planDetails?.vastu?.enabled && (

  <section className="details-action">

    <div>

      <span>VASTU-BASED HOUSE PLANNING</span>

      <h3>Explore your house's Vastu compatibility</h3>

      {planDetails.vastu.available ? (

        <>
          <p>
            View room-wise directional compatibility,
            preferred room placements and improvement
            suggestions.
          </p>

          <p style={{ marginTop: "12px" }}>
            <strong>
              Vastu Compatibility:{" "}
              {planDetails.vastu.overall_score?.toFixed(2)}
              {" / 100"}
            </strong>
          </p>
        </>

      ) : (

        <p>
          Vastu analysis is currently unavailable.
          Your original architectural floor plan
          remains available.
        </p>

      )}

    </div>

    {planDetails.vastu.available && (

      <button
        onClick={() => navigate("/vastu-analysis")}
      >
        View Vastu Analysis →
      </button>

    )}

  </section>

)}



        {/* PROFESSIONALS */}

        <section className="professionals-section">
          <div className="professionals-heading">
            <span>PROFESSIONAL GUIDANCE</span>

            <h2>
              Connect with Architects & Civil Engineers
            </h2>

            <p>
              Need professional guidance for your generated plan?
              Explore sample professional profiles for architectural
              review and structural consultation.
            </p>
          </div>

          <div className="demo-profile-warning">
            The profiles below are demonstration profiles for the
            project prototype and are not a live professional
            directory.
          </div>

          <div className="professionals-grid">
            {professionals.map((professional) => (
              <ProfessionalCard
                key={professional.id}
                professional={professional}
                onView={setSelectedProfessional}
              />
            ))}
          </div>
        </section>
      </main>

      <ProfessionalModal
        professional={selectedProfessional}
        onClose={() => setSelectedProfessional(null)}
      />
    </div>
  );
}

export default PlanDetailsPage;