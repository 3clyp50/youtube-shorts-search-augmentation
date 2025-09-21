import React from "react";

/**
 * SavedVideosList – Displays saved videos with clickable URLs.
 */
const SavedVideosList = ({ videos }) => {
  if (!videos.length) return null;

  return (
    <div className="saved-list">
      <h2>Video salvati</h2>
      <ul>
        {videos.map(({ video_id, video_url }) => (
          <li key={video_id} style={{ marginBottom: "0.25rem" }}>
            <a href={video_url} target="_blank" rel="noopener noreferrer">
              {video_url}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default SavedVideosList; 