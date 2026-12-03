// Read the answer stream. EventSource cannot send a POST with a cookie body, so this uses fetch.

import { request, type Source } from "./api";

export interface StreamHandlers {
  onText: (text: string) => void;
  onSources: (sources: Source[]) => void;
  onDone: (messageId: number) => void;
  onError: (code: string) => void;
}

type StreamEvent =
  | { type: "text"; text: string }
  | { type: "sources"; sources: Source[] }
  | { type: "done"; message_id: number }
  | { type: "error"; error: string };

export async function sendMessage(chatId: number, text: string, retry: boolean, handlers: StreamHandlers): Promise<void> {
  const res = await request(`/api/chats/${chatId}/messages`, {
    method: "POST",
    body: JSON.stringify({ text, retry }),
  });
  if (!res.body) throw new Error("no stream");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const raw of events) {
      if (!raw.startsWith("data: ")) continue;
      const event = JSON.parse(raw.slice(6)) as StreamEvent;
      if (event.type === "text") handlers.onText(event.text);
      else if (event.type === "sources") handlers.onSources(event.sources);
      else if (event.type === "done") handlers.onDone(event.message_id);
      else if (event.type === "error") handlers.onError(event.error);
    }
  }
}
