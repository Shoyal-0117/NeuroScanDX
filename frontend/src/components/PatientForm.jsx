import { useState } from "react";
import { getPatients, saveReport } from "../api/client.js";
import { useSubmit } from "../hooks/useSubmit.js";
import { Choice, Field } from "./Field.jsx";
import Problem from "./Problem.jsx";

const SEXES = [
  ["female", "Female"],
  ["male", "Male"],
  ["other", "Other"],
];
const EMPTY = {
  number: "",
  name: "",
  sex: "",
  age: "",
  weight_kg: "",
  conditions: "",
  referred_by: "",
  scan_date: "",
};

/** Start with what the MRI file says. A missing value becomes an empty box. */
const fillIn = (details) =>
  Object.fromEntries(
    Object.entries(EMPTY).map(([key, empty]) => [key, String(details?.[key] ?? empty)]),
  );

/** An empty box means "not given", which the server expects as null for numbers and dates. */
const toServer = (form) => ({
  ...form,
  age: form.age === "" ? null : Number(form.age),
  weight_kg: form.weight_kg === "" ? null : Number(form.weight_kg),
  scan_date: form.scan_date || null,
});

export default function PatientForm({ file, details, incomingId, onSaved }) {
  const [form, setForm] = useState(() => fillIn(details));
  const [known, setKnown] = useState(null); // a patient who already has this number
  const { submit, isBusy, problem } = useSubmit(async () =>
    onSaved(await saveReport(file, toServer(form), incomingId)),
  );
  const box = (key) => ({
    value: form[key],
    onChange: (event) => setForm({ ...form, [key]: event.target.value }),
  });

  async function findKnown() {
    const number = form.number.trim();
    if (!number) return setKnown(null);
    try {
      const { patients } = await getPatients(number, 1);
      const patient = patients.find((one) => one.number === number) ?? null;
      setKnown(patient);
      if (patient) {
        setForm((old) => ({ ...old, name: old.name || patient.name, sex: old.sex || patient.sex }));
      }
    } catch {
      setKnown(null); // only a convenience. Saving checks the number again
    }
  }

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <div>
        <h2>Save to a patient</h2>
        {details && (
          <p className="mt-1 text-soft">Filled in from the MRI file. Check it before you save.</p>
        )}
      </div>
      <Field label="Patient number" maxLength={60} {...box("number")} onBlur={findKnown} />
      {known && (
        <p className="border-l-6 border-action bg-raised px-4 py-3">
          {known.name} already has {known.reports} {known.reports === 1 ? "report" : "reports"}.
          This one will be added.
        </p>
      )}
      <Field label="Full name" minLength={2} maxLength={80} {...box("name")} />
      <Choice
        legend="Sex"
        hint="(optional)"
        name="sex"
        options={SEXES}
        value={form.sex}
        onChange={(sex) => setForm({ ...form, sex })}
      />
      <div className="grid grid-cols-2 gap-3">
        <Field label="Age" type="number" min={0} max={120} required={false} {...box("age")} />
        <Field
          label="Weight, kg"
          type="number"
          min={0.3}
          max={500}
          step="any"
          required={false}
          {...box("weight_kg")}
        />
      </div>
      <Field label="Scan date" type="date" required={false} {...box("scan_date")} />
      <Field
        label="Other conditions"
        hint="(optional)"
        multiline
        rows={2}
        maxLength={500}
        required={false}
        {...box("conditions")}
      />
      <Field
        label="Recommended by"
        hint="(optional)"
        maxLength={80}
        required={false}
        {...box("referred_by")}
      />
      <Problem>{problem}</Problem>
      <button type="submit" className="btn" disabled={isBusy}>
        {isBusy ? "Saving" : "Save report"}
      </button>
    </form>
  );
}
