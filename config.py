import base64
import json
import sys
from pathlib import Path


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


CONFIG_FILE = app_dir() / "git_tracker_config.json"


class Config:
    def __init__(self):
        self.recent_projects: list = []
        self.last_project: str = ""
        self.token: str = ""
        self.token_owner: str = ""
        self.load()

    def load(self):
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            self.recent_projects = data.get("recent_projects", [])
            self.last_project = data.get("last_project", "")
            self.token_owner = data.get("token_owner", "")
            enc = data.get("token_enc", "")
            if enc:
                self.token = base64.b64decode(enc.encode("utf-8")).decode("utf-8")
        except Exception:
            pass

    def save(self):
        data = {
            "recent_projects": self.recent_projects,
            "last_project": self.last_project,
            "token_owner": self.token_owner,
            "token_enc": base64.b64encode(self.token.encode("utf-8")).decode("ascii") if self.token else "",
        }
        try:
            CONFIG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def remember_project(self, path: str):
        if path in self.recent_projects:
            self.recent_projects.remove(path)
        self.recent_projects.insert(0, path)
        self.recent_projects = self.recent_projects[:10]
        self.last_project = path
        self.save()
