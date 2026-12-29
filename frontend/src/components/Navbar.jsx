import { Link } from "react-router-dom";

function Navbar() {
  return (
    <nav className="navbar">
      <Link to="/" className="brand-link">
        <div className="brand">
          <div className="brand-mark">H</div>

          <div>
            <h1>HousePlan AI</h1>
            <p>AI-Powered Architectural Planning</p>
          </div>
        </div>
      </Link>

      <div className="nav-links">
        <Link to="/">Home</Link>
        <Link to="/generate">Generate Plan</Link>
      </div>

      <div className="status-badge">
        <span className="status-dot"></span>
        AI System Ready
      </div>
    </nav>
  );
}

export default Navbar;