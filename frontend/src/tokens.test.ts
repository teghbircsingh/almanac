import { readFileSync } from "node:fs";

const css = readFileSync("src/styles.css", "utf8");
const token = (name: string) => css.match(new RegExp(`--color-${name}: (#\\w{6})`))![1];

function luminance(hex: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(a: string, b: string) {
  const [hi, lo] = [luminance(token(a)), luminance(token(b))].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const surfaces = ["cream", "ivory", "card"];
test.each(
  ["ink", "muted", "accent", "positive", "negative", "gold"].flatMap((t) =>
    surfaces.map((s) => [t, s]),
  ),
)("%s text is readable on %s", (text, surface) => {
  expect(contrast(text, surface)).toBeGreaterThanOrEqual(4.5);
});
test.each(surfaces)("control borders are visible on %s", (surface) => {
  expect(contrast("control", surface)).toBeGreaterThanOrEqual(3);
});
test("button text is readable", () => {
  expect(contrast("card", "accent")).toBeGreaterThanOrEqual(4.5);
  expect(contrast("card", "accent-deep")).toBeGreaterThanOrEqual(4.5);
});
