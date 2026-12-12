import { useCallback, useEffect, useState } from "react";

// Loads a dashboard from the API. `reload` fetches it again after a change
// (e.g. after saving a post), without showing the loading screen again.
export default function useDashboard(fetchDashboard) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const reload = useCallback(() => {
    return fetchDashboard()
      .then((result) => {
        setData(result);
        setError("");
      })
      .catch((err) => setError(err.message));
  }, [fetchDashboard]);

  useEffect(() => {
    let ignore = false; // stops a slow, old answer from overwriting a newer one
    fetchDashboard()
      .then((result) => {
        if (!ignore) setData(result);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [fetchDashboard]);

  return { data, error, reload };
}
