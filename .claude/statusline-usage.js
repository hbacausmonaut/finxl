#!/usr/bin/env node
// Claude Code status line for item 7 (PARSER_PLAN "Reading usage").
// Claude Code pipes session JSON on stdin; the rate_limits block carries the 5-hour and
// 7-day usage. Each update writes .claude/usage.json (next to this script) so the session
// can check its budget before starting a chunk, and prints a short line.
const fs = require("fs");
const path = require("path");

let raw = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (c) => (raw += c));
process.stdin.on("end", () => {
  let data = {};
  try {
    data = JSON.parse(raw || "{}");
  } catch {
    /* not JSON: print what we can */
  }
  const rl = data.rate_limits || {};
  const five = rl.five_hour || {};
  const seven = rl.seven_day || {};
  const num = (v) => (typeof v === "number" && isFinite(v) ? v : null);
  const out = {
    five_hour_pct: num(five.used_percentage),
    five_hour_resets_at: num(five.resets_at),
    seven_day_pct: num(seven.used_percentage),
    seven_day_resets_at: num(seven.resets_at),
    written_at: Math.floor(Date.now() / 1000),
  };
  if (out.five_hour_pct !== null || out.seven_day_pct !== null) {
    try {
      const file = path.join(__dirname, "usage.json");
      fs.writeFileSync(file + ".tmp", JSON.stringify(out, null, 1));
      fs.renameSync(file + ".tmp", file);
    } catch {
      /* never break the status line over a write error */
    }
  }
  const pct = (v) => (v === null ? "?" : `${Math.round(v)}%`);
  const model = (data.model && data.model.display_name) || "";
  process.stdout.write(`${model ? model + " · " : ""}5h ${pct(out.five_hour_pct)} · 7d ${pct(out.seven_day_pct)}`);
});
