import { getSavedReport } from "../api/client.js";
import { CLASS_NAMES, formatDate, formatProbability } from "../format.js";
import DownloadButton from "./DownloadButton.jsx";

export const EARLIER_NOTE =
  "These are the model's results, not confirmed diagnoses. A different result does not prove that a tumor has healed or that a new one has grown.";

/** Shown after saving: the report, and what the earlier scans of this patient showed. */
export default function SavedReport({ saved }) {
  return (
    <section className="grid gap-3">
      <h2 role="status">Report {saved.report_id} is saved</h2>
      {saved.earlier.length === 0 ? (
        <p className="text-soft">This patient has no earlier results.</p>
      ) : (
        <>
          <p>Earlier results for this patient</p>
          <ul className="grid gap-1.5">
            {saved.earlier.map((report) => (
              <li key={report.id}>
                {formatDate(report.exam_date)}: <b>{CLASS_NAMES[report.label]}</b>,{" "}
                {formatProbability(report.confidence)}
              </li>
            ))}
          </ul>
          <p className="text-soft">{EARLIER_NOTE}</p>
        </>
      )}
      <DownloadButton
        load={() => getSavedReport(saved.report_id)}
        name={`neuroscandx-report-${saved.report_id}.pdf`}
        title="Download patient report"
      />
      <a href={`#/patients/${saved.patient_id}`} className="btn btn-quiet">
        Open patient record
      </a>
    </section>
  );
}
