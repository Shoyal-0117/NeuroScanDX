import { useState } from "react";
import { addMachine, getMachines, removeMachine } from "../api/client.js";
import { formatTime } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import { useSubmit } from "../hooks/useSubmit.js";
import { Field } from "./Field.jsx";
import Problem from "./Problem.jsx";
import Table from "./Table.jsx";

/** Connect MRI machines, so that their scans arrive without anyone uploading them. */
export default function Machines() {
  const { data, problem: loadProblem, reload } = useLoad(getMachines);
  const [name, setName] = useState("");
  const add = useSubmit(async () => {
    await addMachine(name);
    setName("");
    await reload();
  });
  const [removeProblem, setRemoveProblem] = useState(null);

  async function remove(machine) {
    if (!window.confirm(`Disconnect ${machine.name}? It can no longer send scans.`)) return;
    try {
      await removeMachine(machine.id);
      setRemoveProblem(null);
      await reload();
    } catch (error) {
      setRemoveProblem(error.message);
    }
  }

  if (!data) return <Problem>{loadProblem}</Problem>;
  const rows = data.machines.map((machine) => ({
    id: machine.id,
    cells: [
      machine.name,
      <b key="receiver">{machine.receiver_name}</b>,
      machine.last_contact ? formatTime(machine.last_contact) : "Never",
      <button
        key="remove"
        type="button"
        className="btn btn-quiet btn-small"
        aria-label={`Disconnect ${machine.name}`}
        onClick={() => remove(machine)}
      >
        Disconnect
      </button>,
    ],
  }));
  return (
    <>
      <p className="mb-3 max-w-prose text-soft">
        {data.port
          ? `Enter three things in the machine's DICOM settings: this server's address in your network, port ${data.port}, and the receiver name (AE title) below. Keep the receiver name private. Anyone who has it can send scans to your clinic.`
          : "Receiving scans is switched off on this server. You can add machines now. They can send scans once the person who runs the server sets DICOM_PORT."}
      </p>
      <Problem>{loadProblem ?? removeProblem}</Problem>
      <Table
        label="MRI machines"
        columns={["Machine", "Receiver name", "Last contact", ""]}
        rows={rows}
        empty="No machine is connected."
      />
      <form className="mt-4 flex max-w-xl flex-wrap items-end gap-3" onSubmit={add.submit}>
        <div className="min-w-55 flex-1">
          <Field
            label="Machine name"
            minLength={2}
            maxLength={80}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <button type="submit" className="btn" disabled={add.isBusy}>
          Add machine
        </button>
      </form>
      <Problem>{add.problem}</Problem>
    </>
  );
}
