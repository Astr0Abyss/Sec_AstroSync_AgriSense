import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { VoiceInputButton } from "@/components/chat/voice-input-button";

afterEach(() => {
  cleanup();
  delete (window as typeof window & { webkitSpeechRecognition?: unknown })
    .webkitSpeechRecognition;
});

describe("VoiceInputButton", () => {
  it("reports unsupported browsers without changing farmer text", () => {
    const onTranscript = vi.fn();
    render(<VoiceInputButton onTranscript={onTranscript} />);

    fireEvent.click(screen.getByRole("button", { name: /Voice/ }));

    expect(screen.getByRole("button", { name: "Voice unavailable" })).toBeDisabled();
    expect(onTranscript).not.toHaveBeenCalled();
  });

  it("returns the final recognized transcript", () => {
    const onTranscript = vi.fn();
    class Recognition {
      lang = "";
      interimResults = false;
      continuous = false;
      onresult: ((event: Event & {
        results: ArrayLike<ArrayLike<{ transcript: string }>>;
      }) => void) | null = null;
      onerror: (() => void) | null = null;
      onend: (() => void) | null = null;

      start() {
        this.onresult?.({
          results: [[{ transcript: "আমার জমি দোআঁশ" }]],
        } as unknown as Event & {
          results: ArrayLike<ArrayLike<{ transcript: string }>>;
        });
        this.onend?.();
      }

      stop() {}
    }
    (window as typeof window & { webkitSpeechRecognition?: unknown })
      .webkitSpeechRecognition = Recognition;
    render(<VoiceInputButton onTranscript={onTranscript} />);

    fireEvent.click(screen.getByRole("button", { name: /Voice/ }));

    expect(onTranscript).toHaveBeenCalledWith("আমার জমি দোআঁশ");
  });
});
