import { useCallback } from "react";
import { deletePatient, getPatient, getSavedReport } from "../api/client.js";
import DownloadButton from "../components/DownloadButton.jsx";
import Page from "../components/Page.jsx";
import Problem from "../components/Problem.jsx";
import { EARLIER_NOTE } from "../components/SavedReport.jsx";
import { CLASS_NAMES, capitalize, formatDate, formatProbability, percent } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import { goTo } from "../hooks/useRoute.js";
import { useSubmit } from "../hooks/useSubmit.js";

/** One patient: every saved report, newest scan first. */
export default function PatientPage({ id }) {
  const load = useCallback(() => getPatient(id), [id]);
  const { data: patient, problem } = useLoad(load);
  const { submit, isBusy, problem: deleteProblem } = useSubmit(async () => {
    const question = `Delete ${patient.name} and all saved reports? This can't be undone.`;
    if (!window.confirm(question)) return;
    await deletePatient(id);
    goTo("patients");
  });
  const back = (
    <a href="#/patients" className="text-link">
      All patients
    </a>
  );
  if (!patient) {
    return (
      <Page title="Patient record">
        {problem ? <Problem>{problem}</Problem> : <p className="text-soft">Loading.</p>}
        <p className="mt-5">{back}</p>
      </Page>
    );
  }
  const intro = [`Patient number ${patient.number}`, capitalize(patient.sex)];
  return (
    <Page title={patient.name} intro={intro.filter(Boolean).join(", ")}>
      <ol className="grid gap-3" aria-label="Reports">
        {patient.reports.map((report) => (
          <Report key={report.id} report={report} />
        ))}
      </ol>
      <p className="mt-4 max-w-prose text-soft">{EARLIER_NOTE}</p>
      <div className="mt-8 flex flex-wrap items-center justify-between gap-4">
        {back}
        {patient.can_delete && (
          <button type="button" className="btn btn-quiet" disabled={isBusy} onClick={submit}>
            Delete this patient
          </button>
        )}
      </div>
      <Problem>{deleteProblem}</Problem>
    </Page>
  );
}

function Report({ report }) {
  const facts = [
    ["Age", report.age === null ? null : `${report.age} years`],
    ["Weight", report.weight_kg && `${report.weight_kg} kg`],
    ["Outlined area", report.tumor_share && `${percent(report.tumor_share, 1)} of the image`],
    ["Area scanned", report.body_part],
    ["Conditions", report.conditions],
    ["Recommended by", report.referred_by],
    ["Analyzed by", report.analyzed_by],
  ].filter(([, value]) => value);
  return (
    <li className="grid gap-x-8 gap-y-3 bg-panel px-5 py-5 md:grid-cols-[13rem_1fr_auto] md:items-start">
      <div>
        <p className="text-soft">{formatDate(report.exam_date)}</p>
        <h2>{CLASS_NAMES[report.label]}</h2>
        <p className="text-soft">{formatProbability(report.confidence)} confidence</p>
      </div>
      <dl className="grid gap-x-8 gap-y-1 lg:grid-cols-2">
        {facts.map(([name, value]) => (
          <div key={name} className="grid grid-cols-[9.4rem_1fr]">
            <dt className="text-soft">{name}</dt>
            <dd className="min-w-0 break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-2">
        <DownloadButton
          load={() => getSavedReport(report.id)}
          name={`neuroscandx-report-${report.id}.pdf`}
          title={`Download report ${report.id}`}
          className="btn btn-quiet btn-small"
        />
      </div>
    </li>
  );
}
