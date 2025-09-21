import React, { useState } from "react";
import Timeline from "./Timeline.jsx";
import { FaPlay, FaPause, FaStop, FaAngleLeft, FaAngleRight } from "react-icons/fa";

/**
 * EditorPanel – Left side panel with tabbed editing controls.
 * Currently only the "Ritaglio" tab is functional (trim via Timeline).
 */
const TABS = [
  { id: "audio", label: "Audio" },
  { id: "ritaglio", label: "Ritaglia" },
  { id: "testo", label: "Testo" },
  { id: "ottim", label: "Ottimizzazioni" },
];

const EditorPanel = ({
  duration,
  range,
  currentTime,
  playing,
  onPlay,
  onPause,
  onStop,
  onRangeChange,
  onConfirm,
  submitting,
}) => {
  const [activeTab, setActiveTab] = useState("ritaglio");

  const handleSetIn = () => {
    onRangeChange([currentTime, range[1]], currentTime);
  };
  
  const handleSetOut = () => {
    onRangeChange([range[0], currentTime], currentTime);
  };

  return (
    <div className="editor-panel" style={{ minWidth: 300, maxWidth: 360 }}>
      {/* Tab Headers */}
      <nav className="editor-tabs" style={{ display: "flex", gap: 8, marginBottom: 12 }}>
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={activeTab === t.id ? "active" : ""}
            style={{ flex: 1 }}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {/* Player controls */}
      <div className="player-controls" style={{ display: "flex", gap: 8, marginBottom: 12, alignItems: 'center' }}>
        <button className="ctrl-btn" onClick={handleSetIn} aria-label="Set In">
          <FaAngleLeft /> Inizio
        </button>

        <button
          className={`ctrl-btn icon-btn play ${playing ? "active" : ""}`}
          aria-label="Play"
          onClick={onPlay}
          disabled={playing}
        >
          <FaPlay />
        </button>
        <button
          className={`ctrl-btn icon-btn pause ${!playing ? "active" : ""}`}
          aria-label="Pause"
          onClick={onPause}
        >
          <FaPause />
        </button>
        <button className="ctrl-btn icon-btn stop" aria-label="Stop" onClick={onStop}>
          <FaStop />
        </button>

        <button className="ctrl-btn" onClick={handleSetOut} aria-label="Set Out">
          Fine <FaAngleRight />
        </button>
      </div>

      {/* Tab Content */}
      {activeTab === "ritaglio" && (
        <>
          <Timeline
            duration={duration}
            range={range}
            currentTime={currentTime}
            onRangeChange={onRangeChange}
          />

          <p className="timeline-hint">
            Trascina i cursori o usa i pulsanti Inizio/Fine per definire il taglio.
          </p>

          <button
            style={{ marginTop: "1.2rem" }}
            disabled={submitting}
            onClick={onConfirm}
          >
            {submitting ? "Elaborazione..." : "Conferma Taglio"}
          </button>
        </>
      )}

      {activeTab !== "ritaglio" && (
        <p style={{ marginTop: 20, fontStyle: "italic" }}>
          Funzionalità in arrivo 🚧
        </p>
      )}
    </div>
  );
};

export default EditorPanel; 