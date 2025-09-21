import React, { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import axios from "axios";
import KeywordInput from "./components/KeywordInput.jsx";
import VideoPlayer from "./components/VideoPlayer.jsx";
import SavedVideosList from "./components/SavedVideosList.jsx";
import RitoccareView from "./components/RitoccareView.jsx";
import CreareView from "./components/CreareView.jsx";
import HistoryView from "./components/HistoryView.jsx";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8000";

const App = () => {
  const [keywords, setKeywords] = useState("");
  const [pureSearchEnabled, setPureSearchEnabled] = useState(false);
  const [currentVideo, setCurrentVideo] = useState(null);
  const [savedVideos, setSavedVideos] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [phase, setPhase] = useState("start"); // 'start' | 'searching'
  const [activeTab, setActiveTab] = useState("scegliere"); // tab management: scegliere | ritoccare | creare
  const [showHistory, setShowHistory] = useState(false);

  const fetchNextVideo = async (kw, pureSearch) => {
    setLoading(true);
    setError(null);
    try {
      const params = { keywords: kw };
      if (pureSearch) {
        params.pure_search = true;
      }
      const { data } = await axios.get(`${BACKEND_URL}/next-video`, { params });
      setCurrentVideo({ ...data, keywords: kw });
    } catch (err) {
      setError(err.response?.data?.detail || "Errore durante la ricerca del video.");
      setCurrentVideo(null);
    } finally {
      setLoading(false);
    }
  };

  const handleKeywordSubmit = ({ keywords: kw, pureSearch }) => {
    setKeywords(kw);
    setPureSearchEnabled(pureSearch);
    setPhase("searching");
    fetchNextVideo(kw, pureSearch);
  };

  const sendAction = async (video, action) => {
    await axios.post(`${BACKEND_URL}/video/${video.video_id}`, {
      status: action,
    });
  };

  const handleSave = async (video) => {
    await sendAction(video, "SAVED");
    setSavedVideos((prev) => [
      ...prev,
      {
        video_id: video.video_id,
        video_url: video.video_url,
        title: video.title,
        thumbnail: video.thumbnail,
        status: "DOWNLOADING",
      },
    ]);
    fetchNextVideo(keywords, pureSearchEnabled);
  };

  const handleSkip = async (video) => {
    await sendAction(video, "SKIPPED");
    fetchNextVideo(keywords, pureSearchEnabled);
  };

  const handleDeleteSavedVideo = (videoId) => {
    // Optimistically remove the video from the UI
    setSavedVideos(prev => prev.filter(v => v.video_id !== videoId));

    // No need to call the backend here if RitoccareView handles it,
    // but this structure allows for centralized state management.
    // The actual DELETE call will be in the component that owns the button.
  };

  const inputContainerVariants = {
    start: {
      boxShadow: "0 8px 32px rgba(0,0,0,0.10)",
      borderRadius: "16px",
      padding: "2.5rem 2rem 2rem 2rem",
    },
    searching: {
      boxShadow: "0 4px 16px rgba(0,0,0,0.07)",
      borderRadius: "12px",
      padding: "1.5rem 1.5rem 1rem 1.5rem",
    },
  };

  return (
    <div className="app">
      <nav className="tab-nav">
        <button
          className={activeTab === "scegliere" ? "active" : ""}
          onClick={() => setActiveTab("scegliere")}
        >
          Scegliere
        </button>
        <button
          className={activeTab === "ritoccare" ? "active" : ""}
          onClick={() => setActiveTab("ritoccare")}
        >
          Ritoccare
        </button>
        <button
          className={activeTab === "creare" ? "active" : ""}
          onClick={() => setActiveTab("creare")}
        >
          Creare
        </button>
      </nav>

      {activeTab === "scegliere" && (
        showHistory ? (
          <HistoryView onClose={() => setShowHistory(false)} />
        ) : (
          <div className={`container ${phase}-phase`}>
            <div className="scegliere-header">
              <motion.div
                className="input-container"
                layout
                variants={inputContainerVariants}
                animate={phase}
                transition={{
                  layout: { duration: 0.7, ease: "easeInOut" },
                  default: { duration: 0.7, ease: "easeInOut" },
                }}
              >
                <KeywordInput onSubmit={handleKeywordSubmit} initialValue={keywords} />
              </motion.div>
            </div>

            <AnimatePresence>
              {phase === "searching" && (
                <motion.div
                  className="results-container"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ delay: 0.2, duration: 0.7 }}
                >

                  {loading && <p>Caricamento in corso...</p>}
                  {error && <p style={{ color: "red" }}>{error}</p>}

                  <AnimatePresence mode="wait">
                    {currentVideo && (
                      <motion.div
                        key={currentVideo.video_id}
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        transition={{ duration: 0.7, ease: "easeInOut" }}
                        className="video-player-wrapper"
                      >
                        <VideoPlayer video={currentVideo} onSave={handleSave} onSkip={handleSkip} />
                      </motion.div>
                    )}
                  </AnimatePresence>
                  
                  <button className="history-button" onClick={() => setShowHistory(true)}>
                    Cronologia
                  </button>

                  <SavedVideosList videos={savedVideos} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )
      )}

      {activeTab === "ritoccare" && <RitoccareView savedVideos={savedVideos} onDelete={handleDeleteSavedVideo} backendUrl={BACKEND_URL} />}
      {activeTab === "creare" && <CreareView />}
    </div>
  );
};

export default App; 