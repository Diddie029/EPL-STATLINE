import { useEffect } from "react";
import { CheckCircle2, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function AuthNotice() {
  const { notice, clearNotice } = useAuth();

  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(clearNotice, 5200);
    return () => window.clearTimeout(timer);
  }, [notice, clearNotice]);

  if (!notice) return null;
  return (
    <div className="app-toast" role="status" aria-live="polite">
      <span className="app-toast-icon"><CheckCircle2 size={20} aria-hidden="true" /></span>
      <span>{notice.message}</span>
      <button className="app-toast-dismiss" type="button" aria-label="Dismiss notification" onClick={clearNotice}>
        <X size={17} aria-hidden="true" />
      </button>
    </div>
  );
}
