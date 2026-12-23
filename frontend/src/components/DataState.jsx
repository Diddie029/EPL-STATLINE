export function LoadingState({ label = "Loading..." }) {
  return <div className="loading-state" role="status">{label}</div>;
}

export function EmptyState({ title = "No data available", children }) {
  return (
    <div className="empty-state" role="status">
      <strong>{title}</strong>
      {children && <span>{children}</span>}
    </div>
  );
}

export function ErrorState({ message }) {
  return <div className="error-state" role="alert">{message}</div>;
}
