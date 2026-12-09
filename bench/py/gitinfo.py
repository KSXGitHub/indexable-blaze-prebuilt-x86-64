import subprocess
import sys

def git(*args):
    return subprocess.run(["git", "-C", sys.argv[1], *args], capture_output=True, text=True, check=True).stdout

head = git("rev-parse", "HEAD").strip()
files = len(git("ls-files").splitlines())
commits = len(git("log", "--oneline", "-20").splitlines())
subject = git("log", "-1", "--format=%s").strip()
print(f"{head} {files} files, {commits} commits listed, last: {subject}")
