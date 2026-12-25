import Problem from "../components/Problem.jsx";
import { ROLE_NAMES } from "../format.js";
import { useSubmit } from "../hooks/useSubmit.js";

function describe({ status, clinic }) {
  if (status === "rejected") {
    return ["Your account was not approved", "Contact the site's admin if you think this is wrong."];
  }
  if (status === "approved" && clinic?.status === "rejected") {
    return ["Your clinic was not approved", "Contact the site's admin if you think this is wrong."];
  }
  if (status === "approved") {
    return ["Your clinic is waiting for approval", "You are approved. An admin still has to check your clinic."];
  }
  return [
    "Your account is waiting for approval",
    "An admin will check these details. Until then you can read about the model and see your own history.",
  ];
}

export default function WaitingPage({ account, onRefresh }) {
  const { submit, isBusy, problem } = useSubmit(onRefresh);
  const [title, text] = describe(account);
  return (
    <div className="px-4 py-10 lg:py-16">
      <div className="mx-auto grid max-w-[620px] gap-5 bg-panel p-6 sm:p-8">
        <h1>{title}</h1>
        <p className="text-soft">{text}</p>
        <div>
          <p>
            <b>{account.name}</b>, {ROLE_NAMES[account.role].toLowerCase()}
          </p>
          <p className="text-soft">
            {account.institution}, ID {account.id_number}
          </p>
          {account.clinic && <p className="text-soft">Clinic: {account.clinic.name}</p>}
        </div>
        <Problem>{problem}</Problem>
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn" disabled={isBusy} onClick={submit}>
            Check again
          </button>
          <a href="#/about" className="btn btn-quiet">
            About NeuroScanDX
          </a>
        </div>
      </div>
    </div>
  );
}
