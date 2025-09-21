import React, { useState, useEffect } from "react";

/**
 * KeywordInput – Handles keyword submission to parent.
 * The parent (App) provides an `onSubmit` callback.
 * Accepts optional initialValue for controlled input.
 */
const KeywordInput = ({ onSubmit, initialValue = "" }) => {
  const [value, setValue] = useState(initialValue);
  const [isPureSearch, setIsPureSearch] = useState(false);

  useEffect(() => {
    setValue(initialValue);
  }, [initialValue]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!value.trim()) return;
    onSubmit({ keywords: value.trim(), pureSearch: isPureSearch });
  };

  return (
    <form onSubmit={handleSubmit} className="keyword-form">
      
      <div className="input-row">
        <input
          id="keywords"
          type="text"
          value={value}
          placeholder="es. animali, natura, emozioni"
          onChange={(e) => setValue(e.target.value)}
          className="keyword-input"
          autoFocus
        />
        <button type="submit" className="keyword-btn">
          Cerca
        </button>
      </div>
      <button
        type="button"
        className={`pure-search-button ${isPureSearch ? "active" : ""}`}
        onClick={() => setIsPureSearch(!isPureSearch)}
      >
        <span className="pure-search-light"></span>
        <span className="pure-search-text">🇮🇹 Cerca in Italiano</span>
      </button>
    </form>
  );
};

export default KeywordInput; 