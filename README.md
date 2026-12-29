# HousePlan AI

A prototype that turns a plain-language house description into a preliminary
single-floor 2D floor plan (1BHK to 3BHK, rectangular plots).

## Features
- Requirement extraction with Gemini, with an offline fallback parser
- Room geometry refinement with HouseTune V2.1 (diffusion model, T5-base text encoder)
- Spatial constraints with Google OR-Tools CP-SAT
- Door, wall and candidate window planning; PNG, SVG and JSON export
- Optional material recommendations and Vastu analysis

## Tech stack
React and Vite (frontend), FastAPI and PyTorch (backend)

## Setup

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Create `backend/.env` with your own key:
```
GEMINI_API_KEY=your_key_here
```

Place the model checkpoint at `backend/models/epoch_20.pt`.
It may not be included in this repository.

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Limitations
This is an early planning aid. It does not check structure, building codes,
daylight, ventilation or fire safety. Have a qualified architect and engineer
review any plan before construction.
