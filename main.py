import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

import dialogs
import graph
import widgets
from config import Config
from git_runner import Git, GitError

DARK_QSS = """
QMainWindow, QDialog { background: #1e2127; }
QWidget { color: #d4d8de; font-family: "Microsoft YaHei"; font-size: 13px; }
QToolBar { background: #17181c; border-bottom: 1px solid #2d3038; spacing: 4px; padding: 4px; }
QToolBar QToolButton { background: #262a31; border: 1px solid #33373f; border-radius: 4px; padding: 4px 10px; }
QToolBar QToolButton:hover { background: #2f3540; }
QToolBar QToolButton:disabled { color: #5b626c; }
QMenuBar { background: #17181c; color: #d4d8de; }
QMenuBar::item:selected { background: #2f3540; }
QMenu { background: #23262d; border: 1px solid #33373f; }
QMenu::item:selected { background: #2f3540; }
QStatusBar { background: #17181c; color: #9aa4b0; }
QListWidget { background: #23262d; border: 1px solid #33373f; border-radius: 4px; }
QListWidget::item { padding: 4px; }
QListWidget::item:selected { background: #2f6fb3; color: white; }
QListWidget:disabled { color: #6b7280; }
QTextBrowser, QPlainTextEdit, QLineEdit { background: #17181c; border: 1px solid #33373f; border-radius: 4px; }
QPushButton { background: #262a31; border: 1px solid #33373f; border-radius: 4px; padding: 4px 12px; }
QPushButton:hover { background: #2f3540; }
QPushButton:disabled { color: #5b626c; }
QCheckBox { spacing: 6px; }
QComboBox { background: #262a31; border: 1px solid #33373f; border-radius: 4px; padding: 3px 8px; }
QComboBox QAbstractItemView { background: #23262d; selection-background-color: #2f6fb3; }
QMessageBox { background: #1e2127; }
QLabel { color: #d4d8de; }
"""


