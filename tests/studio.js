// Runs the solver of the studio page outside a browser: maps in, designs out (see test_studio.py).
const {readFileSync} = require("node:fs");
const core = readFileSync(process.argv[2], "utf8").match(/<script id="core">([\s\S]*?)<\/script>/)[1];
const names = "design, summarize, pythonFile, juliaFile, smallestShare, quantile, linearToUcs, linearize, seenAs, pythonNumber, sha256, Refused";
const studio = new Function(`${core}; return {${names}};`)();
const {specs, colors, numbers} = JSON.parse(readFileSync(0, "utf8"));
const maps = specs.map(spec => {
  try {
    const map = studio.design(spec), again = studio.design(spec, map.solution, false);
    const flipped = spec.family === "sequential" && studio.design({...spec, reversed: true}, map.solution, false);
    return {flipped: flipped && {python: studio.pythonFile(flipped.recipe), julia: studio.juliaFile("mine", flipped)}, python: studio.pythonFile(map.recipe), again: studio.pythonFile(again.recipe), julia: studio.juliaFile("mine", map), warnings: studio.summarize(map.warnings),
      change: studio.quantile(studio.smallestShare(map.recipe, "normal"), .5)};
  } catch (error) {
    if (!(error instanceof studio.Refused)) throw error;
    return {refused: error.message};
  }
});
console.log(JSON.stringify({maps, ucs: colors.map(c => studio.linearToUcs(c.map(studio.linearize))),
  seen: colors.map(c => studio.seenAs(c, "deutan-100")), numbers: numbers.map(studio.pythonNumber), hash: studio.sha256("huevat “studio” ".repeat(9))}));
