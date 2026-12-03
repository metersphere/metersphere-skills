---
name: metersphere
description: 查找 MeterSphere v3 API，查询项目、用例、评审和缺陷，根据需求或 OpenAPI 生成并导入测试资产。支持 v2 专用命令。
---

# MeterSphere

命令从本技能目录运行。v3 用 `./scripts/ms.sh`，v2 用 `./scripts/v2/ms.sh`。各入口的 `help` 列出对应命令。联网操作从环境变量或技能目录的 `.env` 读取 `METERSPHERE_BASE_URL`、`METERSPHERE_ACCESS_KEY`、`METERSPHERE_SECRET_KEY`。使用目标实例的地址，密钥留在本地签名。

## 查 v3 API

`routes` 离线查询随包提供的 v3.x 源码索引，无需凭证。直接搜索即可，无需读取整份索引。

```bash
./scripts/ms.sh routes
./scripts/ms.sh routes --module test-plan 测试计划 分页 --limit 5
./scripts/ms.sh routes --detail /functional/case/page
```

无参数看模块，多个关键词须同时命中。需要调用时，按结果确认 HTTP 方法、路径和用途。`--detail` 给出处理方法，字段和必填项以相应版本的请求类为准。已有封装优先用下表命令。其余普通 JSON 请求可用 `./scripts/ms.sh raw <METHOD> <PATH> [JSON]`，先替换路径占位符。GET 也可能触发删除或执行，按操作说明判断。普通分页请求示例见 [API 参考](references/ms-api.md)。当前实例支持的接口取决于部署版本。

## 常用任务

下表省略 v3 入口 `./scripts/ms.sh`。

| 任务 | 命令 |
| --- | --- |
| 找项目、模块、模板 ID | `project list`，按需执行 `functional-module list <projectId>`、`api-module list <projectId>` 或 `functional-template list <projectId>` |
| 查用例或接口定义 | `functional-case`、`api-case` 或 `api` 接 `list '<JSON>'` 或 `get <id>` |
| 查单条功能用例、缺陷和评审 | `case-report-md <projectId> <caseId>`，需要 JSON 时用 `case-report` |
| 统计已完成评审的用例 | `reviewed-summary <projectId> [keyword]`。v3 按 PASS、UN_PASS 计数。只问参加过哪些评审时查 `functional-case-review list '{"caseId":"<id>"}'` |
| 需求生成功能用例草稿 | `functional-case generate <projectId> <moduleId> <templateId> <需求文件> > cases.json` |
| OpenAPI 生成接口定义和用例草稿 | `api import-generate <projectId> <moduleId> <OpenAPI文件或URL> > bundle.json` |

v3 功能用例须指定目标项目的模板 ID。`versionId` 省略时由服务端选择项目默认版本。用户要求写入时，对应执行 `functional-case batch-create cases.json` 或 `api batch-create bundle.json`。查询回复给出相关名称、ID、状态和数量。

仅在增强草稿时读取对应模板：[功能用例](references/ai-functional-case-prompt.md) 或 [接口定义与用例](references/ai-api-bundle-prompt.md)。

## v2 差异

v2 项目归属工作空间。写入前显式设置目标 `METERSPHERE_PROJECT_ID`。v2 的 `api import-generate <projectId> <spec> [moduleId]` 会先向实例导入定义，再输出用例计划。只要本地草稿时不要运行这条命令。基于已有定义写入用例用 `api-case generate-create <projectId> <definitionId>...`。省略定义 ID 将处理整个项目。

v2 的 `reviewed-summary` 还把有评审记录的用例计入已评审数。评论和附件通过 `comment`、`attachment` 子命令管理，能查看用例的成员也能看到评论和附件。整理对话附件可用 `scripts/v2/ms_chat_log.py`。增强草稿时，按任务选 [v2 功能用例](references/ai-v2-functional-case-prompt.md)、[单个接口](references/ai-v2-api-case-prompt.md) 或 [模块接口](references/ai-module-api-case-prompt.md)。排查导入后定义 ID 或网关前缀时，见 [API 参考的 v2 导入说明](references/ms-api.md)。
