# GitTracker

免安装的 Git 分支图追踪工具。单文件 exe，双击即用，把常用的 git 命令变成图形界面。

## 功能

- **分支图**：可视化提交历史与分支结构（泳道布局、引用标签），支持滚轮缩放、拖拽平移；点击节点查看提交详情，双击节点可基于该提交新建分支
- **分支管理**：新建分支（可基于任意提交）、签出分支（自动检测工作区状态）、删除分支（自动 `-d` 降级 `-D`，禁止删除当前分支）
- **项目选择**：手动选择任意本地 Git 项目，自动记录最近项目，启动时恢复
- **推送到 GitHub**：通过 Token 认证推送，Token 不写入 remote 地址
- **Token 登录**：调用 GitHub API 验证 Token 并显示登录用户，Token 保存在本地配置文件
- **基础操作**：提交（选择文件 + 多行提交信息）、fetch、pull（可选 rebase）
- **历史完整性**：通过 reflog 展示已删除分支（90 天保留期内）的提交

## 使用

1. 下载 `dist/GitTracker.exe`，双击运行（无需安装）
2. 点击工具栏「打开项目」选择 Git 项目目录（或「创建Git仓库」初始化新仓库）
3. 在图中查看分支结构，使用顶部工具栏进行分支/提交/推送等操作
4. 首次推送前，点击「Token 登录」输入 GitHub Personal Access Token（需 `repo` 权限）

> Token 与最近项目记录保存在 exe 同目录的 `git_tracker_config.json` 中，请勿将该文件提交到仓库。

## 构建

环境要求：Windows + Git + Python 3.14+

```powershell
.\build.ps1
```

产物输出到 `dist/GitTracker.exe`。脚本会自动创建虚拟环境、安装依赖（PySide6 + PyInstaller）并打包。

## 技术栈

- Python 3.14
- PySide6（Qt 6）
- PyInstaller（单文件打包）
- git CLI（子进程调用）
