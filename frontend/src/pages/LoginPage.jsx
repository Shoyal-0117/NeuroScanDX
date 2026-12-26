import { useState } from "react";
import { logIn } from "../api/client.js";
import { Field } from "../components/Field.jsx";
import Problem from "../components/Problem.jsx";
import { useSubmit } from "../hooks/useSubmit.js";

export default function LoginPage({ onDone }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { submit, isBusy, problem } = useSubmit(async () => {
    onDone(await logIn({ email, password }));
  });
  return (
    <div className="px-4 py-10 lg:py-16">
      <form onSubmit={submit} className="mx-auto grid max-w-md gap-5 bg-panel p-6 sm:p-8">
        <h1>Log in</h1>
        <Field
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <Field
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <Problem>{problem}</Problem>
        <button type="submit" className="btn" disabled={isBusy}>
          {isBusy ? "Logging in" : "Log in"}
        </button>
        <p className="text-soft">
          New here?{" "}
          <a href="#/signup" className="text-link">
            Create an account
          </a>
        </p>
      </form>
    </div>
  );
}
