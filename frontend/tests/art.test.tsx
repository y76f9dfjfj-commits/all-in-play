// @vitest-environment jsdom
import { describe, it, expect } from "vitest";
import { render } from "@testing-library/react";
import { SymbolCard, Avatar } from "../src/art";
describe("Понятные обозначения", () => {
  it("значок и подпись", () => {
    const { container } = render(<SymbolCard name="Кот" />);
    expect(container.textContent).toContain("Кот");
    expect(container.querySelector("svg")).toBeTruthy();
  });
  it("восемь аватаров", () => {
    expect(
      new Set(
        Array.from(
          { length: 8 },
          (_, n) => render(<Avatar n={n} />).container.innerHTML,
        ),
      ).size,
    ).toBe(8);
  });
});
