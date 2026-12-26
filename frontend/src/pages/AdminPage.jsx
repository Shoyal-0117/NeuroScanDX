import { useCallback, useState } from "react";
import { getClinics, getUsers, review } from "../api/client.js";
import LogTable from "../components/LogTable.jsx";
import Page from "../components/Page.jsx";
import Problem from "../components/Problem.jsx";
import Status from "../components/Status.jsx";
import Table from "../components/Table.jsx";
import { formatDate, ROLE_NAMES } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import { useSubmit } from "../hooks/useSubmit.js";

const isWaiting = (item) => item.status === "pending";

export default function AdminPage({ ownId }) {
  const [tab, setTab] = useState("approvals");
  const load = useCallback(async () => {
    const [users, clinics] = await Promise.all([getUsers(), getClinics()]);
    return { users, clinics };
  }, []);
  const { data, problem, reload } = useLoad(load);
  const { users = [], clinics = [] } = data ?? {};
  const waiting = [...users, ...clinics].filter(isWaiting).length;

  const tabs = [
    ["approvals", `Approvals (${waiting})`],
    ["people", "Accounts"],
    ["clinics", "Clinics"],
    ["log", "Usage log"],
  ];
  return (
    <Page title="Admin">
      <div className="mb-6 flex overflow-x-auto max-[375px]:flex-wrap border-b border-line">
        {tabs.map(([name, title]) => (
          <button
            key={name}
            type="button"
            aria-pressed={tab === name}
            className="cursor-pointer px-2 py-2.5 text-base whitespace-nowrap text-soft -outline-offset-3 aria-pressed:font-bold aria-pressed:text-ink aria-pressed:shadow-[inset_0_-3px_var(--color-action)] sm:px-4 sm:text-[17px]"
            onClick={() => setTab(name)}
          >
            {title}
          </button>
        ))}
      </div>
      <Problem>{problem}</Problem>
      {!data && !problem && <p className="text-soft">Loading.</p>}
      {data && tab === "approvals" && (
        <>
          <h2 className="mb-3">People</h2>
          <People users={users.filter(isWaiting)} onChange={reload} empty="Nobody is waiting." />
          <h2 className="mt-10 mb-3">Clinics</h2>
          <Clinics
            clinics={clinics.filter(isWaiting)}
            onChange={reload}
            empty="No clinic is waiting."
          />
          <p className="mt-5 text-soft">
            Check each number on the medical council or college website before you approve.
          </p>
        </>
      )}
      {data && tab === "people" && (
        <People users={users} ownId={ownId} onChange={reload} showStatus />
      )}
      {data && tab === "clinics" && (
        <Clinics
          clinics={clinics}
          onChange={reload}
          showStatus
          empty="No clinic has registered yet."
        />
      )}
      {tab === "log" && <LogTable path="/admin/log" show={["Who", "Role", "Clinic"]} />}
    </Page>
  );
}

function People({ users, ownId, onChange, showStatus, empty }) {
  const rows = users.map((user) => ({
    id: user.id,
    cells: [
      user.name,
      ROLE_NAMES[user.role],
      user.id_number,
      user.institution,
      user.clinic?.name,
      ...(showStatus ? [<Status key="status" value={user.status} />] : []),
      user.id === ownId ? null : (
        <ReviewButtons key="buttons" kind="users" item={user} onChange={onChange} />
      ),
    ],
  }));
  const status = showStatus ? ["Status"] : [];
  const columns = ["Name", "Role", "ID to check", "College or workplace", "Clinic", ...status, ""];
  return <Table label="People" columns={columns} rows={rows} empty={empty} />;
}

function Clinics({ clinics, onChange, showStatus, empty }) {
  const rows = clinics.map((clinic) => ({
    id: clinic.id,
    cells: [
      clinic.name,
      clinic.registration_number,
      clinic.registered_by,
      formatDate(clinic.created_at),
      ...(showStatus ? [<Status key="status" value={clinic.status} />] : []),
      <ReviewButtons key="buttons" kind="clinics" item={clinic} onChange={onChange} />,
    ],
  }));
  const status = showStatus ? ["Status"] : [];
  const columns = ["Name", "Registration number", "Registered by", "Date", ...status, ""];
  return <Table label="Clinics" columns={columns} rows={rows} empty={empty} />;
}

/** Approve someone who waits or is blocked. Reject someone who waits, or block them later. */
function ReviewButtons({ kind, item, onChange }) {
  const useReview = (status) =>
    useSubmit(async () => {
      await review(kind, item.id, status);
      await onChange();
    });
  const approve = useReview("approved");
  const reject = useReview("rejected");
  const isBusy = approve.isBusy || reject.isBusy;
  return (
    <>
      <span className="flex flex-wrap gap-2">
        {item.status !== "approved" && (
          <button
            type="button"
            className="btn btn-small"
            aria-label={`Approve ${item.name}`}
            disabled={isBusy}
            onClick={approve.submit}
          >
            Approve
          </button>
        )}
        {item.status !== "rejected" && (
          <button
            type="button"
            className="btn btn-quiet btn-small"
            aria-label={`${isWaiting(item) ? "Reject" : "Block"} ${item.name}`}
            disabled={isBusy}
            onClick={reject.submit}
          >
            {isWaiting(item) ? "Reject" : "Block"}
          </button>
        )}
      </span>
      <Problem>{approve.problem ?? reject.problem}</Problem>
    </>
  );
}
