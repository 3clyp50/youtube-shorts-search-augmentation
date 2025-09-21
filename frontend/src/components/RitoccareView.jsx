import React, { useState, useRef, useEffect } from "react";
import axios from "axios";
import "./RitoccareView.css";
import EditorPanel from "./EditorPanel.jsx";
import VideoPreview from "./VideoPreview.jsx";

// Utility to decode HTML entities from titles, ensuring data is clean for display.
const decodeHtml = (html) => {
  if (!html) return '';
  const txt = document.createElement("textarea");
  txt.innerHTML = html;
  return txt.value;
};

const RitoccareView = ({ savedVideos, onDelete, backendUrl }) => {
  const [selected, setSelected] = useState(null); // {video_id, video_url, status}
  const [duration, setDuration] = useState(0);
  const [range, setRange] = useState([0, 10]);
  const [currentTime, setCurrentTime] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [playing, setPlaying] = useState(false);
  const playerRef = useRef(null);
  const [videos, setVideos] = useState(savedVideos);
  const [progressMap, setProgressMap] = useState({}); // {video_id: pct}

  useEffect(() => {
    setVideos(savedVideos);
  }, [savedVideos]);

  // Fetch saved videos at mount and then poll every 5s to refresh status
  useEffect(() => {
    const fetchSaved = async () => {
      try {
        const res = await axios.get(`${backendUrl}/saved-videos`);
        const vids = res.data;
        setVideos(vids);

        // Fetch progress for videos that are still processing (download or edit)
        const processingStates = ["DOWNLOADING", "EDITING"];
        const promises = vids
          .filter((v) => processingStates.includes(v.status))
          .map((v) =>
            axios
              .get(`${backendUrl}/progress/${v.video_id}`)
              .then((r) => ({ id: v.video_id, pct: r.data.progress, status: r.data.status }))
              .catch(() => null)
          );
        const results = await Promise.all(promises);
        const newMap = {};
        results.forEach((r) => {
          if (!r) return;
          newMap[r.id] = r.pct;
          // opportunistic: if backend already flipped status to DOWNLOADED but polling lagged
          if (r.status === "DOWNLOADED") {
            newMap[r.id] = 100;
          }
        });
        setProgressMap(newMap);
      } catch (_) {
        // ignore – network errors will be retried automatically
      }
    };

    fetchSaved();
    const id = setInterval(fetchSaved, 5000);
    return () => clearInterval(id);
  }, [backendUrl]);

  useEffect(() => {
    // Reset range when new video selected
    if (duration) setRange([0, Math.min(10, duration)]);
  }, [duration]);

  // Keep selected video reference in sync with latest status updates
  useEffect(() => {
    if (!selected) return;
    const updated = videos.find((v) => v.video_id === selected.video_id);
    if (updated && updated.status !== selected.status) {
      setSelected(updated);
    }
  }, [videos]);

  const handleConfirm = async () => {
    if (!selected) return;
    setSubmitting(true);
    try {
      await axios.post(`${backendUrl}/edit-video/${selected.video_id}`, {
        start: range[0],
        end: range[1],
      });
      alert("Edit job submitted.\nLa cucitura è partita!");
    } catch (err) {
      alert(err.response?.data?.detail || "Errore nell'invio della richiesta di editing.");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePlay = () => {
    setPlaying(true);
  };

  const handlePause = () => {
    setPlaying(false);
  };

  const handleStop = () => {
    setPlaying(false);
    if (playerRef.current) {
      playerRef.current.seekTo(range[0], "seconds");
    }
  };

  const handleDelete = async (videoId, event) => {
    event.stopPropagation();

    // If the deleted video is the one currently selected, deselect it.
    if (selected && selected.video_id === videoId) {
      setSelected(null);
    }

    try {
      await axios.delete(`${backendUrl}/api/video/${videoId}`);
      // Notify parent to update the global state
      onDelete(videoId);
    } catch (err) {
      console.error('Failed to delete video:', err);
      alert(`Failed to delete video ${videoId}. Please try again.`);
    }
  };

  return (
    <div className="container">
      <div className="editor-wrapper" style={{ display: 'flex', gap: '2rem', marginTop: '1rem' }}>

        {/* Sidebar Thumbnails */}
        {videos.length === 0 ? (
          <p style={{ width: '20%' }}>Nessun video salvato.</p>
        ) : (
          <div
            className={`video-grid sidebar`}
            style={{ cursor: 'default' }}
          >
            {videos.map((v) => {
              const isDownloaded = v.status === 'DOWNLOADED';
              const isEditing = v.status === 'EDITING';
              const isEdited = v.status === 'EDITED';
              const isReady = isDownloaded || isEdited;
              const progress = progressMap[v.video_id] || 0;

              return (
                <div
                  key={v.video_id}
                  className={`video-item ${selected?.video_id === v.video_id ? 'selected' : ''} ${!isReady ? 'pending' : ''}`}
                  onClick={() => {
                    if (isReady) {
                      setSelected(v);
                    }
                  }}
                >
                  <div className="video-thumbnail-container">
                    <img className="video-thumbnail" src={v.thumbnail} alt={v.title} />
                    {!isReady && (
                      <div className="video-overlay">
                        <span>{isEditing ? 'Editing…' : 'Download…'}</span>
                      </div>
                    )}
                  </div>
                  <div className="video-details">
                    <span className="video-title">{decodeHtml(v.title || v.video_id)}</span>
                    <button
                      className="sidebar-delete-button"
                      onClick={(e) => handleDelete(v.video_id, e)}
                      title="Elimina video"
                    >
                      <span>&#x1F5D1;</span>
                      <span>Elimina video</span>
                    </button>
                    {!isReady && (
                      <div className="video-progress">
                        <div className="progress-bar-background">
                          <div
                            className="progress-bar-foreground"
                            style={{ width: `${progress}%` }}
                          />
                        </div>
                        <span className="progress-percentage">{`${Math.floor(progress)}%`}</span>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Editor Area */}
        {selected && (selected.status === 'DOWNLOADED' || selected.status === 'EDITED') ? (
        <div className="editor-layout" style={{ flex: 1, display: 'flex', gap: '2rem', flexWrap: 'wrap' }}>
          <EditorPanel
            duration={duration}
            range={range}
            currentTime={currentTime}
            playing={playing}
            onPlay={handlePlay}
            onPause={handlePause}
            onStop={handleStop}
            onRangeChange={(val, seekTo) => {
              // Seek video preview to the moved handle for immediate feedback
              if (playerRef.current) playerRef.current.seekTo(seekTo, "seconds");
              setRange(val);
            }}
            onConfirm={handleConfirm}
            submitting={submitting}
          />

          <VideoPreview
            ref={playerRef}
            videoUrl={`${backendUrl}/videos/${selected.video_id}.mp4`}
            playing={playing}
            onDuration={(d) => setDuration(d)}
            onProgress={({ playedSeconds }) => {
              setCurrentTime(playedSeconds);
              // Loop playback strictly within selected range
              if (playedSeconds > range[1]) {
                if (playerRef.current) playerRef.current.seekTo(range[0], "seconds");
              }
            }}
          />
        </div>
        ) : (
          <div className="editor-placeholder" style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '2px dashed #ddd', borderRadius: '10px', padding: '2rem', minHeight: '400px' }}>
            <p style={{ color: '#888', textAlign: 'center' }}>
              Seleziona un video dalla barra laterale<br/>per iniziare a modificare.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default RitoccareView; 