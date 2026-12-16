import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setConfigForTests } from "../config/env";
import { renderWithQueryClient } from "../test/utils";
import { getDemoAccess } from "../auth/demoAccess";
import DemoAccessSwitcher from "./DemoAccessSwitcher";

function stubHealth(authDisabled) {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ auth: { disabled: authDisabled } })),
      ),
  );
}

describe("DemoAccessSwitcher", () => {
  beforeEach(() => {
    setConfigForTests({ apiBaseUrl: "http://api.test/api/v1" });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it("offers the four access options when auth is disabled", async () => {
    stubHealth(true);
    renderWithQueryClient(<DemoAccessSwitcher />);

    const select = await screen.findByRole("combobox", { name: "Viewing as" });
    expect([...select.options].map((option) => option.textContent)).toEqual([
      "All sources",
      "Without EPA LMOP",
      "Without Waste Atlas",
      "Public sources only",
    ]);
  });

  it("saves the choice", async () => {
    stubHealth(true);
    const user = userEvent.setup();
    renderWithQueryClient(<DemoAccessSwitcher />);

    await user.selectOptions(
      await screen.findByRole("combobox", { name: "Viewing as" }),
      "Public sources only",
    );

    expect(getDemoAccess().key).toBe("public");
  });

  it("stays hidden when auth is enabled", async () => {
    stubHealth(false);
    renderWithQueryClient(<DemoAccessSwitcher />);

    await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });
});
