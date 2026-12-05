import { useEffect, useState } from "react";
import { TOKEN_KEY } from "../services/api";
import { analysisApi } from "../services/endpoints";
import type { AnalysisStatus } from "../types/api";

const TERMINAL = new Set(["completed", "failed"]);

/**
 * Subscribes to the backend's Server-Sent Events stream for live agent status.
 * ``fetch`` is used instead of ``EventSource`` so the bearer token travels in a header.
 * Falls back to polling the status endpoint if streaming is unavailable.
 */
export function useAnalysisStream(submissionId: number, runKey = 0) {
  const [status, setStatus] = useState<AnalysisStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let pollTimer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      try {
        const next = await analysisApi.status(submissionId);
        setStatus(next);
        if (!TERMINAL.has(next.status)) pollTimer = setTimeout(poll, 1500);
      } catch {
        setError("Lost connection to the analysis service.");
      }
    };

    const stream = async () => {
      const base = import.meta.env.VITE_API_URL ?? "";
      const response = await fetch(`${base}/api/analysis/${submissionId}/events`, {
        headers: { Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY) ?? ""}` },
        signal: controller.signal,
      });
      if (!response.ok || !response.body) throw new Error("stream unavailable");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          const event = /^event: (\w+)/m.exec(frame)?.[1];
          const payload = /^data: (.*)$/m.exec(frame)?.[1];
          if (event === "status" && payload) setStatus(JSON.parse(payload) as AnalysisStatus);
        }
      }
    };

    stream().catch((err: unknown) => {
      if ((err as Error).name !== "AbortError") void poll();
    });

    return () => {
      controller.abort();
      clearTimeout(pollTimer);
    };
  }, [submissionId, runKey]);

  return { status, error };
}
