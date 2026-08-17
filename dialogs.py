import urllib.error
import urllib.request

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from git_runner import Git, parse_github_owner_repo


def github_get_user(token: str):
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "GitTracker"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        import json

        return json.loads(resp.read().decode("utf-8"))


class TokenLoginDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("GitHub Token 登录")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)

        tip = QLabel(
            "输入 GitHub Personal Access Token（需 repo 权限）。\n"
            "Token 仅保存在本程序同目录的配置文件 git_tracker_config.json 中，不会写入 remote 地址。"
        )
        tip.setWordWrap(True)
        layout.addWidget(tip)

        form = QFormLayout()
        self.token_edit = QLineEdit(config.token)
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit.setPlaceholderText("ghp_xxx 或 github_pat_xxx")
        form.addRow("Token:", self.token_edit)
        layout.addLayout(form)

        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        verify_btn = QPushButton("验证并登录")
        verify_btn.clicked.connect(self.verify)
        btn_row.addWidget(verify_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save_and_close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def verify(self):
        token = self.token_edit.text().strip()
        if not token:
            self.status_label.setText("请输入 Token")
            return
        try:
            user = github_get_user(token)
            self.config.token = token
            self.config.token_owner = user.get("login", "")
            self.status_label.setText(f"验证成功，已登录为：{self.config.token_owner}")
        except urllib.error.HTTPError as e:
            self.status_label.setText(f"验证失败（HTTP {e.code}）：{e.read().decode('utf-8', 'replace')[:200]}")
        except Exception as e:
            self.status_label.setText(f"验证失败：{e}")

    def save_and_close(self):
        token = self.token_edit.text().strip()
        if token:
            self.config.token = token
            if not self.config.token_owner:
                try:
                    user = github_get_user(token)
                    self.config.token_owner = user.get("login", "")
                except Exception:
                    pass
        self.config.save()
        self.accept()


class PushDialog(QDialog):
    def __init__(self, git: Git, config, parent=None):
        super().__init__(parent)
        self.git = git
        self.config = config
        self.setWindowTitle("推送到 GitHub")
        self.resize(560, 480)

        layout = QVBoxLayout(self)

        form = QFormLayout()
        remotes = git.remotes()
        self.remote_combo = QComboBox()
        self.remote_combo.addItems(remotes if remotes else ["origin"])
        form.addRow("远程仓库:", self.remote_combo)

        self.branch_combo = QComboBox()
        self.branch_combo.setEditable(True)
        self.branch_combo.setCurrentText(git.current_branch().split(" ")[0])
        form.addRow("远程分支:", self.branch_combo)
        layout.addLayout(form)

        self.token_label = QLabel()
        layout.addWidget(self.token_label)

        token_row = QHBoxLayout()
        self.token_edit = QLineEdit(config.token)
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit.setPlaceholderText("GitHub Token")
        token_row.addWidget(self.token_edit, 1)
        load_btn = QPushButton("加载远程分支")
        load_btn.clicked.connect(self.load_remote_branches)
        token_row.addWidget(load_btn)
        login_btn = QPushButton("Token 登录")
        login_btn.clicked.connect(self.open_login)
        token_row.addWidget(login_btn)
        layout.addLayout(token_row)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output, 1)

        btn_row = QHBoxLayout()
        push_btn = QPushButton("推送")
        push_btn.clicked.connect(self.do_push)
        btn_row.addWidget(push_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        self.refresh_token_label()

    def refresh_token_label(self):
        if self.config.token_owner:
            self.token_label.setText(f"已登录：{self.config.token_owner}")
        else:
            self.token_label.setText("未登录，请填写 Token 或点击「Token 登录」")

    def open_login(self):
        dlg = TokenLoginDialog(self.config, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.token_edit.setText(self.config.token)
            self.refresh_token_label()

    def load_remote_branches(self):
        remote = self.remote_combo.currentText()
        self.output.clear()
        self.branch_combo.clear()
        self.branch_combo.setEditable(True)
        try:
            url = self.git.remote_url(remote)
            if not url:
                self.output.appendPlainText("该仓库没有配置远程地址")
                return
            p = self.git.run(["ls-remote", "--heads", remote], check=False)
            if p.returncode != 0:
                self.output.appendPlainText(f"无法访问远程仓库：{p.stderr.strip()}")
                return
            for line in p.stdout.splitlines():
                ref = line.split("\t")
                if len(ref) == 2 and ref[1].startswith("refs/heads/"):
                    self.branch_combo.addItem(ref[1].split("/", 2)[2])
        except Exception as e:
            self.output.appendPlainText(f"加载失败：{e}")

    def do_push(self):
        remote = self.remote_combo.currentText()
        remote_branch = self.branch_combo.currentText().strip()
        token = self.token_edit.text().strip()
        local_branch = self.git.current_branch().split(" ")[0]
        if not remote_branch:
            self.output.appendPlainText("请填写远程分支名")
            return
        if not token:
            self.output.appendPlainText("请填写 GitHub Token")
            return
        self.config.token = token
        url = self.git.remote_url(remote)
        if not url:
            self.output.appendPlainText("该仓库没有配置远程地址")
            return
        self.output.appendPlainText(f"推送 {local_branch} -> {remote}/{remote_branch}")
        code = self.git.push_to_url(
            url,
            local_branch,
            remote_branch,
            token,
            on_line=lambda line: self.output.appendPlainText(line),
        )
        if code == 0:
            self.output.appendPlainText("推送成功")
            QMessageBox.information(self, "推送", "推送到 GitHub 成功")
            self.accept()
        else:
            self.output.appendPlainText("推送失败，请检查 Token 权限或网络")


class NewBranchDialog(QDialog):
    def __init__(self, current_branch: str, start_point: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建分支")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("分支名")
        form.addRow("分支名:", self.name_edit)
        self.start_edit = QLineEdit(start_point)
        self.start_edit.setPlaceholderText("默认当前 HEAD")
        form.addRow("基于:", self.start_edit)
        layout.addLayout(form)
        self.checkout_check = QCheckBox("创建后立即签出")
        layout.addWidget(self.checkout_check)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def name(self) -> str:
        return self.name_edit.text().strip()

    def start(self) -> str:
        return self.start_edit.text().strip()

    def want_checkout(self) -> bool:
        return self.checkout_check.isChecked()


class CommitDialog(QDialog):
    def __init__(self, files: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("提交更改")
        self.resize(520, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("选择要提交的文件（默认全部）："))
        self.file_list = QListWidget()
        self.file_checkboxes = []
        for f in files:
            item = QListWidgetItem(f)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.file_list.addItem(item)
        layout.addWidget(self.file_list, 1)
        self.message_edit = QPlainTextEdit()
        self.message_edit.setPlaceholderText("提交信息")
        self.message_edit.setMaximumHeight(140)
        layout.addWidget(QLabel("提交信息："))
        layout.addWidget(self.message_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_files(self) -> list:
        return [
            self.file_list.item(i).text()
            for i in range(self.file_list.count())
            if self.file_list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def message(self) -> str:
        return self.message_edit.toPlainText().strip()


class PullDialog(QDialog):
    def __init__(self, git: Git, parent=None):
        super().__init__(parent)
        self.git = git
        self.setWindowTitle("拉取")
        self.resize(560, 420)
        layout = QVBoxLayout(self)
        self.rebase_check = QCheckBox("使用 rebase 模式")
        layout.addWidget(self.rebase_check)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output, 1)
        btn_row = QHBoxLayout()
        pull_btn = QPushButton("拉取")
        pull_btn.clicked.connect(self.do_pull)
        btn_row.addWidget(pull_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

    def do_pull(self):
        current = self.git.current_branch().split(" ")[0]
        code = self.git.pull("origin", current, self.rebase_check.isChecked(),
                             on_line=lambda line: self.output.appendPlainText(line))
        if code == 0:
            self.output.appendPlainText("拉取成功")
            QMessageBox.information(self, "拉取", "拉取完成")
            self.accept()
        else:
            self.output.appendPlainText("拉取失败，请检查冲突与网络")


def pick_project(parent) -> str:
    path = QFileDialog.getExistingDirectory(parent, "选择 Git 项目目录")
    return path
