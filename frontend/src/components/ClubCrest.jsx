import { useState } from "react";

export function ClubCrest({ club, className, badgeClassName = "club-badge" }) {
  const [failedUrl, setFailedUrl] = useState("");

  if (club.logo_url && failedUrl !== club.logo_url) {
    return (
      <img
        className={className}
        src={club.logo_url}
        alt={`${club.name} crest`}
        onError={() => setFailedUrl(club.logo_url)}
      />
    );
  }

  return <span className={badgeClassName} aria-hidden="true">{club.code?.slice(0, 3) || "PL"}</span>;
}
