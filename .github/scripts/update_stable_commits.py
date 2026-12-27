import json
import subprocess
import sys
from pathlib import Path


def get_latest_commit(url, branch):
    if not branch:
        ref = "HEAD"
    else:
        ref = f"refs/heads/{branch}"

    cmd = ["git", "ls-remote", url, ref]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Failed to run git ls-remote for {url} {ref}")
        sys.exit(1)

    output = result.stdout.strip()
    if not output:
        print(f"No output from git ls-remote for {url} {ref}")
        sys.exit(1)

    lines = output.split('\n')
    first_line = lines[0]
    return first_line.split()[0]


def main():
    changes_made = False

    for patch_file in sorted(Path("data/patches").glob("*/*.json")):
        with open(patch_file, "r") as f:
            patch = json.load(f)

        patch_path = f"{patch_file.parent.name}/{patch_file.stem}"
        patch_updated = False

        for step in patch.get("steps", []):
            if step.get("type") == "git-fetcher":
                url = step.get("url")
                branch = step.get("branch")
                current_stable = step.get("stable_commit")

                if not current_stable:
                    continue

                latest_commit = get_latest_commit(url, branch)
                if latest_commit and latest_commit != current_stable:
                    print(f"Updating {patch_path}: {current_stable} -> {latest_commit}")
                    step["stable_commit"] = latest_commit
                    patch_updated = True
                    changes_made = True

        if patch_updated:
            with open(patch_file, "w") as f:
                json.dump(patch, f, indent=2)
                f.write('\n')

            subprocess.run(["git", "add", patch_file])
            commit_msg = f"fix: update stable commit hash for {patch_path}"
            subprocess.run(["git", "commit", "-m", commit_msg])

    if not changes_made:
        print("All patches are up-to-date.")


if __name__ == "__main__":
    main()
