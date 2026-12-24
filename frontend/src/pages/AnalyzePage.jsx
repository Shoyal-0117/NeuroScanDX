import { useEffect, useRef, useState } from "react";
import { analyzeScan, findFileProblem } from "../api/client.js";
import LayerControls from "../components/LayerControls.jsx";
import ResultPanel from "../components/ResultPanel.jsx";
import ScanPicker from "../components/ScanPicker.jsx";
import ScanViewer from "../components/ScanViewer.jsx";

const SLOW_AFTER_MS = 8000;
const ALL_LAYERS = { outline: true, heatmap: false };

export default function AnalyzePage() {
  const [scan, setScan] = useState(null); // { file, url }
  const [status, setStatus] = useState("idle"); // idle, working, done or failed
  const [result, setResult] = useState(null);
  const [problem, setProblem] = useState(null);
  const [isSlow, setIsSlow] = useState(false);
  const [layers, setLayers] = useState(ALL_LAYERS);
  const request = useRef(null);

  // Free the preview's memory when the scan changes or the page closes.
  useEffect(() => () => scan && URL.revokeObjectURL(scan.url), [scan]);
  useEffect(() => () => request.current?.abort(), []);

  useEffect(() => {
    if (status !== "working") return undefined;
    const timer = setTimeout(() => setIsSlow(true), SLOW_AFTER_MS);
    return () => {
      clearTimeout(timer);
      setIsSlow(false);
    };
  }, [status]);

  function reset() {
    request.current?.abort();
    setScan(null);
    setStatus("idle");
    setResult(null);
    setProblem(null);
    setLayers(ALL_LAYERS);
  }

  function pickScan(file) {
    reset();
    const fileProblem = findFileProblem(file);
    if (fileProblem) setProblem(fileProblem);
    else setScan({ file, url: URL.createObjectURL(file) });
  }

  async function analyze() {
    const controller = new AbortController();
    request.current = controller;
    setStatus("working");
    setProblem(null);
    try {
      const reply = await analyzeScan(scan.file, controller.signal);
      if (controller.signal.aborted) return;
      setResult(reply);
      setStatus("done");
      // With no tumor there is no outline, so start with the heatmap.
      if (!reply.tumor_share) setLayers({ outline: false, heatmap: true });
    } catch (error) {
      if (controller.signal.aborted) return;
      setProblem(error.message);
      setStatus("failed");
    }
  }

  const isWorking = status === "working";
  return (
    <main className="mx-auto max-w-6xl px-4 py-6 md:px-8 md:py-10">
      <h1 className="text-2xl font-bold">NeuroScanDX</h1>
      <div className="mt-5 grid bg-sheet lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div className="min-w-0 p-4 md:p-6">
          {scan ? (
            <ScanViewer
              previewUrl={scan.url}
              result={result}
              layers={layers}
              isWorking={isWorking}
            />
          ) : (
            <ScanPicker onPick={pickScan} />
          )}
          {result && (
            <LayerControls
              hasOutline={result.tumor_share > 0}
              layers={layers}
              onChange={setLayers}
            />
          )}
        </div>

        <div className="min-w-0 p-4 pt-2 md:p-6 lg:pl-4" aria-live="polite">
          {result ? <ResultPanel result={result} /> : <Intro isReady={Boolean(scan)} />}

          {problem && (
            <p role="alert" className="mt-6 border-l-8 border-[#b3261e] bg-white px-4 py-3">
              {problem}
            </p>
          )}
          {isWorking && (
            <p className="mt-6">
              {isSlow
                ? "Still working. The first analysis after a break can take longer."
                : "Analyzing the scan."}
            </p>
          )}

          <div className="mt-8 flex flex-wrap gap-3">
            {!result && (
              <button
                type="button"
                className="min-h-12 cursor-pointer bg-action px-6 text-lg font-semibold text-white hover:bg-ink disabled:cursor-not-allowed disabled:bg-line disabled:text-ink"
                disabled={!scan || isWorking}
                onClick={analyze}
              >
                {status === "failed" ? "Try again" : "Analyze scan"}
              </button>
            )}
            {scan && (
              <button
                type="button"
                className="min-h-12 cursor-pointer border-2 border-action px-6 text-lg font-semibold text-action hover:bg-white"
                onClick={reset}
              >
                Use another scan
              </button>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}

function Intro({ isReady }) {
  if (isReady) {
    return (
      <section>
        <h2 className="text-4xl leading-tight font-bold">Ready to analyze</h2>
        <p className="mt-4 text-lg text-faded">
          Your image is analyzed in memory and is not stored.
        </p>
      </section>
    );
  }
  return (
    <section>
      <h2 className="text-4xl leading-tight font-bold text-balance">
        See what the model sees in one MRI slice
      </h2>
      <div className="mt-4 max-w-prose space-y-3 text-lg">
        <p>
          It chooses between glioma, meningioma, pituitary tumor and no tumor. If it predicts a
          tumor, it also outlines the area.
        </p>
        <p>A heatmap then shows which parts of the scan influenced the answer.</p>
      </div>
    </section>
  );
}
