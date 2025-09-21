import React, { useRef } from "react";
import Slider from "rc-slider";
import "rc-slider/assets/index.css";

/**
 * Timeline – MVP component wrapping rc-slider for in/out trim.
 * For future evolution: replace with custom, zoomable multitrack timeline.
 */
const Timeline = ({ duration, range, onRangeChange, currentTime }) => {
  const prevRangeRef = useRef(range);

  /**
   * Handles simultaneous update of range and seeking logic.
   * Encapsulated here to keep higher-level components agnostic from rc-slider.
   */
  const handleChange = (val) => {
    const prev = prevRangeRef.current;
    const movedStart = Math.abs(val[0] - prev[0]) > Math.abs(val[1] - prev[1]);
    onRangeChange(val, movedStart ? val[0] : val[1]);
    prevRangeRef.current = val;
  };

  return (
    <div className="timeline-wrapper" style={{ position: "relative" }}>
      <Slider
        range
        min={0}
        max={Math.floor(duration)}
        value={range}
        allowCross={false}
        pushable={1}
        onChange={handleChange}
        trackStyle={[{ backgroundColor: "var(--accent)" }]}
        handleRender={renderHandle}
      />

      {/* playhead marker */}
      {duration > 0 && (
        <div
          className="playhead-marker"
          style={{ left: `${(currentTime / duration) * 100}%` }}
        />
      )}

      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
        <span>{range[0]}s</span>
        <span>{range[1]}s</span>
      </div>
    </div>
  );
};

const renderHandle = (node, props) => {
  return (
    <div {...node.props} className="rc-slider-handle">
      <div className="rc-slider-handle-grip" />
    </div>
  );
};

export default Timeline; 