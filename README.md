# MeterSphere Skills

供 OpenClaw 等 Agent 使用的 MeterSphere 技能，也可以直接在终端运行。它能离线查找 v3 API，连接实例查询用例、缺陷和评审，以及从需求文档或 OpenAPI 生成功能用例、接口定义和接口用例。

## 离线查一个接口

在仓库根目录运行下面的命令。只需 Bash 和 Python 3，无需配置 MeterSphere 实例或密钥。

```bash
cd skills
./scripts/ms.sh routes --module bug-management 缺陷 分页 --limit 1 --detail
```

结果会列出 `POST /bug/page` 和请求类型 `BugPageRequest`。单独运行 `./scripts/ms.sh routes` 可查看所有模块。搜索支持中文、HTTP 方法和路径，多个关键词同时匹配，默认最多显示 8 条。当前索引收录社区版 v3.x 快照 `3f415a70ce` 的 1,052 条 Spring MVC 路由。实际调用取决于实例版本、已启用的模块和账号权限。

## 安装与连接

仅使用终端时，可以继续在仓库的 `skills/` 目录运行命令。将当前源码安装到 OpenClaw 时，从**仓库根目录**运行安装脚本。重装会替换整个目标目录，请先备份已有的 `.env`。

```bash
./install.sh
cd ~/.openclaw/workspace/skills/metersphere
```

也可通过 `clawdhub install metersphere` 安装已发布版本。手动安装时，将仓库的 `skills/` 整个复制为客户端的 `metersphere/` 技能目录。下文命令都从**技能目录**运行，该目录下应能看到 `SKILL.md` 和 `scripts/`。

访问实例另需 `curl` 和 `openssl`。首次配置时运行 `cp -n .env.example .env`，在技能目录的 `.env` 中填写以下三项，也可以通过进程环境提供它们。默认项目和组织的配置见[环境变量模板](skills/.env.example)。

```dotenv
METERSPHERE_BASE_URL=https://metersphere.example.com
METERSPHERE_ACCESS_KEY=你的访问密钥
METERSPHERE_SECRET_KEY=你的签名密钥
```

按实例版本选择入口，用项目列表验证连接。

| 版本 | 查询可访问的项目 | 命令帮助 |
| --- | --- | --- |
| v3 | `./scripts/ms.sh project list` | `./scripts/ms.sh help` |
| v2 | `./scripts/v2/ms.sh project list` | `./scripts/v2/ms.sh help` |

配置后即可让 Agent 执行具体任务，例如「列出支付项目中已完成评审的登录用例」，或「根据这份需求生成功能用例草稿，先给我看」。

## v3 查询用例与评审

下表命令接在 `./scripts/ms.sh` 后。将尖括号中的 ID 换成实例中的实际值。

| 要查什么 | 命令 |
| --- | --- |
| 组织及其项目 | `organization list`、`project list <organizationId>` |
| 项目的功能模块、模板或接口模块 | `functional-module list <projectId>`、`functional-template list <projectId>`、`api-module list <projectId>` |
| 按项目和关键词找用例 | `functional-case list '{"projectId":"<projectId>","keyword":"登录"}'`。查接口定义用 `api list`，查接口用例用 `api-case list`，均可传同样的筛选条件 |
| 一条功能用例的详情、关联缺陷和评审记录 | `case-report-md <projectId> <caseId>` 输出 Markdown，`case-report <projectId> <caseId>` 输出 JSON |
| 项目中已完成评审的用例数 | `reviewed-summary <projectId> [关键词]`，按 `PASS` 和 `UN_PASS` 统计 |
| 一条用例参加过哪些评审 | `functional-case-review list '{"caseId":"<caseId>"}'`，结果包含仍在进行的评审 |
| 某张评审单内各用例的状态 | `case-review-detail list '{"projectId":"<projectId>","reviewId":"<reviewId>","viewStatusFlag":false}'` |

