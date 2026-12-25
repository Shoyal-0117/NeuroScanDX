import { useState } from "react";

/** Run an action from a form or a button, and keep its error message. */
export function useSubmit(action) {
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setIsBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      setProblem(error.message);
    } finally {
      setIsBusy(false);
    }
  }
  return { submit, isBusy, problem };
}
