import shutil
import subprocess
from pathlib import Path


class GitError(RuntimeError):
    def __init__(self, message: str, code: int = -1):
        super().__init__(message)
        self.code = code


def find_git() -> str:
    exe = shutil.which("git")
    if exe:
        return exe
    candidates = [
        Path(r"C:\Program Files\Git\cmd\git.exe"),
        Path(r"C:\Program Files (x86)\Git\cmd\git.exe"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    raise GitError("未找到 git 命令，请先安装 Git")


class Git:
    def __init__(self, workdir: str):
        self.workdir = workdir
        self.exe = find_git()

    def run(self, args, check=True, input_text=None):
        proc = subprocess.run(
            [self.exe, *args],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            input=input_text,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if check and proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip() or "git 命令执行失败"
            raise GitError(detail, proc.returncode)
        return proc

    def stream(self, args, on_line=None):
        proc = subprocess.Popen(
            [self.exe, *args],
            cwd=self.workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        code = 0
        try:
            for line in proc.stdout:
                if on_line:
                    on_line(line.rstrip("\r\n"))
        finally:
            proc.stdout.close()
            code = proc.wait()
        return code

    def is_repo(self) -> bool:
        try:
            self.run(["rev-parse", "--git-dir"])
            return True
        except GitError:
            return False

    def current_branch(self) -> str:
        try:
            p = self.run(["symbolic-ref", "--short", "-q", "HEAD"])
            return p.stdout.strip()
        except GitError:
            try:
                p = self.run(["rev-parse", "--short", "HEAD"])
                return f"(分离的HEAD {p.stdout.strip()})"
            except GitError:
                return ""

    def remotes(self) -> list:
        p = self.run(["remote"], check=False)
        return [r for r in p.stdout.splitlines() if r.strip()]

    def remote_url(self, remote="origin") -> str:
        p = self.run(["remote", "get-url", remote], check=False)
        if p.returncode != 0:
            return ""
        return p.stdout.strip()

    def log_commits(self):
        fmt = "%H%x00%P%x00%D%x00%s%x00%at%x00%an"
        p = self.run(
            ["log", "--all", "--reflog", "--topo-order", f"--format={fmt}"], check=False
        )
        if p.returncode != 0:
            return []
        out = p.stdout
        commits = []
        for line in out.splitlines():
            fields = line.split("\x00")
            if len(fields) < 6:
                continue
            commits.append(
                {
                    "hash": fields[0],
                    "parents": fields[1].split() if fields[1] else [],
                    "refs": fields[2],
                    "subject": fields[3],
                    "time": int(fields[4] or 0),
                    "author": fields[5],
                }
            )
        return commits

    def commit_body(self, hash_val: str) -> str:
        p = self.run(["log", "-1", "--format=%B", hash_val], check=False)
        if p.returncode != 0:
            return ""
        return p.stdout.rstrip("\n")

    def local_branches(self):
        fmt = "%(refname:short)%09%(objectname:short)"
        p = self.run(["for-each-ref", "refs/heads", f"--format={fmt}"], check=False)
        if p.returncode != 0:
            return []
        branches = []
        for line in p.stdout.splitlines():
            if "\t" in line:
                name, sha = line.split("\t", 1)
                branches.append((name, sha))
        return branches

    def remote_branches(self, remote="origin"):
        p = self.run(["branch", "-r"], check=False)
        if p.returncode != 0:
            return []
        result = []
        for line in p.stdout.splitlines():
            name = line.strip()
            if not name or name.startswith("->"):
                continue
            result.append(name)
        return result

    def create_branch(self, name: str, start: str | None = None, checkout: bool = False):
        args = ["checkout", "-b"] if checkout else ["branch"]
        args.append(name)
        if start:
            args.append(start)
        self.run(args)

    def checkout(self, name: str):
        self.run(["checkout", name])

    def delete_branch(self, name: str, force: bool = False):
        self.run(["branch", "-D" if force else "-d", name])

    def status_porcelain(self):
        p = self.run(["status", "--porcelain"], check=False)
        return [line for line in p.stdout.splitlines() if line.strip()]

    def commit_selected(self, files: list, message: str):
        if files:
            self.run(["add", "--", *files])
        else:
            self.run(["add", "-A"])
        self.run(["commit", "-m", message])

    def fetch(self, remote="origin"):
        self.run(["fetch", remote])

    def pull(self, remote="origin", branch="", rebase=False):
        args = ["pull"]
        if rebase:
            args.append("--rebase")
        args += [remote, branch] if branch else [remote]
        return self.stream(args)

    def push_to_url(self, url: str, local_branch: str, remote_branch: str, token: str, on_line=None):
        extra = f"http.extraHeader=Authorization: Bearer {token}"
        args = ["-c", extra, "push", "-u", url, f"{local_branch}:refs/heads/{remote_branch}"]
        return self.stream(args, on_line)

    def short_hash(self, hash_val: str) -> str:
        p = self.run(["rev-parse", "--short", hash_val], check=False)
        if p.returncode != 0:
            return hash_val[:7]
        return p.stdout.strip()


def normalize_github_url(url: str) -> str:
    if "github.com" not in url:
        return url
    url = url.strip()
    if url.startswith("git@github.com:"):
        rest = url.split(":", 1)[1]
        rest = rest.rstrip(".git")
        return f"https://github.com/{rest}.git"
    if url.startswith("ssh://git@github.com/") or url.startswith("ssh://git@github.com:"):
        rest = url.split("github.com", 1)[1].lstrip(":/")
        rest = rest.rstrip(".git")
        return f"https://github.com/{rest}.git"
    if url.startswith("http://github.com/") or url.startswith("https://github.com/"):
        rest = url.split("github.com", 1)[1].lstrip("/")
        return f"https://github.com/{rest}"
    return url


def parse_github_owner_repo(url: str) -> tuple:
    normalized = normalize_github_url(url)
    if "github.com" not in normalized:
        return None, None
    rest = normalized.split("github.com", 1)[1].lstrip("/").rstrip(".git")
    parts = rest.split("/")
    if len(parts) >= 2:
        return parts[0], parts[1]
    return None, None
