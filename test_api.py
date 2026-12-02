"""
Grain Shield 后端全链路自动化接口验收脚本 (test_api.py)

默认以内置隔离测试服务模式运行（自动基于 init.sql 初始化临时 SQLite 库并启动本地 Flask
HTTP 服务，无需预先依赖 MySQL/Redis），覆盖全部 7 大必测场景及扩展容错验证：
  1. 3 角色登录与错误密码 401 拦截
  2. RBAC 越权 403 拦截与 wh 粮库数据隔离
  3. 脏数据清洗拦截（空值/乱码/物理超限/负库存）与 simulate(dirty)
  4. 连续超标防抖触发告警（N=3）、正常值清零防抖与 600s 抑制防重
  5. 多线程并发重复确认告警拦截（条件更新防重）
  6. 调拨单防负数/同仓/库存不足拦截、事务扣减与作废回补
  7. 综合日志检索、真实 CSV 文件流导出、看板 12 点趋势及断连降级校验

用法：
  python test_api.py
  python test_api.py --base-url http://127.0.0.1:5000   # 也可对已运行服务直接验收
"""

import argparse
import csv
import io
import os
import re
import socket
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import requests
from werkzeug.serving import make_server

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _seed_from_init_sql(app) -> None:
    """使用 init.sql 中的真实初始数据填充测试库，确保账号密码与业务样本完全一致。"""
    from extensions import db
    from sqlalchemy import text

    sql_text = (BASE_DIR / "init.sql").read_text(encoding="utf-8")
    non_comment = "\n".join(
        line for line in sql_text.splitlines() if not line.strip().startswith("--")
    )
    dml_stmts = []
    for chunk in non_comment.split(";"):
        stmt = chunk.strip()
        if stmt and (
            stmt.upper().startswith("INSERT INTO")
            or stmt.upper().startswith("UPDATE ")
        ):
            dml_stmts.append(stmt)

    with app.app_context():
        db.create_all()
        db.session.execute(text("PRAGMA foreign_keys = ON"))
        for stmt in dml_stmts:
            db.session.connection().exec_driver_sql(stmt)
        db.session.commit()


class EmbeddedTestServer:
    """内置临时隔离测试服务器（支持真实 HTTP 多线程并发请求）。"""

    def __init__(self):
        self._tmpdir = tempfile.TemporaryDirectory(prefix="gs_test_")
        self.db_path = Path(self._tmpdir.name) / "test_grain_shield.db"
        self.port = _find_free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.app = None
        self._server = None
        self._thread = None

    def start(self):
        os.environ["SCHEDULER_ENABLED"] = "false"
        os.environ["USE_REDIS"] = "false"

        from app import create_app
        from utils.cache import cache

        self.app = create_app(
            "testing",
            config_override={
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{self.db_path.as_posix()}",
                "SQLALCHEMY_ENGINE_OPTIONS": {
                    "connect_args": {"check_same_thread": False, "timeout": 15}
                },
                "SCHEDULER_ENABLED": False,
                "USE_REDIS": False,
            },
        )
        cache.clear()
        _seed_from_init_sql(self.app)

        self._server = make_server("127.0.0.1", self.port, self.app, threaded=True)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

        # 等待服务就绪
        for _ in range(30):
            try:
                r = requests.get(f"{self.base_url}/api/v1/health", timeout=1)
                if r.status_code == 200:
                    return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("内置测试服务器启动超时")

    def stop(self):
        if self._server:
            self._server.shutdown()
        if self.app:
            with self.app.app_context():
                from extensions import db

                db.session.remove()
                db.engine.dispose()
        self._tmpdir.cleanup()


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _assert_api(resp: requests.Response, expected_http: int, expected_code: int = None):
    if expected_code is None:
        expected_code = expected_http
    assert resp.status_code == expected_http, (
        f"HTTP 状态码不符: 期望 {expected_http}, 实际 {resp.status_code}, body={resp.text}"
    )
    body = resp.json()
    assert body.get("code") == expected_code, (
        f"业务 code 不符: 期望 {expected_code}, 实际 {body}"
    )
    return body


