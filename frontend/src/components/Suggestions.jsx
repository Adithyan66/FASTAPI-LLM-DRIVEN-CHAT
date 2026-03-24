function Suggestions({ options, onSelect }) {
  if (!options || options.length === 0) return null;

  return (
    <div className="suggestions">
      {options.map((option) => (
        <button
          key={option}
          className="suggestion-btn"
          onClick={() => onSelect(option)}
        >
          {option}
        </button>
      ))}
    </div>
  );
}

export default Suggestions;
