import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../services/api";
import { EmptyState, ErrorState, LoadingState } from "../../components/DataState";

export function StatisticsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get("/premier-league/statistics?limit=10")
      .then(setData)
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Premier League</p><h1>Statistics</h1></div></div>
      {loading ? <LoadingState /> : error ? <ErrorState message={error} /> : data?.available ? (
        <div className="panel"><header className="panel-header"><h2>Top players by FPL total points</h2></header><div className="chart-wrap">
          <ResponsiveContainer width="100%" height={360}><BarChart data={data.items} margin={{ top: 20, right: 20, bottom: 70, left: 0 }}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" angle={-35} textAnchor="end" interval={0} /><YAxis /><Tooltip /><Bar dataKey="total_points" fill="var(--primary)" /></BarChart></ResponsiveContainer>
        </div></div>
      ) : <div className="panel"><EmptyState title="No supported statistics">FPL total points are unavailable until player records are synchronized.</EmptyState></div>}
    </div>
  );
}
