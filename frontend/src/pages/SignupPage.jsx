import { useState } from "react";
import { signUp } from "../api/client.js";
import { Choice, Field } from "../components/Field.jsx";
import Problem from "../components/Problem.jsx";
import { useSubmit } from "../hooks/useSubmit.js";

const ROLES = [
  ["doctor", "Doctor"],
  ["radiologist", "Radiologist"],
  ["student", "Medical student"],
];
const CLINIC_OPTIONS = [
  ["none", "No clinic"],
  ["join", "Join with a code"],
  ["new", "Register a clinic"],
];
const EMPTY = {
  role: "doctor",
  name: "",
  email: "",
  id_number: "",
  institution: "",
  password: "",
  clinic_code: "",
  clinic_name: "",
  clinic_number: "",
};

export default function SignupPage({ onDone }) {
  const [form, setForm] = useState(EMPTY);
  const [clinic, setClinic] = useState("none");
  const set = (name, value) => setForm((old) => ({ ...old, [name]: value }));
  const bind = (name) => ({
    value: form[name],
    onChange: (event) => set(name, event.target.value),
  });

  const { submit, isBusy, problem } = useSubmit(async () => {
    const { clinic_code, clinic_name, clinic_number, ...person } = form;
    const account = await signUp({
      ...person,
      clinic_code: clinic === "join" ? clinic_code : null,
      new_clinic:
        clinic === "new" ? { name: clinic_name, registration_number: clinic_number } : null,
    });
    onDone(account);
  });

  const isStudent = form.role === "student";
  return (
    <div className="mx-auto grid w-full max-w-[1180px] items-start gap-7 px-4 py-7 lg:grid-cols-[1fr_1.35fr] lg:gap-14 lg:px-6 lg:py-10">
      <div>
        <h1>Create an account</h1>
        <p className="mt-3.5 max-w-prose text-soft">
          An admin checks every new account by hand. You can log in right away, and analyze scans
          once you're approved.
        </p>
        <p className="mt-3.5">
          Already registered?{" "}
          <a href="#/login" className="text-link">
            Log in
          </a>
        </p>
      </div>
      <form onSubmit={submit} className="grid min-w-0 gap-5 bg-panel p-5 sm:p-8">
        <Choice
          legend="I am a"
          name="role"
          options={ROLES}
          value={form.role}
          onChange={(role) => set("role", role)}
        />
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Full name" autoComplete="name" minLength={2} maxLength={80} {...bind("name")} />
          <Field label="Email" type="email" autoComplete="email" {...bind("email")} />
          <Field
            label={isStudent ? "College ID number" : "Medical registration number"}
            minLength={3}
            maxLength={60}
            {...bind("id_number")}
          />
          <Field
            label={isStudent ? "College name" : "Hospital or workplace"}
            autoComplete="organization"
            minLength={2}
            maxLength={120}
            {...bind("institution")}
          />
        </div>
        <Field
          label="Password"
          hint="at least 10 characters"
          type="password"
          autoComplete="new-password"
          minLength={10}
          maxLength={128}
          {...bind("password")}
        />
        <Choice
          legend="Clinic"
          hint="optional"
          name="clinic"
          options={CLINIC_OPTIONS}
          value={clinic}
          onChange={setClinic}
        />
        {clinic === "join" && (
          <Field
            label="Clinic code"
            hint="your clinic manager has it"
            autoComplete="off"
            maxLength={20}
            {...bind("clinic_code")}
          />
        )}
        {clinic === "new" && (
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Clinic name" minLength={2} maxLength={120} {...bind("clinic_name")} />
            <Field
              label="Clinic registration number"
              minLength={3}
              maxLength={60}
              {...bind("clinic_number")}
            />
          </div>
        )}
        <Problem>{problem}</Problem>
        <button type="submit" className="btn" disabled={isBusy}>
          {isBusy ? "Creating account" : "Create account"}
        </button>
      </form>
    </div>
  );
}
