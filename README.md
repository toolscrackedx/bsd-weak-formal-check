# BSD weak-formal check

A script that re-runs the formal checks for a Lean 4 export of a **weak form** of the Birch and Swinnerton-Dyer (BSD) conjecture.

**What this does not prove:** the full BSD conjecture, or the full leading-coefficient formula. The script verifies only the formalized weak-BSD statement.

## What the script does

1. Downloads two exports from MIT and the comparator config from a pinned commit of `openai/math`.
2. Checks each file against its published SHA-256 hash, before and after decompression.
3. Decompresses the exports with `zstd`.
4. Runs `leanchecker --from-export` on the solution export, so Lean's kernel re-checks the proof.
5. Runs `lake comparator` to confirm the solution's top-level theorem matches the BSD challenge statement.

The script reports success only if both the kernel check and the comparator pass.

## What a `PASS` means

- **Kernel accepted:** the proof is valid under Lean's rules.
- **Comparator matched:** the proven theorem is the BSD challenge statement, not a weaker or different one.
- **Files verified:** the exports match their published hashes.

A `PASS` verifies the formalized weak-BSD statement. It does not establish the full BSD conjecture. The result depends on Lean's kernel, the comparator, and the challenge definition in the config file.

## Requirements

| Requirement | Version / notes |
|---|---|
| Lean | v4.36.0, including `leanchecker` |
| Comparator | `lake comparator` available in a Lean project (or use `--skip-comparator`, which is **not** a complete result) |
| `zstd` | any recent version |
| Python | 3.9+ (standard library only) |
| RAM | MIT reports **370 GB** on its check machines |
| Disk | about **11 GB** for downloads and expanded files, plus working space for the checks |
| Network | access to `math.mit.edu` and `raw.githubusercontent.com` |

## Usage

```bash
# Check tools and resources without downloading anything
python3 bsd_formal_check.py --preflight

# Full run
python3 bsd_formal_check.py --project-dir /path/to/lean/project

# Kernel check only (does NOT verify the theorem matches BSD)
python3 bsd_formal_check.py --skip-comparator
```

The script skips any download whose file already exists in the work directory, so you can place the files there manually.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | `PASS`: kernel accepted and comparator matched |
| 2 | Required tools missing (or preflight failed) |
| 3 | Kernel passed, comparator skipped: incomplete |
| 1 | Any other failure, including hash mismatches and failed commands |

## Sources

- Exports: https://math.mit.edu/~drew/openai-bsd/exports
- Challenge config: https://github.com/openai/math at commit `25d68c071b4859f800ddbe07a3d51f37830104d2`, file `lean/ComparatorChallenges/BSD.json`

## Sample output

_Not yet available. Paste the output of a real run here, including the final line._
