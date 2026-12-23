import { useEffect, useState } from "react";
import { api } from "../../services/api";

export function useFplGameweeks() {
  const [gameweeks, setGameweeks] = useState([]);
  const [selectedGameweek, setSelectedGameweek] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.get("/fpl/events")
      .then((response) => {
        if (!active) return;
        setGameweeks(response.items || []);
        setSelectedGameweek(response.selected_gameweek ? String(response.selected_gameweek) : "");
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return { gameweeks, selectedGameweek, setSelectedGameweek, loading, error };
}
