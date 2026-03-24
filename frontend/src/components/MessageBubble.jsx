function MessageBubble({ text, sender, collected }) {
  const isUser = sender === "user";

  return (
    <div className={`message-row ${isUser ? "user-row" : "bot-row"}`}>
      <div className={`message-bubble ${isUser ? "user-bubble" : "bot-bubble"}`}>
        <p className="message-text">{text}</p>
        {collected && Object.keys(collected).length > 0 && (
          <div className="collected-info">
            {Object.entries(collected).map(([key, value]) => (
              <span key={key} className="collected-tag">
                {key}: {value}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default MessageBubble;
