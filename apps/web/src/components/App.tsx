"use client";

import { useConversation } from "@/lib/conversation/useConversation";
import { ErrorBanner } from "./ErrorBanner";
import { LanguagePicker } from "./LanguagePicker";
import { NeedScreen } from "./NeedScreen";
import { ResultScreen } from "./ResultScreen";
import { TalkScreen } from "./TalkScreen";

export function App() {
  const { state, level, controller } = useConversation();
  const { screen, status, reply, error, heard } = state;
  const banner = error ? (
    <ErrorBanner message={error} onDismiss={() => controller.dismissError()} />
  ) : null;

  if (screen === "language" || !reply) {
    return (
      <>
        {banner}
        <LanguagePicker
          busy={status === "thinking"}
          onPick={(id) => void controller.chooseLanguage(id)}
        />
      </>
    );
  }

  if (screen === "result") {
    return (
      <ResultScreen
        reply={reply}
        onRestart={() => void controller.restart()}
        onReplay={() => void controller.replay()}
      />
    );
  }

  return (
    <>
      {banner}
      {screen === "need" ? (
        <NeedScreen
          reply={reply}
          status={status}
          level={level}
          onMic={() => void controller.toggleMic()}
          onUpload={(file) => void controller.uploadForm(file)}
          onChooseForm={(id) => void controller.chooseForm(id)}
          onText={(text) => void controller.sendText(text)}
          onReplay={() => void controller.replay()}
        />
      ) : (
        <TalkScreen
          sessionId={state.sessionId ?? ""}
          reply={reply}
          heard={heard}
          status={status}
          level={level}
          onMic={() => void controller.toggleMic()}
          onText={(text) => void controller.sendText(text)}
          onReplay={() => void controller.replay()}
        />
      )}
    </>
  );
}
