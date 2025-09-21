import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './HistoryView.css';

const HistoryView = ({ onClose }) => {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [playingVideoId, setPlayingVideoId] = useState(null);

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        setLoading(true);
        const response = await axios.get('http://localhost:8000/api/history');
        setHistory(response.data);
        setError(null);
      } catch (err) {
        setError('Failed to fetch video history. The server might be down.');
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchHistory();
  }, []);

  const handleDelete = async (videoId, event) => {
    event.stopPropagation(); // Prevent the link from being triggered
    event.preventDefault(); // Prevent default link behavior

    // Optimistic UI update
    const originalHistory = [...history];
    setHistory(history.filter((v) => v.video_id !== videoId));

    try {
      await axios.delete(`http://localhost:8000/api/video/${videoId}`);
    } catch (err) {
      console.error('Failed to delete video:', err);
      setError(`Failed to delete video ${videoId}. Please try again.`);
      // Revert on error
      setHistory(originalHistory);
    }
  };

  const openPlayer = (videoId) => {
    setPlayingVideoId(videoId);
  };

  const closePlayer = () => {
    setPlayingVideoId(null);
  };

  if (loading) {
    return <div className="history-container"><p>Loading history...</p></div>;
  }

  if (error) {
    return <div className="history-container"><p className="error-message">{error}</p></div>;
  }

  return (
    <div className="history-container">
      <div className="history-header">
        <h1>Video History</h1>
        <button onClick={onClose} className="back-button">
          &larr; Torna a Scegliere
        </button>
      </div>
      <p>A complete log of all videos you've reviewed.</p>
      <div className="history-grid">
        {history.map((video) => (
          <div
            key={video.video_id}
            className="history-card-link" // Re-using for similar pointer/style
            onClick={() => openPlayer(video.video_id)}
          >
            <div className="history-card">
              <img src={video.thumbnail} alt={video.title} className="history-thumbnail" />
              <div className="history-card-content">
                <h3 className="history-title">{video.title}</h3>
                <div className="history-meta">
                  <span className={`status-badge status-${video.status.toLowerCase()}`}>{video.status}</span>
                  <span className="history-timestamp">{new Date(video.timestamp).toLocaleString()}</span>
                </div>
              </div>
              <button
                className="delete-button"
                onClick={(e) => handleDelete(video.video_id, e)}
                title="Delete from history"
              >
                &#x1F5D1; {/* Trash can icon */}
              </button>
            </div>
          </div>
        ))}
      </div>

      {playingVideoId && (
        <div className="player-overlay" onClick={closePlayer}>
          <div className="player-container" onClick={(e) => e.stopPropagation()}>
            <button className="player-close-button" onClick={closePlayer}>
              &times;
            </button>
            <iframe
              src={`https://www.youtube.com/embed/${playingVideoId}?autoplay=1&rel=0`}
              title="YouTube video player"
              frameBorder="0"
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
              allowFullScreen
            ></iframe>
          </div>
        </div>
      )}
    </div>
  );
};

export default HistoryView; 