class MainWindow(QMainWindow):
    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.git = None
        self.project_path = ""
        self.commits = []

        self.setWindowTitle("GitTracker - Git 分支图追踪器")
        self.resize(1280, 800)
        self._build_ui()
        self._build_menus()
        self._build_toolbar()
        self._update_actions()
        if config.last_project:
            self.load_project(config.last_project)

    def _build_ui(self):
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.view = widgets.GraphView()
        self.view.commit_clicked.connect(self.on_commit_clicked)
        self.view.commit_double_clicked.connect(self.on_commit_double_clicked)
        self.view.context_action.connect(self.on_context_action)
        splitter.addWidget(self.view)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(4, 4, 4, 4)
        self.branch_panel = widgets.BranchPanel()
        self.branch_panel.checkout_requested.connect(self.checkout)
        right_layout.addWidget(self.branch_panel)
        self.info_panel = widgets.CommitInfoPanel()
        self.info_panel.setMinimumHeight(180)
        right_layout.addWidget(self.info_panel, 1)
        splitter.addWidget(right)
        splitter.setSizes([860, 340])
        layout.addWidget(splitter)
        self.setCentralWidget(central)

        self.status_project = QLabel("未选择项目")
        self.status_branch = QLabel("")
        self.status_token = QLabel("")
        self.status_token.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_token.mousePressEvent = lambda e: self.token_login()
        for w in (self.status_project, self.status_branch, self.status_token):
            self.statusBar().addWidget(w)
        self.status_project.setMinimumWidth(300)
        self.status_token.setMinimumWidth(160)
        self._update_token_label()

    def _build_menus(self):
        menu_file = self.menuBar().addMenu("文件(&F)")
        act_open = QAction("打开项目…", self)
        act_open.triggered.connect(self.open_project)
        menu_file.addAction(act_open)
        act_init = QAction("创建Git仓库…", self)
        act_init.triggered.connect(self.init_repo)
        menu_file.addAction(act_init)
        self.menu_recent = menu_file.addMenu("最近项目")
        menu_file.addSeparator()
        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self.close)
        menu_file.addAction(act_quit)
        self._fill_recent_menu()

        menu_op = self.menuBar().addMenu("操作(&O)")
        act_refresh = QAction("刷新", self)
        act_refresh.triggered.connect(self.refresh)
        menu_op.addAction(act_refresh)
        menu_op.addSeparator()
        act_new = QAction("新建分支…", self)
        act_new.triggered.connect(self.new_branch)
        menu_op.addAction(act_new)
        act_checkout = QAction("签出分支…", self)
        act_checkout.triggered.connect(self.checkout_dialog)
        menu_op.addAction(act_checkout)
        act_delete = QAction("删除分支…", self)
        act_delete.triggered.connect(self.delete_dialog)
        menu_op.addAction(act_delete)
        menu_op.addSeparator()
        act_commit = QAction("提交更改…", self)
        act_commit.triggered.connect(self.commit_changes)
        menu_op.addAction(act_commit)
        act_fetch = QAction("获取(fetch)", self)
        act_fetch.triggered.connect(self.do_fetch)
        menu_op.addAction(act_fetch)
        act_pull = QAction("拉取(pull)…", self)
        act_pull.triggered.connect(self.do_pull)
        menu_op.addAction(act_pull)
        act_push = QAction("推送(push)…", self)
        act_push.triggered.connect(self.do_push)
        menu_op.addAction(act_push)
        menu_op.addSeparator()
        act_token = QAction("GitHub Token 登录…", self)
        act_token.triggered.connect(self.token_login)
        menu_op.addAction(act_token)

    def _build_toolbar(self):
        tb = QToolBar("主工具栏")
        tb.setMovable(False)
        self.addToolBar(tb)
        self.act_open = tb.addAction("打开项目", self.open_project)
        self.act_init = tb.addAction("创建Git仓库", self.init_repo)
        tb.addSeparator()
        self.act_refresh = tb.addAction("刷新", self.refresh)
        self.act_new = tb.addAction("新建分支", self.new_branch)
        self.act_checkout = tb.addAction("签出", self.checkout_dialog)
        self.act_delete = tb.addAction("删除分支", self.delete_dialog)
        tb.addSeparator()
        self.act_commit = tb.addAction("提交", self.commit_changes)
        self.act_fetch = tb.addAction("获取", self.do_fetch)
        self.act_pull = tb.addAction("拉取", self.do_pull)
        self.act_push = tb.addAction("推送", self.do_push)
        tb.addSeparator()
        self.act_token = tb.addAction("Token 登录", self.token_login)

    def _fill_recent_menu(self):
        self.menu_recent.clear()
        for path in self.config.recent_projects:
            act = self.menu_recent.addAction(path)
            act.triggered.connect(lambda checked=False, p=path: self.load_project(p))
        if not self.config.recent_projects:
            act = self.menu_recent.addAction("（无）")
            act.setEnabled(False)

    def _update_actions(self):
        enabled = self.git is not None
        for act in (self.act_refresh, self.act_new, self.act_checkout, self.act_delete,
                    self.act_commit, self.act_fetch, self.act_pull, self.act_push):
            act.setEnabled(enabled)

    def _update_token_label(self):
        if self.config.token_owner:
            self.status_token.setText(f"GitHub: {self.config.token_owner}（点击登录）")
        else:
            self.status_token.setText("未登录 GitHub（点击登录）")

    def open_project(self):
        path = QFileDialog.getExistingDirectory(self, "选择 Git 项目目录")
        if path:
            self.load_project(path)

    def init_repo(self):
        path = QFileDialog.getExistingDirectory(self, "选择要创建 Git 仓库的目录")
        if not path:
            return
        try:
            git = Git(path)
            if git.is_repo():
                self.load_project(path)
                return
            git.run(["init"])
            self.load_project(path)
            self.statusBar().showMessage("Git 仓库创建完成", 5000)
        except GitError as e:
            QMessageBox.critical(self, "创建Git仓库", str(e))

    def load_project(self, path: str):
        try:
            git = Git(path)
        except GitError as e:
            QMessageBox.critical(self, "打开项目", str(e))
            return
        self.project_path = path
        self.config.remember_project(path)
        self._fill_recent_menu()
        self.setWindowTitle(f"GitTracker - {path}")
        self.status_project.setText(f"项目: {path}")
        if not git.is_repo():
            self.git = None
            self.view._scene.show_message("暂无git仓库")
            self.branch_panel.set_branches([], "")
            self.branch_panel.set_remote_branches([])
            self.status_branch.setText("当前分支: —")
            self.info_panel.show_placeholder()
            self._update_actions()
            return
        self.git = git
        self._update_actions()
        self.refresh()

    def refresh(self):
        if not self.git:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            raw = self.git.log_commits()
            current = self.git.current_branch() or "（无提交）"
            if not raw:
                self.commits = []
                self.view._scene.show_message("暂无提交")
            else:
                self.commits, lane_count = graph.layout_commits(raw)
                self.view._scene.rebuild(self.commits, lane_count)
            self.branch_panel.set_branches(self.git.local_branches(), current)
            self.branch_panel.set_remote_branches(self.git.remote_branches())
            self.status_branch.setText(f"当前分支: {current}")
            self.info_panel.show_placeholder()
        except GitError as e:
            QMessageBox.warning(self, "刷新", str(e))
        finally:
            QApplication.restoreOverrideCursor()

    def _active_branch(self) -> str:
        item = self.branch_panel.list.currentItem()
        return item.text().split("  ")[0].replace("● ", "") if item else ""

    def new_branch(self, start_commit=None):
        if not self.git:
            return
        start = start_commit.hash if start_commit else self.git.current_branch()
        dlg = dialogs.NewBranchDialog(self.git.current_branch(), start, self)
        if dlg.exec() != dialogs.QDialog.DialogCode.Accepted:
            return
        name = dlg.name()
        if not name:
            return
        try:
            self.git.create_branch(name, dlg.start() or None, dlg.want_checkout())
            self.refresh()
        except GitError as e:
            QMessageBox.warning(self, "新建分支", str(e))

    def checkout_dialog(self):
        branch = self._active_branch()
        if not branch:
            QMessageBox.information(self, "签出", "请先在右侧列表选择要签出的分支")
            return
        self.checkout(branch)

    def checkout(self, name: str):
        if not self.git:
            return
        try:
            self.git.checkout(name)
            self.refresh()
        except GitError as e:
            QMessageBox.warning(self, "签出", f"签出失败：\n{e}")

    def delete_dialog(self):
        branch = self._active_branch()
        if not branch:
            QMessageBox.information(self, "删除分支", "请先在右侧列表选择要删除的分支")
            return
        self.delete_branch(branch)

    def delete_branch(self, name: str):
        if not self.git:
            return
        current = self.git.current_branch().split(" ")[0]
        if name == current:
            QMessageBox.warning(self, "删除分支", "不能删除当前签出的分支，请先切换到其他分支")
            return
        ret = QMessageBox.question(self, "删除分支", f"确定删除分支「{name}」吗？")
        if ret != QMessageBox.StandardButton.Yes:
            return
        try:
            self.git.delete_branch(name, force=False)
        except GitError:
            force = QMessageBox.question(
                self, "删除分支",
                "该分支包含未合并的提交，是否强制删除（-D）？",
            )
            if force != QMessageBox.StandardButton.Yes:
                return
            try:
                self.git.delete_branch(name, force=True)
            except GitError as e:
                QMessageBox.warning(self, "删除分支", str(e))
                return
        self.refresh()

    def commit_changes(self):
        if not self.git:
            return
        files = self.git.status_porcelain()
        if not files:
            QMessageBox.information(self, "提交", "没有需要提交的更改")
            return
        dlg = dialogs.CommitDialog(files, self)
        if dlg.exec() != dialogs.QDialog.DialogCode.Accepted:
            return
        message = dlg.message()
        if not message:
            QMessageBox.warning(self, "提交", "提交信息不能为空")
            return
        try:
            self.git.commit_selected(dlg.selected_files(), message)
            self.refresh()
        except GitError as e:
            QMessageBox.warning(self, "提交", str(e))

    def do_fetch(self):
        if not self.git:
            return
        try:
            self.git.fetch()
            self.branch_panel.set_remote_branches(self.git.remote_branches())
            QMessageBox.information(self, "获取", "获取完成")
        except GitError as e:
            QMessageBox.warning(self, "获取", str(e))

    def do_pull(self):
        if not self.git:
            return
        dlg = dialogs.PullDialog(self.git, self)
        if dlg.exec() == dialogs.QDialog.DialogCode.Accepted:
            self.refresh()

    def do_push(self):
        if not self.git:
            return
        dlg = dialogs.PushDialog(self.git, self.config, self)
        if dlg.exec() == dialogs.QDialog.DialogCode.Accepted:
            self._update_token_label()
            self.refresh()

    def token_login(self):
        dlg = dialogs.TokenLoginDialog(self.config, self)
        if dlg.exec() == dialogs.QDialog.DialogCode.Accepted:
            self._update_token_label()

    def on_commit_clicked(self, node):
        body = ""
        if self.git:
            body = self.git.commit_body(node.hash)
        self.info_panel.show_commit(node, body)

    def on_commit_double_clicked(self, node):
        self.new_branch(node)

    def on_context_action(self, action, node):
        if action == "new_branch" and node:
            self.new_branch(node)
        elif action == "detach" and node:
            ret = QMessageBox.question(self, "签出", f"将 HEAD 分离签出到 {node.hash[:8]}，确定？")
            if ret == QMessageBox.StandardButton.Yes:
                try:
                    self.git.checkout(node.hash)
                    self.refresh()
                except GitError as e:
                    QMessageBox.warning(self, "签出", str(e))
        elif action == "copy_hash" and node:
            QGuiApplication.clipboard().setText(node.hash)
        elif action == "refresh":
            self.refresh()


def _run_selftest():
    import base64
    import json
    from pathlib import Path

    from config import app_dir

    results = {}
    try:
        results["graph"] = graph.selftest()
    except Exception:
        results["graph"] = False
    from git_runner import normalize_github_url, parse_github_owner_repo

    results["url_ssh"] = normalize_github_url("git@github.com:a/b.git") == "https://github.com/a/b.git"
    results["url_https"] = parse_github_owner_repo("https://github.com/u/r.git") == ("u", "r")
    ok = all(results.values())
    log = {"ok": ok, "results": results}
    out = app_dir() / "selftest.log"
    out.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(_run_selftest())
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_QSS)
    window = MainWindow(Config())
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
