# GitHub Top 100 热度看板

按**总 Star** 排序的 GitHub Top 100 项目看板。全部组件均为 GitHub 免费能力，不需要服务器、域名或付费 API。

- 每天北京时间 08:00 自动抓取并发布（GitHub Actions）
- 纯静态页面，手机浏览器打开即可，可添加到主屏幕
- 支持关键词搜索、按编程语言筛选、按 Star / 新增 / Fork 排序
- 自动记录最近 31 天 Star 快照，为后续「7 日增速榜」保留数据基础

## 项目结构

```text
.
├── .github/workflows/update.yml   # 每日定时任务
├── scripts/fetch_top100.py        # 抓取 GitHub API、生成数据与页面
├── web/template.html              # 页面模板（内联 CSS/JS，无外部依赖）
├── docs/
│   ├── index.html                 # 自动生成的看板
│   ├── data.json                  # 最新榜单数据
│   ├── history.json               # 最近 31 天 Star 快照
│   └── .nojekyll
└── README.md
```

## 首次上线（网页手工版）

1. 在 GitHub 创建一个**公开**仓库，例如 `github-top100`。
2. 把本项目推送到仓库的 `main` 分支。
3. 进入仓库 **Settings → Pages**：
   - Source 选择 **Deploy from a branch**
   - Branch 选择 `main`，目录选择 `/docs`
   - 点击 **Save**
4. 进入 **Actions** 页面，选择 **Update GitHub Top 100**，点击 **Run workflow** 手动跑一次。
5. 等待约 1 分钟，访问 `https://<你的用户名>.github.io/github-top100/`。

之后每天 08:00（北京时间）会自动更新。GitHub 的定时任务可能延迟几分钟，属于正常现象。

## 本地预览

```bash
python3 scripts/fetch_top100.py
python3 -m http.server 8000 --directory docs
# 打开 http://localhost:8000
```

未设置 `GITHUB_TOKEN` 也可以运行，但匿名调用 GitHub Search API 的限额较低（10 次/分钟）。Actions 中会自动使用内置 Token，限额充足。

## 说明

- 榜单来自 GitHub Search API（`stars:>1000`，按 Star 降序取前 100），是**历史累计榜**，不等同于 GitHub 官方 Trending。
- `data.json` 中的 `delta` 是相对上一次历史快照的 Star 变化；首次运行没有历史数据，次日开始生成。
- GitHub Pages 为公开页面，请勿在仓库中放置个人敏感信息。
