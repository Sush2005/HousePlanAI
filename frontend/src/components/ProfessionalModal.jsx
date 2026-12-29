function ProfessionalModal({
  professional,
  onClose,
}) {
  if (!professional) {
    return null;
  }

  return (
    <div
      className="modal-overlay"
      onClick={onClose}
    >
      <div
        className="professional-modal"
        onClick={(event) => event.stopPropagation()}
      >
        <button
          className="modal-close"
          onClick={onClose}
        >
          ×
        </button>

        <div className="modal-professional-header">
          <div
            className="professional-avatar modal-avatar"
            style={{
              background: professional.avatarColor,
            }}
          >
            {professional.initials}
          </div>

          <div>
            <h2>{professional.name}</h2>
            <p>{professional.type}</p>

            <div className="rating">
              ★ {professional.rating}
            </div>
          </div>
        </div>

        <div className="modal-information-grid">
          <div>
            <span>Experience</span>
            <strong>{professional.experience}</strong>
          </div>

          <div>
            <span>Projects</span>
            <strong>{professional.projects}</strong>
          </div>
        </div>

        <div className="modal-section">
          <h3>Specializations</h3>

          <div className="speciality-list">
            {professional.specialities.map((item) => (
              <span key={item}>{item}</span>
            ))}
          </div>
        </div>

        <div className="modal-section">
          <h3>About</h3>
          <p>{professional.about}</p>
        </div>

        <div className="demo-professional-note">
          Demo professional profile for the current project prototype.
        </div>

        <button
          className="modal-contact-button"
          onClick={() =>
            alert(
              "Professional contact integration will be available in the next version."
            )
          }
        >
          Contact {professional.type}
        </button>
      </div>
    </div>
  );
}

export default ProfessionalModal;