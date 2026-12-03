import ChatView from "@/components/ChatView";

// /chat starts a new chat. /chat/<id> opens a saved one. Both use the same view,
// so the first question of a new chat keeps streaming when the URL changes.
export default function ChatPage() {
  return <ChatView />;
}
