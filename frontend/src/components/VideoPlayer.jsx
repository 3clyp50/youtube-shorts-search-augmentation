import React from "react";
import { FaHeart, FaTimes } from "react-icons/fa";
import "./VideoPlayer.css";

/**
 * VideoPlayer – Shows current YouTube Short with Save / Skip controls.
 */
const VideoPlayer = ({ video, onSave, onSkip }) => {
  if (!video) return null;

  const { video_id, title } = video;

  return (
    <div className="video-player-container">
      <div className="video-embed-container">
        <iframe
          src={`https://www.youtube.com/embed/${video_id}?autoplay=1&mute=1`}
          title={title}
          frameBorder="0"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
          allowFullScreen
          className="video-iframe"
        ></iframe>
      </div>
      <div className="action-buttons">
        <button className="action-button skip" onClick={() => onSkip(video)}>
          <FaTimes />
        </button>
        <button className="action-button save" onClick={() => onSave(video)}>
          <FaHeart />
        </button>
      </div>
    </div>
  );
};

export default VideoPlayer; 