def run_all_tests(base_url: str, embedded_app=None) -> None:
    print(f"开始执行 Grain Shield 全链路接口验收 -> {base_url}\n")

    # 0. 基础同源首页与健康检查
    r_home = requests.get(f"{base_url}/", timeout=5)
    assert r_home.status_code == 200 and "GRAIN SHIELD" in r_home.text
    health = _assert_api(requests.get(f"{base_url}/api/v1/health", timeout=5), 200)
    print(f"[PASS 0/8] 同源前端首页 & 健康检查正常 (cache_mode={health['data']['cache_mode']})")

    # 1. 3 角色登录 + 错误密码拦截
    r_bad_login = requests.post(
        f"{base_url}/api/v1/auth/login",
        json={"username": "admin", "password": "wrong_password"},
        timeout=5,
    )
    bad_body = _assert_api(r_bad_login, 401)
    assert "账号或密码错误" in bad_body["msg"]

    tokens = {}
    for uname, pwd, expected_role in [
        ("admin", "admin123", "admin"),
        ("dispatch", "dispatch123", "dispatch"),
        ("wh", "wh123", "wh"),
    ]:
        resp = requests.post(
            f"{base_url}/api/v1/auth/login",
            json={"username": uname, "password": pwd},
            timeout=5,
        )
        body = _assert_api(resp, 200)
        data = body["data"]
        assert data["token"] and data["user"]["role"] == expected_role
        tokens[expected_role] = data["token"]
    print("[PASS 1/8] 3 角色登录 (admin/dispatch/wh) 签发 JWT 及错误密码 401 拦截通过")

    # 2. 越权拦截 & wh 粮库数据隔离
    # 未登录访问受保护接口 -> 401
    _assert_api(requests.get(f"{base_url}/api/v1/users", timeout=5), 401)
    # wh / dispatch 越权访问管理员接口 -> 403
    _assert_api(
        requests.get(f"{base_url}/api/v1/users", headers=_headers(tokens["wh"]), timeout=5),
        403,
    )
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/users",
            headers=_headers(tokens["dispatch"]),
            json={"username": "illegal", "password": "123", "real_name": "非法", "role": "dispatch"},
            timeout=5,
        ),
        403,
    )
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/rules",
            headers=_headers(tokens["wh"]),
            json={
                "rule_name": "越权规则",
                "category": "temp",
                "operator": ">",
                "threshold": 30,
                "risk_level": "高",
            },
            timeout=5,
        ),
        403,
    )
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["admin"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": 1},
            timeout=5,
        ),
        403,
    )
    _assert_api(
        requests.put(
            f"{base_url}/api/v1/warehouses/1",
            headers=_headers(tokens["dispatch"]),
            json={"name": "调度员越权修改"},
            timeout=5,
        ),
        403,
    )
    # wh 数据隔离：粮库、库存、告警均只能看到 warehouse_id == 1
    wh_warehouses = _assert_api(
        requests.get(f"{base_url}/api/v1/warehouses", headers=_headers(tokens["wh"]), timeout=5),
        200,
    )["data"]
    wh_wh_list = wh_warehouses["items"] if isinstance(wh_warehouses, dict) and "items" in wh_warehouses else wh_warehouses
    assert len(wh_wh_list) == 1 and wh_wh_list[0]["id"] == 1

    wh_stocks = _assert_api(
        requests.get(f"{base_url}/api/v1/stocks", headers=_headers(tokens["wh"]), timeout=5),
        200,
    )["data"]
    wh_stock_list = wh_stocks["items"] if isinstance(wh_stocks, dict) and "items" in wh_stocks else wh_stocks
    assert wh_stock_list and all(item["warehouse_id"] == 1 for item in wh_stock_list)

    wh_alerts = _assert_api(
        requests.get(f"{base_url}/api/v1/alerts", headers=_headers(tokens["wh"]), timeout=5),
        200,
    )["data"]
    wh_alert_list = wh_alerts["items"] if isinstance(wh_alerts, dict) and "items" in wh_alerts else wh_alerts
    assert wh_alert_list and all(item["warehouse_id"] == 1 for item in wh_alert_list)

    # admin 不可直接确认告警 -> 403
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/alerts/1/confirm",
            headers=_headers(tokens["admin"]),
            json={"remark": "管理员越权确认"},
            timeout=5,
        ),
        403,
    )
    print("[PASS 2/8] RBAC 越权拦截 (401/403) 与 wh 角色单仓数据隔离验证通过")

    # 3. 脏数据清洗拦截
    dirty_cases = [
        {"warehouse_id": 2, "temp": None, "humidity": 55},         # 空值
        {"warehouse_id": 2, "temp": "abc乱码", "humidity": 55},    # 非数字乱码
        {"warehouse_id": 2, "temp": 999.9, "humidity": 55},        # 温度物理超限
        {"warehouse_id": 2, "temp": 25.0, "humidity": 150.0},      # 湿度物理超限
        {"warehouse_id": 2, "temp": 25.0, "humidity": 55.0, "grain_type": "稻谷", "quantity": -10},  # 负库存
    ]
    for case in dirty_cases:
        r = requests.post(f"{base_url}/api/v1/collect/iot", json=case, timeout=5)
        _assert_api(r, 400)

    sim_dirty = _assert_api(
        requests.post(f"{base_url}/api/v1/collect/simulate", json={"mode": "dirty", "warehouse_id": 2}, timeout=5),
        200,
    )["data"]
    assert sim_dirty["accepted"] == 0 and len(sim_dirty["rejected"]) >= 3
    print("[PASS 3/8] 脏数据清洗（空值/乱码/温度超限/湿度超限/负库存）全拦截返回 400 且服务零崩溃")

    # 4. 连续超标防抖触发告警 (N=3) + 正常值清零 + 600s 抑制
    # 4a) 正常值清零测试（3 号粮库：超标 2 次 -> 正常 1 次清零 -> 再超标 1 次不应触发）
    for temp_val in [35.0, 35.2, 20.0, 35.5]:
        res = _assert_api(
            requests.post(
                f"{base_url}/api/v1/collect/iot",
                json={"warehouse_id": 3, "temp": temp_val, "humidity": 50.0},
                timeout=5,
            ),
            200,
        )["data"]
        assert len(res.get("triggered_alerts", [])) == 0, f"3号库防抖清零失效: {res}"

    # 4b) 连续 3 次超标防抖触发（2 号粮库命中 rule_id=1: temp >= 30, trigger_count=3）
    res1 = _assert_api(
        requests.post(f"{base_url}/api/v1/collect/iot", json={"warehouse_id": 2, "temp": 34.5, "humidity": 58.0}, timeout=5),
        200,
    )["data"]
    assert len(res1.get("triggered_alerts", [])) == 0

    res2 = _assert_api(
        requests.post(f"{base_url}/api/v1/collect/iot", json={"warehouse_id": 2, "temp": 35.1, "humidity": 58.0}, timeout=5),
        200,
    )["data"]
    assert len(res2.get("triggered_alerts", [])) == 0

    res3 = _assert_api(
        requests.post(f"{base_url}/api/v1/collect/iot", json={"warehouse_id": 2, "temp": 36.2, "humidity": 58.0}, timeout=5),
        200,
    )["data"]
    triggered = res3.get("triggered_alerts", [])
    assert len(triggered) == 1, f"连续第 3 次超标应精确触发 1 条告警，实际: {triggered}"
    new_alert_id = triggered[0]["id"]
    assert triggered[0]["status"] == "PENDING" and triggered[0]["warehouse_id"] == 2

    # 4c) 10 分钟（600s）抑制期内再连续超标 3 次也不重复生成告警
    for _ in range(3):
        res_sup = _assert_api(
            requests.post(f"{base_url}/api/v1/collect/iot", json={"warehouse_id": 2, "temp": 37.0, "humidity": 58.0}, timeout=5),
            200,
        )["data"]
        assert len(res_sup.get("triggered_alerts", [])) == 0, f"抑制期防重失效: {res_sup}"
    print(f"[PASS 4/8] 连续超标防抖 (N=3 触发告警 #{new_alert_id})、正常值清零与 600s 抑制防重验证通过")

    # 5. 多线程并发重复确认拦截（条件更新 WHERE id=:id AND status='PENDING'）
    def _confirm_once(idx: int):
        resp = requests.post(
            f"{base_url}/api/v1/alerts/{new_alert_id}/confirm",
            headers=_headers(tokens["dispatch"]),
            json={"remark": f"并发处置线程-{idx}"},
            timeout=10,
        )
        return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_confirm_once, i) for i in range(6)]
        results = [f.result() for f in futures]

    success_cnt = sum(1 for status, body in results if status == 200 and body.get("code") == 200)
    reject_cnt = sum(
        1
        for status, body in results
        if status == 400 and body.get("code") == 400 and "无需重复确认" in body.get("msg", "")
    )
    assert success_cnt == 1 and reject_cnt == 5, (
        f"并发防重结果异常: success={success_cnt}, reject={reject_cnt}, details={results}"
    )
    print("[PASS 5/8] 6 线程并发确认同一告警：仅 1 次成功、5 次被条件更新拦截返回 400")

    # 6. 库存不足拦截 + 防负数/同仓校验 + 调拨事务扣减与作废回补
    # 6a) 负数/零拦截
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": -50},
            timeout=5,
        ),
        400,
    )
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": 0},
            timeout=5,
        ),
        400,
    )
    # 6b) 同仓调拨拦截
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 1, "grain_type": "玉米", "quantity": 100},
            timeout=5,
        ),
        400,
    )
    # 6c) 库存不足拦截（1 号库玉米初始 4200 吨）
    insuff_body = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": 99999},
            timeout=5,
        ),
        400,
    )
    assert "库存不足" in insuff_body["msg"]

    # 6d) 合法创建调拨单扣减库存 -> 作废回补库存
    def _get_wh1_corn_qty() -> float:
        data = _assert_api(
            requests.get(
                f"{base_url}/api/v1/stocks",
                params={"warehouse_id": 1, "grain_type": "玉米"},
                headers=_headers(tokens["dispatch"]),
                timeout=5,
            ),
            200,
        )["data"]
        items = data["items"] if isinstance(data, dict) and "items" in data else data
        return float(items[0]["quantity"])

    before_qty = _get_wh1_corn_qty()
    order_data = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": 200},
            timeout=5,
        ),
        200,
    )["data"]
    order_id = order_data["id"]
    after_create_qty = _get_wh1_corn_qty()
    assert abs((before_qty - 200.0) - after_create_qty) < 1e-6, (
        f"调拨扣减不准确: before={before_qty}, after={after_create_qty}"
    )

    cancel_data = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/{order_id}/cancel",
            headers=_headers(tokens["dispatch"]),
            json={"reason": "集成测试作废，验证库存回补"},
            timeout=5,
        ),
        200,
    )["data"]
    assert cancel_data["status"] == "已作废"
    after_cancel_qty = _get_wh1_corn_qty()
    assert abs(before_qty - after_cancel_qty) < 1e-6, (
        f"作废回补不准确: before={before_qty}, after_cancel={after_cancel_qty}"
    )
    print(f"[PASS 6/8] 调拨负数/同仓/库存不足拦截、事务扣减 ({before_qty}->{after_create_qty}) 与作废回补 ({after_cancel_qty}) 验证通过")

    dispatched_order = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 1, "to_warehouse_id": 2, "grain_type": "玉米", "quantity": 10},
            timeout=5,
        ),
        200,
    )["data"]
    assert dispatched_order.get("from_warehouse_lng") is not None and dispatched_order.get("to_warehouse_lng") is not None
    # 未发车不可直接完成
    _assert_api(
        requests.put(
            f"{base_url}/api/v1/transfers/{dispatched_order['id']}",
            headers=_headers(tokens["dispatch"]),
            json={"status": "已完成"},
            timeout=5,
        ),
        400,
    )
    # 发车权已调整至对应调出粮库管理员，全局调度员发车返回 403
    _assert_api(
        requests.put(
            f"{base_url}/api/v1/transfers/{dispatched_order['id']}",
            headers=_headers(tokens["dispatch"]),
            json={"status": "运输中"},
            timeout=5,
        ),
        403,
    )
    # 调出粮库管理员(1号库 wh)发车成功
    _assert_api(
        requests.put(
            f"{base_url}/api/v1/transfers/{dispatched_order['id']}",
            headers=_headers(tokens["wh"]),
            json={"status": "运输中"},
            timeout=5,
        ),
        200,
    )
    # wh 查询调拨单应包含起终点坐标，确保在途运输地图完整显示
    wh_tr_items = _assert_api(
        requests.get(
            f"{base_url}/api/v1/transfers",
            headers=_headers(tokens["wh"]),
            timeout=5,
        ),
        200,
    )["data"]["items"]
    assert any(
        it["id"] == dispatched_order["id"]
        and it.get("from_warehouse_lng") is not None
        and it.get("to_warehouse_lng") is not None
        for it in wh_tr_items
    )
    in_transit_cancel = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/{dispatched_order['id']}/cancel",
            headers=_headers(tokens["dispatch"]),
            json={"reason": "不允许对已出库单据直接作废"},
            timeout=5,
        ),
        400,
    )
    assert "已发车" in in_transit_cancel["msg"]
    print("[PASS 6d.2] 发车权归属调出粮库管理员(dispatch返403/wh成功)、在途坐标齐全、已发车禁作废通过")

    # 6d.3) 超额风险规则（库容使用率 >= 100%）实时触发校验
    cap_rule = _assert_api(
        requests.post(
            f"{base_url}/api/v1/rules",
            headers=_headers(tokens["admin"]),
            json={
                "rule_name": "库存超额预警",
                "category": "stock",
                "operator": ">=",
                "threshold": 100,
                "risk_level": "高",
                "trigger_count": 3,
                "duration_min": 10,
            },
            timeout=5,
        ),
        200,
    )["data"]
    # 1 号粮库总库容 50000 吨，wh 入库 60000 吨使库容使用率 > 100%
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/stocks/2/movement",
            headers=_headers(tokens["wh"]),
            json={"movement_type": "IN", "quantity": 60000, "remark": "超额测试入库"},
            timeout=5,
        ),
        200,
    )
    cap_alerts = _assert_api(
        requests.get(
            f"{base_url}/api/v1/alerts",
            params={"status": "PENDING"},
            headers=_headers(tokens["dispatch"]),
            timeout=5,
        ),
        200,
    )["data"]["items"]
    assert any(
        a["rule_id"] == cap_rule["id"] and a["warehouse_id"] == 1 and "库容使用率" in a["metric_value"]
        for a in cap_alerts
    ), f"超额风险规则未触发告警: {cap_alerts}"
    # 清理超额测试库存，恢复 1 号库正常
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/stocks/2/movement",
            headers=_headers(tokens["wh"]),
            json={"movement_type": "OUT", "quantity": 60000, "remark": "超额测试回收"},
            timeout=5,
        ),
        200,
    )
    print("[PASS 6d.3] 库存超额风险规则（库容使用率 >= 100%）实时触发高危告警通过")

    # 6e) 本库负责人提交补库申请，调度员审批并选定供粮库；管理员业务只读。
    request_data = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/requests",
            headers=_headers(tokens["wh"]),
            json={
                # 服务端应忽略客户端仓库字段，目标固定为账号绑定的 1 号库。
                "from_warehouse_id": 3,
                "to_warehouse_id": 3,
                "grain_type": "玉米",
                "quantity": 10,
            },
            timeout=5,
        ),
        200,
    )["data"]
    assert request_data["from_warehouse_id"] is None
    assert request_data["to_warehouse_id"] == 1
    request_id = request_data["id"]
    wh_requests = _assert_api(
        requests.get(
            f"{base_url}/api/v1/transfers/requests",
            headers=_headers(tokens["wh"]),
            timeout=5,
        ),
        200,
    )["data"]["items"]
    assert all(item["to_warehouse_id"] == 1 for item in wh_requests)
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/requests/{request_id}/approve",
            headers=_headers(tokens["admin"]),
            json={"from_warehouse_id": 3},
            timeout=5,
        ),
        403,
    )
    approved = _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/requests/{request_id}/approve",
            headers=_headers(tokens["dispatch"]),
            json={"from_warehouse_id": 3},
            timeout=5,
        ),
        200,
    )["data"]
    assert approved["request"]["status"] == "已批准"
    assert approved["order"]["from_warehouse_id"] == 3
    assert approved["order"]["to_warehouse_id"] == 1
    _assert_api(
        requests.post(
            f"{base_url}/api/v1/transfers/{approved['order']['id']}/cancel",
            headers=_headers(tokens["dispatch"]),
            json={"reason": "集成测试回收审批生成的待执行调拨单"},
            timeout=5,
        ),
        200,
    )
    print("[PASS 6e] 补库申请隔离、调度审批生成调拨单与管理员只读权限通过")

    # 6f) 仓库停用保留档案，可由系统管理员重新启用。
    created_warehouse = _assert_api(
        requests.post(
            f"{base_url}/api/v1/warehouses",
            headers=_headers(tokens["admin"]),
            json={
                "name": "临时停用校验库",
                "address": "测试地址",
                "lng": 110.0,
                "lat": 35.0,
                "capacity": 100,
                "type": "测试库",
                "manager_name": "测试负责人",
            },
            timeout=5,
        ),
        200,
    )["data"]
    warehouse_id = created_warehouse["id"]
    _assert_api(
        requests.delete(
            f"{base_url}/api/v1/warehouses/{warehouse_id}",
            headers=_headers(tokens["admin"]),
            timeout=5,
        ),
        200,
    )
    inactive_warehouses = _assert_api(
        requests.get(
            f"{base_url}/api/v1/warehouses",
            params={"include_inactive": "1"},
            headers=_headers(tokens["admin"]),
            timeout=5,
        ),
        200,
    )["data"]["items"]
    inactive = next(item for item in inactive_warehouses if item["id"] == warehouse_id)
    assert inactive["is_active"] is False
    _assert_api(
        requests.put(
            f"{base_url}/api/v1/warehouses/{warehouse_id}",
            headers=_headers(tokens["admin"]),
            json={"is_active": True},
            timeout=5,
        ),
        200,
    )
    print("[PASS 6f] 粮库软停用、历史档案保留与重新启用通过")

    # 6g) 停用账号后，已签发的旧 token 立即失效。
    disabled_user = _assert_api(
        requests.post(
            f"{base_url}/api/v1/users",
            headers=_headers(tokens["admin"]),
            json={
                "username": "disable_token_test",
                "password": "temporary123",
                "real_name": "停用令牌校验",
                "role": "dispatch",
            },
            timeout=5,
        ),
        200,
    )["data"]
    disabled_login = _assert_api(
        requests.post(
            f"{base_url}/api/v1/auth/login",
            json={"username": "disable_token_test", "password": "temporary123"},
            timeout=5,
        ),
        200,
    )["data"]
    _assert_api(
        requests.delete(
            f"{base_url}/api/v1/users/{disabled_user['id']}",
            headers=_headers(tokens["admin"]),
            timeout=5,
        ),
        200,
    )
    _assert_api(
        requests.get(
            f"{base_url}/api/v1/dashboard/overview",
            headers=_headers(disabled_login["token"]),
            timeout=5,
        ),
        401,
    )
    print("[PASS 6g] 账号软停用后旧登录令牌立即失效通过")

    # 7. 日志检索 & CSV 文件流导出
    logs_resp = _assert_api(
        requests.get(f"{base_url}/api/v1/logs", headers=_headers(tokens["admin"]), timeout=5),
        200,
    )["data"]
    log_items = logs_resp["items"] if isinstance(logs_resp, dict) and "items" in logs_resp else logs_resp
    assert len(log_items) >= 5

    csv_resp = requests.get(
        f"{base_url}/api/v1/logs/export",
        headers=_headers(tokens["admin"]),
        timeout=5,
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("Content-Type", "").lower()
    assert ".csv" in csv_resp.headers.get("Content-Disposition", "").lower()
    csv_text = csv_resp.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert len(rows) >= 6 and len(rows[0]) >= 5, f"CSV 内容行数或列数不足: {rows[:3]}"
    print(f"[PASS 7/8] 综合日志检索与 CSV 文件流导出验证通过 (导出 {len(rows) - 1} 条记录)")

    # 8. 综合看板聚合（12 点趋势）+ 外部 API 断连降级 & 定时超时扫描（内置模式执行）
    ov_before = _assert_api(
        requests.get(f"{base_url}/api/v1/dashboard/overview", headers=_headers(tokens["dispatch"]), timeout=5),
        200,
    )["data"]
    assert len(ov_before["env_trend"]) == 12
    assert ov_before["data_source_health"] in ("NORMAL", "DEGRADED")

    if embedded_app is not None:
        from clients.external_api import pull_weather_and_traffic
        from extensions import db
        from models import RiskAlert
        from services.alert_engine import scan_pending_alerts_timeout

        # 外部 API（mock 域名不可达）超时降级为 DISCONNECTED，且主服务不崩溃
        pull_weather_and_traffic(app=embedded_app)
        ov_after = _assert_api(
            requests.get(f"{base_url}/api/v1/dashboard/overview", headers=_headers(tokens["dispatch"]), timeout=5),
            200,
        )["data"]
        assert ov_after["data_source_health"] == "DEGRADED", (
            f"外部 API 断连后看板应降级为 DEGRADED，实际: {ov_after['data_source_health']}"
        )

        # 定时扫描超时未处理告警更新 last_remind_at
        with embedded_app.app_context():
            pending_alert = RiskAlert.query.filter_by(status="PENDING").first()
            pending_alert.created_at = datetime.now() - timedelta(minutes=30)
            pending_alert.last_remind_at = None
            db.session.commit()
            reminded = scan_pending_alerts_timeout(app=embedded_app, timeout_minutes=10)
            assert reminded >= 1
            db.session.refresh(pending_alert)
            assert pending_alert.last_remind_at is not None

        print("[PASS 8/8] 综合看板 12 点趋势、外部 API 断连降级 (DEGRADED) 与超时告警提醒扫描验证通过")
    else:
        print("[PASS 8/8] 综合看板 12 点趋势与健康标识验证通过（外部服务模式跳过内部任务直调）")

    print("\nALL TESTS PASSED! 全链路自动化接口验收 8/8 项全部通过。")


def main():
    parser = argparse.ArgumentParser(description="Grain Shield 全链路自动化接口测试脚本")
    parser.add_argument(
        "--base-url",
        default=None,
        help="指定已运行的后端地址（如 http://127.0.0.1:5000）；不传则自动启动内置隔离测试服务",
    )
    args = parser.parse_args()

    if args.base_url:
        run_all_tests(args.base_url.rstrip("/"))
        return

    server = EmbeddedTestServer()
    try:
        server.start()
        run_all_tests(server.base_url, embedded_app=server.app)
    finally:
        server.stop()


if __name__ == "__main__":
    main()
