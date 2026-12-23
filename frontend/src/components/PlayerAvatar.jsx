import { useState } from "react";

export function PlayerAvatar({ name, photoUrl, className = "player-avatar" }) {
  const [failedUrl, setFailedUrl] = useState("");
  const initials = name?.trim().charAt(0)?.toUpperCase() || "?";

  if (photoUrl && failedUrl !== photoUrl) {
    return (
      <img
        className={className}
        src={photoUrl}
        alt={name || "Player"}
        onError={() => setFailedUrl(photoUrl)}
      />
    );
  }

  return <span className={`${className} player-avatar-fallback`} aria-hidden="true">{initials}</span>;
}
