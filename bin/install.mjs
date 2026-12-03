#!/usr/bin/env node

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline/promises";
import { fileURLToPath } from "node:url";

const SKILL_NAME = "folder-tidy";
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PACKAGE_ROOT = path.resolve(__dirname, "..");

const TARGET_DEFS = [
  {
    id: "gemini",
    label: "Antigravity / Gemini",
    paths: () => [path.join(os.homedir(), ".gemini", "config", "skills", SKILL_NAME)],
  },
  {
    id: "claude",
    label: "Claude Code (global)",
    paths: () => [path.join(os.homedir(), ".claude", "skills", SKILL_NAME)],
  },
  {
    id: "agents",
    label: "Universal / Agents (global)",
    paths: () => [path.join(os.homedir(), ".agents", "skills", SKILL_NAME)],
  },
  {
    id: "local",
    label: "Project-local (.claude/skills & .agents/skills)",
    paths: () => [
      path.join(process.cwd(), ".claude", "skills", SKILL_NAME),
      path.join(process.cwd(), ".agents", "skills", SKILL_NAME),
    ],
  },
];

function printHelp() {
  console.log(`
${SKILL_NAME} - Install the folder-tidy agent skill & scripts

Usage:
  npx github:akbarzaqi/${SKILL_NAME} [options]

Options:
  -t, --target <list>   Comma-separated targets: gemini, claude, agents, local, all
  -g, --global          Install to all global targets (gemini, claude, agents)
  -l, --local           Install to project-local (.claude/skills & .agents/skills)
  -f, --force           Overwrite existing installations without prompting
      --dry-run         Preview actions without modifying files
      --uninstall       Remove folder-tidy from the selected target(s)
  -h, --help            Show this help message

Examples:
  npx github:akbarzaqi/${SKILL_NAME}
  npx github:akbarzaqi/${SKILL_NAME} --target gemini,claude
  npx github:akbarzaqi/${SKILL_NAME} --global --force
  npx github:akbarzaqi/${SKILL_NAME} --local
  npx github:akbarzaqi/${SKILL_NAME} --uninstall --target local
`);
}

function parseArgs(argv) {
  const opts = {
    targets: [],
    force: false,
    dryRun: false,
    uninstall: false,
    help: false,
  };

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === "-h" || arg === "--help") {
      opts.help = true;
    } else if (arg === "-f" || arg === "--force") {
      opts.force = true;
    } else if (arg === "--dry-run") {
      opts.dryRun = true;
    } else if (arg === "--uninstall") {
      opts.uninstall = true;
    } else if (arg === "-g" || arg === "--global") {
      opts.targets.push("gemini", "claude", "agents");
    } else if (arg === "-l" || arg === "--local") {
      opts.targets.push("local");
    } else if (arg === "-t" || arg === "--target") {
      const next = argv[++i];
      if (!next) {
        throw new Error(`Missing value for ${arg}`);
      }
      opts.targets.push(...next.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean));
    } else if (arg.startsWith("--target=")) {
      const val = arg.slice("--target=".length);
      opts.targets.push(...val.split(",").map((s) => s.trim().toLowerCase()).filter(Boolean));
    } else {
      throw new Error(`Unknown option: ${arg}`);
    }
  }

  return opts;
}

function resolveTargetDefs(targetIds) {
  const validIds = new Set(TARGET_DEFS.map((t) => t.id));
  const selected = new Set();

  for (const id of targetIds) {
    if (id === "all") {
      for (const def of TARGET_DEFS) selected.add(def.id);
    } else if (validIds.has(id)) {
      selected.add(id);
    } else {
      throw new Error(`Unknown target "${id}". Valid targets: ${[...validIds, "all"].join(", ")}`);
    }
  }

  return TARGET_DEFS.filter((t) => selected.has(t.id));
}

