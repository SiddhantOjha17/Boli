"use client";

import { useConversation } from "@/lib/conversation/useConversation";
import { ErrorNote } from "./ErrorNote";
import { Home } from "./Home";
import { Need } from "./Need";
import { Result } from "./Result";
import { Workspace } from "./Workspace";

export function App() {
  const { state, controller } = useConversation();
  const { screen, reply, sessionId, languageId, layout, error, status } = state;
  const busy = status === "thinking";

  let body: React.ReactNode;
  if (screen === "home" || !reply || !sessionId || !languageId) {
    body = (
      <Home api={controller.api} busy={busy} onPick={(id) => void controller.chooseLanguage(id)} />
    );
  } else if (screen === "need") {
    body = (
      <Need
        api={controller.api}
        reply={reply}
        busy={busy}
        languageId={languageId}
        onText={(t) => void controller.sendText(t)}
        onUpload={(f) => void controller.uploadForm(f)}
        onChooseForm={(id) => void controller.chooseForm(id)}
        onReplay={() => void controller.replay()}
      />
    );
  } else if (screen === "result") {
    body = (
      <Result
        reply={reply}
        languageId={languageId}
        onRestart={() => void controller.restart()}
        onReplay={() => void controller.replay()}
      />
    );
  } else {
    body = (
      <Workspace
        api={controller.api}
        sessionId={sessionId}
        languageId={languageId}
        reply={reply}
        layout={layout}
        busy={busy}
        onText={(t) => void controller.sendText(t)}
        onChange={(id) => void controller.changeField(id)}
        onReplay={() => void controller.replay()}
        onRestart={() => void controller.restart()}
      />
    );
  }

  return (
    <>
      {error && <ErrorNote message={error} onDismiss={() => controller.dismissError()} />}
      {body}
    </>
  );
}
