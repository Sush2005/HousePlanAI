
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useState } from "react";

import HomePage from "./pages/HomePage";
import GeneratePage from "./pages/GeneratePage";
import PlanDetailsPage from "./pages/PlanDetailsPage";
import MaterialRecommendationPage from "./pages/MaterialRecommendationPage";
import VastuAnalysisPage from "./pages/VastuAnalysisPage";
import VastuReportPage from "./pages/VastuReportPage";

import "./App.css";

function App() {
  const [userPrompt, setUserPrompt] = useState("");
  const [generatedImage, setGeneratedImage] = useState("");
  const [planDetails, setPlanDetails] = useState(null);

  const [vastuPreferences, setVastuPreferences] = useState({
    enabled: false,
    plot_facing: "",
    mode: "balanced",
  });

  return (
    <BrowserRouter>
      <Routes>

        <Route
          path="/"
          element={<HomePage />}
        />

        <Route
          path="/generate"
          element={
            <GeneratePage
              userPrompt={userPrompt}
              setUserPrompt={setUserPrompt}
              generatedImage={generatedImage}
              setGeneratedImage={setGeneratedImage}
              planDetails={planDetails}
              setPlanDetails={setPlanDetails}
              vastuPreferences={vastuPreferences}
              setVastuPreferences={setVastuPreferences}
            />
          }
        />

        <Route
          path="/plan-details"
          element={
            <PlanDetailsPage
              generatedImage={generatedImage}
              planDetails={planDetails}
              userPrompt={userPrompt}
            />
          }
        />

        <Route
          path="/material-recommendations"
          element={
            <MaterialRecommendationPage
              key={planDetails?.plan_id || "no-plan"}
              generatedImage={generatedImage}
              planDetails={planDetails}
            />
          }
        />

        <Route
          path="/vastu-analysis"
          element={
            <VastuAnalysisPage
              key={planDetails?.plan_id || "no-plan"}
              generatedImage={generatedImage}
              planDetails={planDetails}
            />
          }
        />

        <Route
          path="/vastu-report"
          element={
            <VastuReportPage
              key={planDetails?.plan_id || "no-plan"}
              generatedImage={generatedImage}
              planDetails={planDetails}
              userPrompt={userPrompt}
            />
          }
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;