async function promptTargets(rl, isUninstall) {
  console.log(`\nSelect target(s) to ${isUninstall ? "uninstall" : "install"} ${SKILL_NAME}:\n`);
  TARGET_DEFS.forEach((def, idx) => {
    const displayPaths = def.paths().join(", ");
    console.log(`  [${idx + 1}] ${def.label}`);
    console.log(`      ${displayPaths}`);
  });
  console.log(`  [a] All of the above`);

  const answer = (await rl.question("\nEnter choice(s) (e.g. 1,2 or a) [default: 1]: ")).trim().toLowerCase();
  if (!answer) {
    return [TARGET_DEFS[0]];
  }
  if (answer === "a" || answer === "all") {
    return [...TARGET_DEFS];
  }

  const chosen = new Set();
  for (const part of answer.split(",")) {
    const idx = Number.parseInt(part.trim(), 10) - 1;
    if (Number.isNaN(idx) || idx < 0 || idx >= TARGET_DEFS.length) {
      throw new Error(`Invalid selection: "${part.trim()}"`);
    }
    chosen.add(TARGET_DEFS[idx]);
  }
  return [...chosen];
}

function copySkillFiles(destDir, dryRun) {
  const skillFileSrc = path.join(PACKAGE_ROOT, "SKILL.md");
  const scriptsDirSrc = path.join(PACKAGE_ROOT, "scripts");

  if (!fs.existsSync(skillFileSrc)) {
    throw new Error(`Source SKILL.md not found at ${skillFileSrc}`);
  }

  if (dryRun) {
    return;
  }

  fs.mkdirSync(destDir, { recursive: true });
  fs.copyFileSync(skillFileSrc, path.join(destDir, "SKILL.md"));

  if (fs.existsSync(scriptsDirSrc)) {
    const destScripts = path.join(destDir, "scripts");
    fs.mkdirSync(destScripts, { recursive: true });

    for (const entry of fs.readdirSync(scriptsDirSrc, { withFileTypes: true })) {
      if (entry.name === "__pycache__" || entry.name.endsWith(".pyc")) {
        continue;
      }
      const srcPath = path.join(scriptsDirSrc, entry.name);
      const dstPath = path.join(destScripts, entry.name);
      if (entry.isFile()) {
        fs.copyFileSync(srcPath, dstPath);
        if (entry.name.endsWith(".py")) {
          fs.chmodSync(dstPath, 0o755);
        }
      }
    }
  }
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    printHelp();
    return;
  }

  const isTTY = Boolean(process.stdin.isTTY && process.stdout.isTTY);
  const rl = isTTY
    ? readline.createInterface({ input: process.stdin, output: process.stdout })
    : null;

  try {
    let selectedDefs;
    if (opts.targets.length > 0) {
      selectedDefs = resolveTargetDefs(opts.targets);
    } else if (rl) {
      selectedDefs = await promptTargets(rl, opts.uninstall);
    } else {
      throw new Error("No target specified in non-interactive mode. Pass --target, --global, or --local.");
    }

    const destPaths = [...new Set(selectedDefs.flatMap((d) => d.paths()))];

    if (opts.dryRun) {
      console.log("\n[dry-run] No files will be modified.");
    }

    for (const dest of destPaths) {
      const exists = fs.existsSync(dest);

      if (opts.uninstall) {
        if (!exists) {
          console.log(`- Skipped (not found): ${dest}`);
          continue;
        }
        if (!opts.dryRun) {
          fs.rmSync(dest, { recursive: true, force: true });
        }
        console.log(`${opts.dryRun ? "~ Would remove" : "✓ Removed"}: ${dest}`);
        continue;
      }

      if (exists && !opts.force) {
        if (opts.dryRun) {
          console.log(`~ Would overwrite: ${dest}`);
          continue;
        }
        if (rl) {
          const reply = (await rl.question(`\nTarget already exists: ${dest}\nOverwrite? (y/N): `))
            .trim()
            .toLowerCase();
          if (reply !== "y" && reply !== "yes") {
            console.log(`- Skipped: ${dest}`);
            continue;
          }
        } else {
          console.log(`- Skipped (already exists, pass --force to overwrite): ${dest}`);
          continue;
        }
      }

      copySkillFiles(dest, opts.dryRun);
      console.log(`${opts.dryRun ? "~ Would install" : "✓ Installed"}: ${dest}`);
    }

    if (!opts.uninstall && !opts.dryRun) {
      console.log("\nDone! Make sure Python 3 is available to run scripts/ (optional: pip install pillow for similar_images.py).");
    }
  } finally {
    rl?.close();
  }
}

main().catch((err) => {
  console.error(`\nError: ${err.message}`);
  process.exitCode = 1;
});
