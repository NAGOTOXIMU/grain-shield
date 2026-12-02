#!/usr/bin/env python3
"""
Grain Shield 独立命令行多源数据模拟推送脚本

用法示例：
  python mock_simulator.py --mode normal --warehouse-id 1 --count 3 --interval 0.5
  python mock_simulator.py --mode storm --warehouse-id 1 --count 3 --interval 0.5
  python mock_simulator.py --mode dirty --warehouse-id 1 --count 4 --interval 0.3
"""

import argparse
import json
import sys
import time
from typing import Any, Dict, List

import requests

DEFAULT_URL = "http://127.0.0.1:5000/api/v1/collect/iot"


def build_payloads(mode: str, warehouse_id: int, count: int) -> List[Dict[str, Any]]:
    """根据模拟模式构造待推送的 IoT 数据包列表。"""
    payloads: List[Dict[str, Any]] = []

    if mode == "normal":
        for i in range(count):
            payloads.append(
                {
                    "warehouse_id": warehouse_id,
                    "temp": round(22.0 + (i % 5) * 0.3, 2),
                    "humidity": round(54.0 + (i % 5) * 0.8, 2),
                }
            )
    elif mode == "storm":
        for i in range(count):
            payloads.append(
                {
                    "warehouse_id": warehouse_id,
                    "temp": round(36.5 + i * 0.4, 2),
                    "humidity": round(82.0 + i * 1.2, 2),
                }
            )
    elif mode == "dirty":
        templates: List[Dict[str, Any]] = [
            {"warehouse_id": warehouse_id, "temp": None, "humidity": ""},
            {"warehouse_id": warehouse_id, "temp": "abc", "humidity": "NaN"},
            {"warehouse_id": warehouse_id, "temp": 999, "humidity": -10},
            {
                "warehouse_id": warehouse_id,
                "temp": 25.0,
                "humidity": 55.0,
                "grain_type": "小麦",
                "quantity": -200,
            },
        ]
        for i in range(count):
            payloads.append(dict(templates[i % len(templates)]))
    else:
        raise ValueError(f"不支持的模拟模式: {mode}")

    return payloads


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Grain Shield IoT 多源数据模拟推送工具"
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"目标采集接口 URL（默认: {DEFAULT_URL}）",
    )
    parser.add_argument(
        "--mode",
        choices=["normal", "storm", "dirty"],
        default="normal",
        help="模拟模式: normal(正常) / storm(连续高温高湿) / dirty(脏数据校验)",
    )
    parser.add_argument(
        "--warehouse-id",
        type=int,
        default=1,
        help="目标粮库 ID（默认: 1）",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=3,
        help="推送次数（默认: 3）",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.5,
        help="每次推送间隔秒数（默认: 0.5）",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv)
    if args.count < 1:
        print("[ERROR] --count 必须 >= 1", file=sys.stderr)
        return 1
    if args.interval < 0:
        print("[ERROR] --interval 不能为负数", file=sys.stderr)
        return 1

    payloads = build_payloads(args.mode, args.warehouse_id, args.count)
    print(
        f"=== Grain Shield 模拟推送开始 | mode={args.mode} | "
        f"warehouse_id={args.warehouse_id} | count={args.count} | url={args.url} ==="
    )

    ok_count = 0
    rejected_count = 0
    error_count = 0

    for idx, payload in enumerate(payloads, start=1):
        print(f"\n[{idx}/{len(payloads)}] 请求负载: {json.dumps(payload, ensure_ascii=False)}")
        try:
            resp = requests.post(args.url, json=payload, timeout=5)
            try:
                body_str = json.dumps(resp.json(), ensure_ascii=False)
            except ValueError:
                body_str = resp.text
            print(f"    HTTP {resp.status_code} | 响应: {body_str}")
            if 200 <= resp.status_code < 300:
                ok_count += 1
            else:
                rejected_count += 1
        except requests.RequestException as exc:
            error_count += 1
            print(f"    [REQUEST ERROR] 请求失败: {exc}", file=sys.stderr)

        if idx < len(payloads) and args.interval > 0:
            time.sleep(args.interval)

    print(
        f"\n=== 推送完成 | 成功: {ok_count} | 拦截/非2xx: {rejected_count} | 网络异常: {error_count} ==="
    )
    return 0 if error_count == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
