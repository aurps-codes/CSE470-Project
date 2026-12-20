import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import * as chatbotService from "../services/chatbotService";
import { colors } from "../styles/theme";

// Floating chat button (bottom-right) that opens the TutorNest helper chatbot (R12 / F12).
// It is shown to students, teachers and parents only.
const GREETING = "Hi! I can help you use TutorNest. Ask me about registering, OTP login, posting a request, homework and more.";

const chatStyles = {
  button: {
    position: "fixed",
    right: "20px",
    bottom: "20px",
    width: "56px",
    height: "56px",
    borderRadius: "50%",
    border: "none",
    background: colors.primary,
    color: "#ffffff",
    fontSize: "24px",
    cursor: "pointer",
    boxShadow: "0 6px 20px rgba(79, 70, 229, 0.4)",
    zIndex: 1000,
  },
  window: {
    position: "fixed",
    right: "20px",
    bottom: "88px",
    width: "340px",
    maxWidth: "calc(100vw - 40px)",
    height: "460px",
    maxHeight: "calc(100vh - 110px)",
    display: "flex",
    flexDirection: "column",
    background: "#ffffff",
    borderRadius: "16px",
    boxShadow: "0 10px 40px rgba(17, 24, 39, 0.25)",
    overflow: "hidden",
    zIndex: 1000,
    color: colors.text,
    fontSize: "14px",
  },
  header: {
    background: colors.primary,
    color: "#ffffff",
    padding: "12px 14px",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    fontWeight: "700",
  },
  headerButton: {
    background: "none",
    border: "none",
    color: "#ffffff",
    cursor: "pointer",
    fontSize: "12px",
    marginLeft: "10px",
  },
  messages: {
    flex: 1,
    overflowY: "auto",
    padding: "12px",
    background: "#f5f6fb",
  },
  bubble: {
    maxWidth: "85%",
    padding: "8px 12px",
    borderRadius: "12px",
    marginBottom: "8px",
    whiteSpace: "pre-wrap",
    wordBreak: "break-word",
    lineHeight: 1.4,
  },
  userBubble: { background: colors.primary, color: "#ffffff", marginLeft: "auto" },
  botBubble: { background: "#ffffff", border: "1px solid #e5e7eb" },
  form: {
    display: "flex",
    gap: "8px",
    padding: "10px",
    borderTop: "1px solid #e5e7eb",
  },
  input: {
    flex: 1,
    minWidth: 0,
    padding: "9px 12px",
    border: "1px solid " + colors.border,
    borderRadius: "10px",
    fontSize: "14px",
    outline: "none",
  },
  sendButton: {
    border: "none",
    background: colors.primary,
    color: "#ffffff",
    borderRadius: "10px",
    padding: "0 14px",
    fontWeight: "600",
    cursor: "pointer",
  },
  error: { color: colors.errorText, fontSize: "13px", marginBottom: "8px" },
};

export default function ChatWidget() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]); // { id, question, reply, timestamp }
  const [pending, setPending] = useState(""); // the question being answered right now
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [loadedFor, setLoadedFor] = useState(null); // user id whose history is in `messages`
  const bottomRef = useRef(null);

  const canChat = user && ["student", "teacher", "parent"].includes(user.role);
  const userId = canChat ? user.id : null;

  // Load the saved history the first time the window is opened (and again for a different user)
  useEffect(() => {
    if (!open || userId === null || loadedFor === userId) return;
    let ignore = false;
    chatbotService
      .getHistory()
      .then((history) => {
        if (ignore) return;
        setMessages(history);
        setLoadedFor(userId);
      })
      .catch((err) => {
        if (!ignore) setError(err.message);
      });
    return () => {
      ignore = true;
    };
  }, [open, userId, loadedFor]);

  // Keep the newest message in view
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages, pending, open]);

  if (!canChat) return null;

  // History of an earlier user (after a log out and log in) is never shown
  const shownMessages = loadedFor === userId ? messages : [];

  async function handleSend(event) {
    event.preventDefault();
    const question = text.trim();
    if (!question || pending) return;

    setText("");
    setError("");
    setPending(question);
    try {
      const message = await chatbotService.sendMessage(question);
      setMessages((current) => [...current, message]);
    } catch (err) {
      setError(err.message);
      setText(question); // let the user try again
    }
    setPending("");
  }

  async function handleClear() {
    try {
      await chatbotService.clearHistory();
      setMessages([]);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      {open && (
        <div style={chatStyles.window}>
          <div style={chatStyles.header}>
            <span>TutorNest Helper</span>
            <span>
              {shownMessages.length > 0 && (
                <button type="button" style={chatStyles.headerButton} onClick={handleClear}>
                  Clear
                </button>
              )}
              <button type="button" style={chatStyles.headerButton} onClick={() => setOpen(false)} aria-label="Close chat">
                ✕
              </button>
            </span>
          </div>

          <div style={chatStyles.messages}>
            <div style={{ ...chatStyles.bubble, ...chatStyles.botBubble }}>{GREETING}</div>
            {shownMessages.map((message) => (
              <div key={message.id}>
                <div style={{ ...chatStyles.bubble, ...chatStyles.userBubble }}>{message.question}</div>
                <div style={{ ...chatStyles.bubble, ...chatStyles.botBubble }}>{message.reply}</div>
              </div>
            ))}
            {pending && (
              <>
                <div style={{ ...chatStyles.bubble, ...chatStyles.userBubble }}>{pending}</div>
                <div style={{ ...chatStyles.bubble, ...chatStyles.botBubble, color: colors.muted }}>Typing...</div>
              </>
            )}
            {error && <div style={chatStyles.error}>{error}</div>}
            <div ref={bottomRef} />
          </div>

          <form style={chatStyles.form} onSubmit={handleSend}>
            <input
              style={chatStyles.input}
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Type your question"
              maxLength={500}
            />
            <button type="submit" style={chatStyles.sendButton} disabled={pending !== ""}>
              Send
            </button>
          </form>
        </div>
      )}

      <button type="button" style={chatStyles.button} onClick={() => setOpen(!open)} aria-label="Open chat">
        {open ? "✕" : "💬"}
      </button>
    </>
  );
}
