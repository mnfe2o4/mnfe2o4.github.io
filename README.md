# MNFE2O4 的学习与实践

[个人主页](https://mnfe2o4.github.io/)收录数学笔记、数值实验、游戏分析和旅行手记。首页先展示文章与项目，再展示学习进度、旅行和联系方式。静态 HTML 可直接打开，构建使用 Python 3.12、Jinja2 和 markdown-it-py。

## 本地构建

在仓库根目录运行。首次设置环境时执行前两行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
python -X utf8 tools/build.py
python -X utf8 tools/build.py --check --dist
python -X utf8 tools/preview_site.py --dist
```

- 普通构建更新仓库内原有网址的静态文件，可继续双击 `index.html`。只修改输入文件，避免重新生成时覆盖手工改动。
- `--check` 比较内存渲染结果与仓库文件，发现过期或多余的文章、行程页就报错。它还校验站内链接、锚点、关联图片、WebP 隐私元数据和行程引用。
- `--dist` 仅打包公开页面及所需资源。若删改过文件名，构建器会指出旧发布目录中的多余项，避免误把未知文件发布出去。
- 预览服务器只监听本机，支持 `--no-open`、`--port 8080` 和 `--travel`。按 Ctrl+C 停止。用 HTTP 预览嵌套地址的 404 页面。

## 日常编辑

| 位置 | 用途 |
| --- | --- |
| `config/site.json` | 站点名称、主导航、联系方式、旅行精选和旧版 Markdown 地址 |
| `content/articles/*.md` | 每篇文章的可编辑原稿 |
| `content/travel/` | 旅行目录、共享航段、每次旅行的每日记录、路线、照片和随笔 |
| `templates/` | 公共页头、页脚、首页及旅行页面布局 |
| `tools/` | 内容加载、渲染、发布文件清单与检查 |
| `assets/`、`style.css`、`article-math.js` | 文章目录样式、全文搜索、公共样式与公式渲染 |
| `travel/js/`、`travel/css/` | 旅行地图、筛选、聚合、相册和响应式布局 |

### 添加文章

在 `content/articles` 新建以小写字母、数字、下划线或连字符命名的 Markdown 文件。文件名决定文章地址。两行 `---` 中间的元数据使用 JSON。

```markdown
---
{
  "title": "文章标题",
  "category": "数值实验",
  "date": "2026-12-27",
  "description": "文章简介",
  "math": true,
  "tags": ["统计", "模拟"],
  "status": "已发布"
}
---

## [实验问题] 这次要估计什么 {#question}

用 $X$ 表示一次实验的结果。

### 1.1 实验设计
```

`title`、`category`、`date`、`description` 必填。可用 `order` 指定首页顺序，小数值优先，同序按日期倒排。`project_url` 可指向公开项目代码。`##` 生成独立卡片，`###` 与 `####` 进入折叠目录。已有外部链接的章节可以用 `{#id}` 固定锚点。独立公式的两个 `$$` 分别单占一行。图表可使用 HTML，图片放在 `articles/images/` 中，当前支持 PNG 和 WebP。

每次构建自动更新文章、首页卡片、分类和全文搜索索引。三个历史 Markdown 地址由 `markdownMirrors` 同步维护。所有原稿均视作公开内容，私人草稿留在仓库外。旅行记录的维护方法见[旅行栏目说明](travel/README.md)。

## 测试和发布

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/selection.test.cjs
```

安装 Playwright 且本机有 Chrome 时，可再运行 `node tests/browser.cjs dist` 检查多种屏宽、筛选、章节链接和相册交互。测试拦截外部网络请求。MathJax 在线加载，断网时正文和公式源码仍可阅读。

提交时同时包含原稿和重新生成的页面。工作流 [pages.yml](.github/workflows/pages.yml) 在拉取请求和主分支推送时运行测试、重建并核对公开资源。拉取请求只检查。主分支推送或在主分支手动运行时，检查通过才上传 `dist/` 并部署到 GitHub Pages。远端 Pages 的发布源应选择 GitHub Actions。构建不需要本地照片归档或其他外接硬盘。
