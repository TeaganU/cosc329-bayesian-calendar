const { spawnSync } = require("node:child_process");
const path = require("node:path");

function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit" });

  if (result.error) {
    console.error(result.error.message);
    process.exit(1);
  }
  if (result.status !== 0) {
    process.exit(result.status ?? 1);
  }
}

function findPython() {
  const candidates = process.platform === "win32"
    ? [
        { command: "py", args: ["-3.13"] },
        { command: "py", args: ["-3"] },
        { command: "python", args: [] },
      ]
    : [
        { command: "python3.13", args: [] },
        { command: "python3", args: [] },
        { command: "python", args: [] },
      ];

  for (const candidate of candidates) {
    const result = spawnSync(
      candidate.command,
      [
        ...candidate.args,
        "-c",
        "import sys; raise SystemExit(sys.version_info.major != 3)",
      ],
      { stdio: "ignore" },
    );
    if (!result.error && result.status === 0) {
      return candidate;
    }
  }

  console.error("Python 3 was not found. Install Python before running setup.");
  process.exit(1);
}

const systemPython = findPython();
run(systemPython.command, [...systemPython.args, "-m", "venv", ".venv"]);

const venvPython = process.platform === "win32"
  ? path.join(".venv", "Scripts", "python.exe")
  : path.join(".venv", "bin", "python");

run(venvPython, ["-m", "pip", "install", "-r", "requirements.txt"]);
