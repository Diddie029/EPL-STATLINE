export function PlaceholderPage({ title, description }) {
  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Premier League</p><h1>{title}</h1></div></div>
      <div className="panel"><div className="empty-state">{description}</div></div>
    </div>
  );
}
