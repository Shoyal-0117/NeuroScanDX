import { useCallback, useEffect, useState } from "react";

/** Load data for a page. Returns the data, a problem message, and a function to load it again. */
export function useLoad(load) {
  const [state, setState] = useState({ data: null, problem: null });

  const reload = useCallback(async () => {
    try {
      setState({ data: await load(), problem: null });
    } catch (error) {
      setState((old) => ({ ...old, problem: error.message }));
    }
  }, [load]);

  useEffect(() => {
    reload();
  }, [reload]);

  return { ...state, reload };
}
