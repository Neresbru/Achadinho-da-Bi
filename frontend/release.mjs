import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const version = createHash("sha256")
  .update(readFileSync("dist/index.html"))
  .digest("hex");
writeFileSync(
  "dist/sw.js",
  readFileSync("dist/sw.js", "utf8").replace("__HUB_RELEASE__", version),
);