缺陷分页、测试计划列表等普通 JSON 接口也可用 `./scripts/ms.sh raw` 调用。示例请求和必填字段见 [API 参考](skills/references/ms-api.md)。

## v3 生成草稿与写入

先从项目列表与模块列表取到 ID。下例中的变量分别填写目标项目、功能模块、功能模板和接口模块的 ID。使用本地输入文件时，这两条命令只生成草稿。

```bash
PROJECT_ID='项目 ID'
MODULE_ID='功能模块 ID'
TEMPLATE_ID='功能模板 ID'
API_MODULE_ID='接口模块 ID'

./scripts/ms.sh functional-case generate "$PROJECT_ID" "$MODULE_ID" "$TEMPLATE_ID" ./requirement.txt > cases.json
./scripts/ms.sh api import-generate "$PROJECT_ID" "$API_MODULE_ID" ./openapi.json > bundle.json
```

`cases.json` 是功能用例数组，模板需属于目标项目。未指定版本时，v3 服务端使用项目默认版本。`bundle.json` 包含接口定义及对应的接口用例。OpenAPI 输入也支持 URL，读取 YAML 需要为当前 Python 安装 PyYAML。需要补充场景或断言时，可按任务选择[功能用例模板](skills/references/ai-functional-case-prompt.md)或[接口用例模板](skills/references/ai-api-bundle-prompt.md)。

检查草稿后，按要导入的文件选择写入命令。

```bash
./scripts/ms.sh functional-case batch-create cases.json
./scripts/ms.sh api batch-create bundle.json
```

直接生成并写入时，功能用例使用 `generate-create`，OpenAPI 使用 `import-create`，各自的参数顺序与上面的草稿命令一致。

## v2 使用差异

v2 使用工作空间。通过 `./scripts/v2/ms.sh organization list` 查到工作空间 ID 后，可用 `project list <workspaceId>` 筛选项目。执行写入前，将 `METERSPHERE_PROJECT_ID` 设为目标项目。

**当前 v2 脚本的部分 multipart 写入会失败。** 原因是行尾注释截断了命令。附件上传已复现 `-H: command not found`，相同问题也影响功能用例创建和批量写入、OpenAPI 导入以及接口用例生成写入。

| 任务 | v2 命令与行为（省略 `./scripts/v2/ms.sh`） |
| --- | --- |
| 功能用例草稿 | `functional-case generate <projectId> <moduleId> <templateId> <需求文件>` 在本地生成 JSON |
| OpenAPI 导入 | `api import-generate <projectId> <spec> [moduleId]` 会先向实例写入定义，再输出用例计划。`api import-create` 还会写入用例 |
| 从已有接口定义生成用例 | `api-case generate-create <projectId> [definitionId ...]` 会写入用例。省略定义 ID 时处理项目中的全部 HTTP 定义 |
| 查询用例和评审 | `case-report-md` 和 `case-report` 的参数与 v3 相同。v2 的 `reviewed-summary` 还将有评审记录的用例计入已评审数 |
| 评论和附件 | `comment save <caseId> <文本>`、`comment list <caseId>`、`attachment list <caseId>`。下载使用 `attachment download <attachmentId> <isLocal> <outfile>`，`isLocal` 取自附件列表 |

有用例查看权限的成员可以看到该用例的评论和附件。要把对话 JSON 整理成 Markdown，可在技能目录执行 `python3 scripts/v2/ms_chat_log.py conversation.json`。网关前缀和重复导入时的定义 ID 解析见 [API 参考](skills/references/ms-api.md)。

## 开发与维护

更新 v3 索引后，同步修改本文的源码快照与路由数。以下命令从**仓库根目录**运行。测试使用本地样例、模拟命令和回环服务。Agent 的任务说明和提示模板见[技能入口](skills/SKILL.md)。

```bash
python3 tools/build_api_routes.py /path/to/metersphere
python3 -m pip install -r tests/v2/requirements-dev.txt
python3 -m pytest -q tests
```
