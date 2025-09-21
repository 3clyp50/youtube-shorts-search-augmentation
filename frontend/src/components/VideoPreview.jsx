import React, { forwardRef } from "react";
import ReactPlayer from "react-player";

/**
 * VideoPreview – standalone container for video playback with controls.
 * @param {string} videoUrl – Absolute/relative URL of the video file.
 * @param {boolean} playing – Whether the video is currently playing.
 * @param {function} onDuration – callback(duration)
 * @param {function} onProgress – callback({ playedSeconds })
 */
const VideoPreview = forwardRef(({ videoUrl, playing, onDuration, onProgress }, playerRef) => {
  return (
    <div className="video-preview" style={{ width: "100%", maxWidth: 480 }}>
      <ReactPlayer
        ref={playerRef}
        url={videoUrl}
        playing={playing}
        controls
        width="100%"
        height="auto"
        progressInterval={100}
        onDuration={onDuration}
        onProgress={onProgress}
      />
    </div>
  );
});

export default VideoPreview; 