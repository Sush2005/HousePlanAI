function ProfessionalCard({ professional, onView }) {
  return (
    <div className="professional-card">
      <div className="professional-top">
        <div
          className="professional-avatar"
          style={{
            background: professional.avatarColor,
          }}
        >
          {professional.initials}
        </div>

        <div>
          <h3>{professional.name}</h3>
          <p>{professional.company}</p>

          <div className="rating">
            ★ {professional.rating}
          </div>
        </div>
      </div>

      <span
        className={`professional-type ${
          professional.type === "Civil Engineer"
            ? "engineer-type"
            : ""
        }`}
      >
        {professional.type}
      </span>

      <div className="speciality-list">
        {professional.specialities.map((item) => (
          <span key={item}>{item}</span>
        ))}
      </div>

      <div className="professional-stats">
        <div>
          <strong>{professional.experience}</strong>
          <span>Experience</span>
        </div>

        <div>
          <strong>{professional.projects}</strong>
          <span>Projects</span>
        </div>
      </div>

      <button
        className="professional-button"
        onClick={() => onView(professional)}
      >
        View & Contact
      </button>
    </div>
  );
}

export default ProfessionalCard;