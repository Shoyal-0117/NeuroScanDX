import AnalyzePage from "./pages/AnalyzePage.jsx";

export default function App() {
  return (
    <>
      <p className="bg-caution px-4 py-2 text-center">
        This is an academic demo, not a diagnostic tool. Don't upload real patient data.
      </p>
      <AnalyzePage />
    </>
  );
}
