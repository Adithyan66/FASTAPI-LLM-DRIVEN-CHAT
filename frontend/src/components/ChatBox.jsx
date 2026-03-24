import { useState, useRef, useEffect } from "react";
import MessageBubble from "./MessageBubble";
import Suggestions from "./Suggestions";

function ChatBox({ messages, options, loading, onSend }) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    inputRef.current?.focus();
  }, [loading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;
    onSend(input.trim());
    setInput("");
  };

  const handleSuggestionSelect = (option) => {
    if (loading) return;
    onSend(option);
  };

  return (
    <div className="chatbox">
      <div className="messages">
        {messages.map((msg, i) => (
          <MessageBubble
            key={i}
            text={msg.text}
            sender={msg.sender}
            collected={msg.collected}
          />
        ))}
        {loading && (
          <div className="message-row bot-row">
            <div className="message-bubble bot-bubble loading-bubble">
              <span className="dot" />
              <span className="dot" />
              <span className="dot" />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <Suggestions options={options} onSelect={handleSuggestionSelect} />

      <form className="input-area" onSubmit={handleSubmit}>
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a message..."
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}

export default ChatBox;
