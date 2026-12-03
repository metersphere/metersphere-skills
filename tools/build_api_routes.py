#!/usr/bin/env python3
"""从 MeterSphere v3 的 Spring 控制器生成技能的离线路由索引。"""

import argparse
import re
from pathlib import Path


DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "skills/references/api-routes.tsv"
HEADER = "module\tmethod\tpath\tsummary\thandler\tinput"
# 跳过注释，保留字符串中的 //、/** 和注解参数。
JAVA_LITERAL_OR_COMMENT = re.compile(r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\n]*|/\*.*?\*/""", re.S)
MAPPING = re.compile(r"^[ \t]*@(Request|Get|Post|Put|Patch|Delete)Mapping\b([^\n]*)", re.M)
PATH_ARGS = re.compile(r'\(\s*(?:(?:value|path)\s*=\s*)?"([^"]*)"(?:\s*,\s*consumes\s*=\s*\{[^}]*\})?\s*\)')
METHOD_ARGS = re.compile(r"\(\s*method\s*=\s*RequestMethod\.(\w+)\s*\)")
DECLARATION = re.compile(
    r"^[ \t]*(?:public|protected|private)\s+[\w<>,.?\[\] \t]+?\s+(\w+)\s*"
    r"\((.*?)\)\s*(?:throws\s+[\w.,\s]+)?\{", re.M | re.S
)
SUMMARY = re.compile(r'^[ \t]*@Operation\(\s*summary\s*=\s*"([^"\n]*)"', re.M)


def parse_mapping(match):
    kind, args = match.group(1), match.group(2).strip()
    method = "*" if kind == "Request" else kind.upper()
    if not args and match.string[match.end():].lstrip().startswith("("):
        raise ValueError(f"无法解析跨行声明 @{kind}Mapping")
    if not args or args == "()":
        return method, ""
    path = PATH_ARGS.fullmatch(args)
    if path:
        return method, path.group(1)
    explicit_method = METHOD_ARGS.fullmatch(args)
    if kind == "Request" and explicit_method:
        return explicit_method.group(1), ""
    raise ValueError(f"未识别的映射声明 {match.group().strip()}")


def controller_routes(source, module):
    source = JAVA_LITERAL_OR_COMMENT.sub(lambda m: " " if m[0].startswith("/") else m[0], source)
    controller = re.search(r"\bpublic\s+class\s+(\w+)", source)
    if not controller:
        raise ValueError("无法定位控制器类")
    prefix = ""
    class_mappings = list(MAPPING.finditer(source, 0, controller.start()))
    if class_mappings:
        method, prefix = parse_mapping(class_mappings[0])
        if len(class_mappings) != 1 or method != "*":
            raise ValueError("无法解析类级映射")

    previous = controller.end()
    for handler in DECLARATION.finditer(source, previous):
        mappings = list(MAPPING.finditer(source, previous, handler.start()))
        summary = SUMMARY.search(source, previous, handler.start())
        previous = handler.end()
        if not mappings:
            continue
        if len(mappings) != 1:
            raise ValueError(f"无法将映射与方法 {handler[1]} 一一对应")
        method, suffix = parse_mapping(mappings[0])
        path = "/" + "/".join(p.strip("/") for p in (prefix, suffix) if p.strip("/"))
        yield (module, method, path, summary[1] if summary else "",
               f"{controller[1]}#{handler[1]}", " ".join(handler[2].split()) or "-")
    if MAPPING.search(source, previous):
        raise ValueError("文件末尾有未解析的映射")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="MeterSphere 源码根目录")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    backend = args.source / "backend"
    routes = {}
    for file in backend.glob("**/src/main/java/**/*.java"):
        source = file.read_text(encoding="utf-8")
        if not re.search(r"^[ \t]*@(?:RestController|Controller)\b", source, re.M):
            continue
        parts = file.relative_to(backend).parts
        module = parts[1] if parts[0] == "services" else parts[0]
        try:
            for row in controller_routes(source, module):
                key = row[1:3]
                if key in routes:
                    raise ValueError(f"重复路由 {' '.join(key)}：{routes[key][4]} 和 {row[4]}")
                routes[key] = row
        except ValueError as error:
            parser.exit(1, f"{file}: {error}\n")
    if not routes:
        parser.error(f"{backend} 下没有找到控制器路由")
    rows = sorted(routes.values(), key=lambda row: (row[0], row[2], row[1]))
    args.output.write_text(HEADER + "\n" + "".join("\t".join(row) + "\n" for row in rows), encoding="utf-8")
    print(f"{len(rows)} 条路由 → {args.output}")


if __name__ == "__main__":
    main()
