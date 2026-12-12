#!/usr/bin/env python3
"""西班牙语图片文章 -> 逐句中文翻译 + 词义讲解。

用法:
    export ANTHROPIC_API_KEY=sk-ant-...
    python translate_es.py 文章.jpg                # 输出到终端
    python translate_es.py 文章.png -o 结果.md      # 同时保存为 Markdown
    python translate_es.py a.jpg b.jpg -o out.md   # 多张图片依次处理
"""
import argparse
import base64
import json
import mimetypes
import re
import sys
from pathlib import Path

import anthropic

MODEL = "claude-sonnet-5-5"

PROMPT = """这是一张包含西班牙语文章的图片。请：
1. 识别图片中的全部西班牙语文字（忽略页码、水印等无关内容）。
2. 按句子切分，逐句给出中文翻译（准确自然）。
3. 对每个句子，列出值得学习的词汇/短语（实词、动词变位、固定搭配；省略 el/la/de 等过于简单的词），
   给出：原形、在本句中的形式、词性、中文词义。动词请注明原形与时态/人称。
4. 如有语法难点，用一句中文简要说明，没有则留空。

只输出 JSON，不要任何其他文字，格式：
{"title": "文章标题或空字符串",
 "sentences": [
  {"es": "原句", "zh": "中文翻译",
   "words": [{"word": "句中形式", "lemma": "原形", "pos": "词性", "zh": "中文词义"}],
   "grammar": "语法说明或空字符串"}
 ]}"""


def load_image(path: Path) -> dict:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    if mime not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
        sys.exit(f"不支持的图片格式: {path}")
    data = base64.standard_b64encode(path.read_bytes()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}}


def analyze(client: anthropic.Anthropic, path: Path, model: str) -> dict:
    resp = client.messages.create(
        model=model,
        max_tokens=16000,
        messages=[{"role": "user", "content": [load_image(path), {"type": "text", "text": PROMPT}]}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        sys.exit(f"模型返回的不是合法 JSON:\n{text}")


def to_markdown(name: str, result: dict) -> str:
    out = [f"# {result.get('title') or name}", ""]
    for i, s in enumerate(result.get("sentences", []), 1):
        out += [f"## {i}. {s['es']}", "", f"**译文：** {s['zh']}", ""]
        if s.get("words"):
            out += ["| 单词 | 原形 | 词性 | 词义 |", "|---|---|---|---|"]
            for w in s["words"]:
                out.append(f"| {w['word']} | {w['lemma']} | {w['pos']} | {w['zh']} |")
            out.append("")
        if s.get("grammar"):
            out += [f"> 语法：{s['grammar']}", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="西班牙语图片 -> 逐句中文翻译与词义")
    ap.add_argument("images", nargs="+", type=Path)
    ap.add_argument("-o", "--output", type=Path, help="保存 Markdown 文件")
    ap.add_argument("--model", default=MODEL)
    args = ap.parse_args()

    client = anthropic.Anthropic()  # 读取 ANTHROPIC_API_KEY
    parts = []
    for img in args.images:
        print(f"处理中: {img} ...", file=sys.stderr)
        parts.append(to_markdown(img.name, analyze(client, img, args.model)))
    md = "\n\n---\n\n".join(parts)
    print(md)
    if args.output:
        args.output.write_text(md, encoding="utf-8")
        print(f"\n已保存到 {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
