const { spawnSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const path = require("node:path");

const [doc, command, blockId, contentPath] = process.argv.slice(2);

if (!doc || !command || !contentPath) {
  console.error(
    "Usage: node scripts/lark_doc_update_from_file.js <doc> <command> <block_id_or_dash> <content_file>",
  );
  process.exit(2);
}

const content = readFileSync(path.resolve(contentPath), "utf8");
const cliScript =
  "C:\\Users\\32530\\AppData\\Roaming\\npm\\node_modules\\@larksuite\\cli\\scripts\\run.js";

const args = [
  cliScript,
  "docs",
  "+update",
  "--api-version",
  "v2",
  "--doc",
  doc,
  "--command",
  command,
  "--content",
  content,
  "--as",
  "user",
];

if (blockId && blockId !== "-") {
  args.splice(args.indexOf("--content"), 0, "--block-id", blockId);
}

const result = spawnSync(process.execPath, args, {
  encoding: "utf8",
  stdio: "inherit",
});

process.exit(result.status ?? 1);
