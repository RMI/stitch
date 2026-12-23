import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import SourceBoxes from "./SourceBoxes";
import { SOURCES, SOURCE_ABBREVIATIONS } from "../constants/sourceMeta";

describe("SourceBoxes", () => {
  it("shows an abbreviation per source, with the full name on hover", () => {
    render(<SourceBoxes sources={["gem", "wm"]} />);

    expect(screen.getByTitle("Woodmac")).toHaveTextContent(/^WM$/);
    expect(screen.getByTitle("GEM")).toHaveTextContent(/^GEM$/);
    // Same order as the percent bar, whatever order the API sends.
    expect(screen.getAllByRole("img").map((box) => box.textContent)).toEqual([
      "WM",
      "GEM",
    ]);
  });

  it("shows one box for sources it does not recognize", () => {
    render(<SourceBoxes sources={["gem", "new1", "new2"]} />);

    expect(screen.getByTitle("Source unavailable")).toHaveTextContent("?");
    expect(screen.getAllByRole("img")).toHaveLength(2);
  });

  it.each([[[]], [undefined]])(
    "says so when there are none (%j)",
    (sources) => {
      render(<SourceBoxes sources={sources} />);

      expect(screen.getByText("No source data")).toBeInTheDocument();
    },
  );

  it("has a 2-3 character abbreviation for every source", () => {
    for (const source of SOURCES) {
      expect(SOURCE_ABBREVIATIONS[source]).toMatch(/^[A-Z]{2,3}$/);
    }
  });
});
