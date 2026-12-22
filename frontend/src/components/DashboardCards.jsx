export function StatCard({ label, value, detail, icon: Icon, accent }) {
  return (
    <article className="stat-card">
      <div className="stat-card-top">
        <span>{label}</span>
        {Icon && <Icon size={19} color={accent || "currentColor"} />}
      </div>
      <strong>{value}</strong>
      {detail && <small>{detail}</small>}
    </article>
  );
}

export function Panel({ title, action, children, className = "" }) {
  return (
    <section className={`panel ${className}`}>
      <header className="panel-header">
        <h2>{title}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
