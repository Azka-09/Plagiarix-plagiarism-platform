import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AgentPipeline } from "../components/AgentPipeline";
import { AIIndicatorPanel, HighlightedText } from "../components/Evidence";
import { FileDropzone } from "../components/FileDropzone";
import type { AgentState, PassageMatch } from "../types/api";

describe("AgentPipeline", () => {
  it("shows each agent with its real status", () => {
    const agents: AgentState[] = [
      { agent: "supervisor", status: "completed", current_task: "Routing", tasks: 0, duration_ms: 20 },
      { agent: "document", status: "running", current_task: "embedding_generation_tool: a.txt", tasks: 3, duration_ms: 0 },
      { agent: "code", status: "skipped", current_task: null, tasks: 0, duration_ms: 0 },
      { agent: "integrity", status: "pending", current_task: null, tasks: 0, duration_ms: 0 },
    ];
    render(<AgentPipeline agents={agents} />);
    expect(screen.getByTestId("agent-document")).toHaveTextContent("Running");
    expect(screen.getByTestId("agent-document")).toHaveTextContent("embedding_generation_tool");
    expect(screen.getByTestId("agent-code")).toHaveTextContent("Skipped");
    expect(screen.getByTestId("agent-integrity")).toHaveTextContent("Pending");
  });
});

describe("HighlightedText", () => {
  it("highlights matched spans and reports selection", async () => {
    const match = { match_type: "cross_lingual", query_span: [0, 5], source_span: [0, 3], id: 7 } as unknown as PassageMatch;
    const onSelect = vi.fn();
    render(<HighlightedText text="Hello world" language="en" matches={[match]} side="query" onSelect={onSelect} />);
    const mark = screen.getByTestId("match-highlight");
    expect(mark).toHaveTextContent("Hello");
    await userEvent.click(mark);
    expect(onSelect).toHaveBeenCalledWith(7);
  });

  it("renders Urdu right-to-left", () => {
    const { container } = render(<HighlightedText text="مصنوعی ذہانت" language="ur" matches={[]} side="query" />);
    expect(container.firstChild).toHaveAttribute("dir", "rtl");
  });
});

describe("AIIndicatorPanel", () => {
  it("states the verdict and limitations without probabilities", () => {
    render(
      <AIIndicatorPanel
        ai={{ verdict: "inconclusive", signals: [], triggered: 0, evaluated: 0, word_count: 40, reason: "Too short.", limitations: ["Not proof."] }}
      />,
    );
    expect(screen.getByText("Inconclusive result")).toBeInTheDocument();
    expect(screen.getByText("Not proof.")).toBeInTheDocument();
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();
  });
});

describe("FileDropzone", () => {
  it("adds valid files and reports rejected ones", async () => {
    const onChange = vi.fn();
    const onReject = vi.fn();
    render(<FileDropzone files={[]} onChange={onChange} accept={[".txt"]} maxFiles={5} maxMb={1} onReject={onReject} />);
    const input = screen.getByTestId("file-input") as HTMLInputElement;
    await userEvent.upload(input, [new File(["abc"], "essay.txt"), new File(["x"], "virus.exe")], { applyAccept: false });
    expect(onChange).toHaveBeenCalledWith([expect.objectContaining({ name: "essay.txt" })]);
    expect(onReject).toHaveBeenCalledWith(expect.stringContaining("virus.exe"));
  });
});
