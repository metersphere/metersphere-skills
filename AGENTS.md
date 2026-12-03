# metersphere-skills

本仓库分发一个中文 Agent Skill。安装包是 `skills/`，说明入口是 `skills/SKILL.md`，分发元数据在 `skills/skill-metadata.json`。开发工具和测试留在仓库根目录。

## CLI 与接口

- 从技能目录用 `./scripts/ms.sh` 操作 v3，用 `./scripts/v2/ms.sh` 操作 v2。两个入口各有 `help`。独立的 `ms.py` 只提供部分 v3 命令。
- 查找 v3 路径先用 `./scripts/ms.sh routes [关键词 ...]`。只在需要核对参数时加 `--detail`。用 `python3 tools/build_api_routes.py /path/to/metersphere` 更新分发索引并同步 README 中的源码版本。
- v3 直接使用控制器路径，例如 `/api/definition/page`。v2 的服务网关另有前缀，接口定义导入与持久化 ID 的处理见 `skills/references/ms-api.md`。
- 沿用脚本的逐请求 AK/SK 签名。凭证取自进程环境或安装目录的 `.env`。路由查询须能在没有凭证、实例或源码的环境中运行。
- v3 功能用例创建需要 multipart 的 `request` JSON 分段。模板属于目标项目，未指定版本时后端选择项目默认版本。v2 写入按已有子命令的项目校验执行。
- 回答时只列用户需要的名称、ID、状态和数量。用例参与过评审和完成评审是两个口径，版本差异见技能入口。提示模板按任务单独读取。

## 验证

在仓库根目录运行 `python3 -m pytest -q tests`。测试使用本地数据、模拟命令或回环服务。脚本帮助、报错和用户文档使用中文。
