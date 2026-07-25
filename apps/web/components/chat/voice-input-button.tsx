"use client";

import { useEffect, useRef, useState } from "react";

type RecognitionEvent = Event & {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
};

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
};

type RecognitionConstructor = new () => Recognition;

interface VoiceInputButtonProps {
  onTranscript: (text: string) => void;
  language?: "bn-BD" | "en-BD";
  disabled?: boolean;
}

export function VoiceInputButton({
  onTranscript,
  language = "bn-BD",
  disabled = false,
}: VoiceInputButtonProps) {
  const recognitionRef = useRef<Recognition | null>(null);
  const [listening, setListening] = useState(false);
  const [unsupported, setUnsupported] = useState(false);

  useEffect(
    () => () => {
      recognitionRef.current?.stop();
      recognitionRef.current = null;
    },
    [],
  );

  function listen() {
    const browserWindow = window as typeof window & {
      SpeechRecognition?: RecognitionConstructor;
      webkitSpeechRecognition?: RecognitionConstructor;
    };
    const Constructor =
      browserWindow.SpeechRecognition || browserWindow.webkitSpeechRecognition;
    if (!Constructor) {
      setUnsupported(true);
      return;
    }
    const recognition = new Constructor();
    recognitionRef.current = recognition;
    recognition.lang = language;
    recognition.interimResults = false;
    recognition.continuous = false;
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript?.trim();
      if (transcript) {
        onTranscript(transcript);
      }
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => {
      recognitionRef.current = null;
      setListening(false);
    };
    setListening(true);
    try {
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setListening(false);
    }
  }

  return (
    <button
      aria-pressed={listening}
      className="secondary-button"
      disabled={disabled || listening || unsupported}
      onClick={listen}
      title={
        unsupported
          ? "Voice recognition is not supported by this browser"
          : "Speak in Bangla or English"
      }
      type="button"
    >
      {unsupported
        ? "Voice unavailable"
        : listening
          ? "Listening…"
          : "Voice · বাংলা / English"}
    </button>
  );
}
