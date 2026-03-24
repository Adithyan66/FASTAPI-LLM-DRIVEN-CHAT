import { useState } from "react";
import ChatBox from "./components/ChatBox";
import { sendMessage, resetSession } from "./services/api";
import "./styles.css";

function App() {
  const [messages, setMessages] = useState([
    { text: "Hello! I can help you add a new user. Please provide the details or just say hi to get started.", sender: "bot" },
  ]);
  const [options, setOptions] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSend = async (message) => {
    setMessages((prev) => [...prev, { text: message, sender: "user" }]);
    setOptions(null);
    setLoading(true);

    try {
      const data = await sendMessage(message);

      const botMessage = {
        text: data.message,
        sender: "bot",
        collected: data.collected || null,
      };

      setMessages((prev) => [...prev, botMessage]);

      if (data.options && data.options.length > 0) {
        setOptions(data.options);
      } else {
        setOptions(null);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { text: "Something went wrong. Please try again.", sender: "bot" },
      ]);
      setOptions(null);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async () => {
    await resetSession();
    setMessages([
      { text: "Session reset. Let's start fresh!", sender: "bot" },
    ]);
    setOptions(null);
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>User Registration Chat</h1>
        <button className="reset-btn" onClick={handleReset}>
          Reset
        </button>
      </header>
      <ChatBox
        messages={messages}
        options={options}
        loading={loading}
        onSend={handleSend}
      />
    </div>
  );
}

export default App;
