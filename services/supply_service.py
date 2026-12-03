import heapq
import logging
import math
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models.business import AlertRule, RiskAlert, TransferOrder, Vehicle
from models.monitor import GrainStock, RegionRisk, TransportRoute, Warehouse

logger = logging.getLogger(__name__)

# 风险等级严重度排序
RISK_LEVEL_RANK: Dict[str, int] = {
    "无": 0,
    "黄": 1,
    "橙": 2,
    "红": 3,
}

# 4 大战略海域标准名
SEA_NAMES: Tuple[str, ...] = ("渤海海域", "黄海海域", "东海海域", "南海海域")

# 区域简称/别名 -> 标准名称映射
REGION_ALIASES: Dict[str, str] = {
    "全国": "全国",
    "中国": "全国",
    "渤海": "渤海海域",
    "渤海海域": "渤海海域",
    "黄海": "黄海海域",
    "黄海海域": "黄海海域",
    "东海": "东海海域",
    "东海海域": "东海海域",
    "南海": "南海海域",
    "南海海域": "南海海域",
    "黑龙江": "黑龙江省",
    "黑龙江省": "黑龙江省",
    "内蒙古": "内蒙古自治区",
    "内蒙": "内蒙古自治区",
    "内蒙古自治区": "内蒙古自治区",
    "辽宁": "辽宁省",
    "辽宁省": "辽宁省",
    "吉林": "吉林省",
    "吉林省": "吉林省",
    "河南": "河南省",
    "河南省": "河南省",
    "上海": "上海市",
    "上海市": "上海市",
    "广东": "广东省",
    "广东省": "广东省",
    "安徽": "安徽省",
    "安徽省": "安徽省",
    "湖北": "湖北省",
    "湖北省": "湖北省",
    "湖南": "湖南省",
    "湖南省": "湖南省",
    "河北": "河北省",
    "河北省": "河北省",
    "山东": "山东省",
    "山东省": "山东省",
    "江苏": "江苏省",
    "江苏省": "江苏省",
    "浙江": "浙江省",
    "浙江省": "浙江省",
    "福建": "福建省",
    "福建省": "福建省",
    "甘肃": "甘肃省",
    "甘肃省": "甘肃省",
    "北京": "北京市",
    "北京市": "北京市",
    "天津": "天津市",
    "天津市": "天津市",
    "哈尔滨": "哈尔滨市",
    "哈尔滨市": "哈尔滨市",
    "双城": "双城区",
    "双城区": "双城区",
    "通辽": "通辽市",
    "通辽市": "通辽市",
    "营口": "营口市",
    "营口市": "营口市",
    "营口港": "营口市",
    "广州": "广州市",
    "广州市": "广州市",
    "郑州": "郑州市",
    "郑州市": "郑州市",
    "合肥": "合肥市",
    "合肥市": "合肥市",
    "武汉": "武汉市",
    "武汉市": "武汉市",
}

# 车牌首字 -> 省份名称映射（用于辅助匹配在途车辆归属省份）
PLATE_PROVINCE_MAP: Dict[str, str] = {
    "黑": "黑龙江省",
    "蒙": "内蒙古自治区",
    "辽": "辽宁省",
    "吉": "吉林省",
    "豫": "河南省",
    "皖": "安徽省",
    "沪": "上海市",
    "粤": "广东省",
    "鄂": "湖北省",
    "湘": "湖南省",
    "京": "北京市",
    "津": "天津市",
    "冀": "河北省",
    "鲁": "山东省",
    "苏": "江苏省",
    "浙": "浙江省",
    "甘": "甘肃省",
}

# 示范粮库关键词别名映射（用于路径规划快速解析起止粮库）
WAREHOUSE_KEYWORD_HINTS: Dict[int, Tuple[str, ...]] = {
    1: ("郑州", "中原", "中牟", "河南", "郑州一号"),
    2: ("合肥", "江淮", "肥西", "安徽", "合肥二号"),
    3: ("哈尔滨", "松嫩", "双城", "黑龙江", "哈尔滨三号"),
    10: ("通辽", "科尔沁", "内蒙古", "蒙东"),
    11: ("营口", "营口港", "鲅鱼圈", "辽宁", "东北港"),
    12: ("上海", "上海港", "外高桥", "浦东", "华东"),
    13: ("广州", "南沙", "南沙港", "广州南沙港", "广东", "华南"),
}

# 模拟场景别名映射
SCENARIO_ALIASES: Dict[str, str] = {
    "east_sea_typhoon": "east_sea_typhoon",
    "typhoon": "east_sea_typhoon",
    "东海台风": "east_sea_typhoon",
    "东海强台风": "east_sea_typhoon",
    "东海12级台风": "east_sea_typhoon",
    "harbin_rainstorm": "harbin_rainstorm",
    "rainstorm": "harbin_rainstorm",
    "产区暴雨": "harbin_rainstorm",
    "哈尔滨暴雨": "harbin_rainstorm",
    "双城暴雨": "harbin_rainstorm",
    "产区县级暴雨": "harbin_rainstorm",
    "reset": "reset",
    "clear": "reset",
    "重置": "reset",
    "解除": "reset",
    "恢复": "reset",
    "解除模拟风险": "reset",
}

# 模拟区域默认恢复文案
DEFAULT_CALM_DESC: Dict[str, str] = {
    "东海海域": "东海热带气旋监测中，当前未触发封航预警",
    "东海北部": "长江口外海及舟山北航道气象监测正常",
    "东海南部": "温州外海至台湾海峡北口航段正常",
    "黑龙江省": "松嫩平原主产区气象正常，集港通道畅通",
    "哈尔滨市": "全市运粮主干线通行正常",
    "双城区": "双城国家储备库周边道路通行正常",
}


class SupplyBusinessError(Exception):
    """供应链地图与路径规划模块统一业务异常。"""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code


def _normalize_region_name(region: Optional[str], level: str = "national") -> str:
    """将常见简称标准化为行政区/海域标准全称。"""
    text = str(region or "").strip()
    if not text:
        return "全国" if level == "national" else ""
    if text in REGION_ALIASES:
        return REGION_ALIASES[text]
    if level == "sea" and not text.endswith("海域"):
        candidate = f"{text}海域"
        if candidate in SEA_NAMES:
            return candidate
    return text


def _short_region_name(name: str) -> str:
    """去除行政区划后缀，便于关键词模糊匹配。"""
    s = str(name or "").strip()
    for suffix in ("特别行政区", "自治区", "海域", "省", "市", "区", "县"):
        if len(s) > len(suffix) and s.endswith(suffix):
            return s[: -len(suffix)]
    return s


def _parse_bool(val: Any, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    text = str(val).strip().lower()
    if text in ("true", "1", "yes", "on", "y"):
        return True
    if text in ("false", "0", "no", "off", "n"):
        return False
    return default


def _parse_positive_float(
    val: Any, field_name: str, default: Optional[float] = None
) -> float:
    if val is None or (isinstance(val, str) and not val.strip()):
        if default is not None:
            return default
        raise SupplyBusinessError(f"缺少必填参数：{field_name}", code=400)
    if isinstance(val, bool):
        raise SupplyBusinessError(f"{field_name}必须为有效数字", code=400)
    try:
        parsed = float(val)
    except (ValueError, TypeError) as exc:
        raise SupplyBusinessError(f"{field_name}必须为有效数字", code=400) from exc
    if not math.isfinite(parsed) or parsed <= 0:
        raise SupplyBusinessError(f"{field_name}必须大于 0", code=400)
    return round(parsed, 2)


def _parse_optional_int(val: Any, field_name: str) -> Optional[int]:
    if val is None or (isinstance(val, str) and not val.strip()):
        return None
    if isinstance(val, bool):
        raise SupplyBusinessError(f"{field_name}必须为有效整数", code=400)
    try:
        parsed = int(str(val).strip())
    except (ValueError, TypeError) as exc:
        raise SupplyBusinessError(f"{field_name}必须为有效整数", code=400) from exc
    if parsed <= 0:
        raise SupplyBusinessError(f"{field_name}必须为正整数", code=400)
    return parsed


def _haversine_km(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    """计算两点之间的球面距离（公里）。"""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = (
        math.sin(dp / 2.0) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    )
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


# ============================================================================
# 核心：区域气象风险层级汇总 & 面-线因果联动引擎
# ============================================================================
def _build_risk_context() -> Dict[str, Any]:
    """
    读取 t_region_risk 构建层级索引与自底向上汇总后的风险态。

    层级向上传播规则：
    - 若子区域（如 东海北部 / 双城区 / 中牟县）is_active=True，
      则其上级父区域（东海海域 / 哈尔滨市 / 黑龙江省 / 郑州市 / 河南省）在对应视角亦体现受灾态。
    """
    rows: List[RegionRisk] = RegionRisk.query.order_by(RegionRisk.id.asc()).all()
    by_name: Dict[str, RegionRisk] = {}
    children_map: Dict[str, List[RegionRisk]] = {}
    parent_map: Dict[str, str] = {}
    direct_active: Dict[str, RegionRisk] = {}

    for r in rows:
        by_name[r.region_name] = r
        parent = (r.parent_region or "").strip()
        if parent and parent != "全国":
            parent_map[r.region_name] = parent
            children_map.setdefault(parent, []).append(r)
        if r.is_active:
            direct_active[r.region_name] = r

    def _collect_descendants(name: str, visited: Optional[Set[str]] = None) -> List[RegionRisk]:
        seen = visited if visited is not None else set()
        result: List[RegionRisk] = []
        for child in children_map.get(name, []):
            if child.region_name in seen:
                continue
            seen.add(child.region_name)
            result.append(child)
            result.extend(_collect_descendants(child.region_name, seen))
        return result

    def _collect_ancestors(name: str) -> List[str]:
        ancestors: List[str] = []
        curr = name
        seen: Set[str] = {curr}
        while curr in parent_map:
            p = parent_map[curr]
            if p in seen:
                break
            seen.add(p)
            ancestors.append(p)
            curr = p
        return ancestors

    effective_by_name: Dict[str, Dict[str, Any]] = {}
    effective_active_map: Dict[str, Dict[str, Any]] = {}

    for r in rows:
        descendants = _collect_descendants(r.region_name)
        active_descendants = [d for d in descendants if d.is_active]
        item = r.to_dict()
        propagated_from = [d.region_name for d in active_descendants]

        if r.is_active or active_descendants:
            candidates: List[RegionRisk] = []
            if r.is_active:
                candidates.append(r)
            candidates.extend(active_descendants)

            # 选取最高风险等级（同等级优先本级，否则取最先激活的下级）
            highest = max(
                candidates,
                key=lambda x: (
                    RISK_LEVEL_RANK.get(x.risk_level or "无", 0),
                    1 if x.region_name == r.region_name else 0,
                ),
            )
            item["is_active"] = True
            item["risk_type"] = (
                r.risk_type
                if (r.is_active and r.risk_type and r.risk_type != "无")
                else (highest.risk_type or "气象灾害")
            )
            item["risk_level"] = highest.risk_level if highest.risk_level != "无" else "黄"
            if not r.is_active and active_descendants:
                child_label = "、".join(propagated_from[:3])
                desc_tail = highest.risk_desc or f"{highest.risk_type}{highest.risk_level}色预警"
                item["risk_desc"] = f"下辖{child_label}触发预警：{desc_tail}"
            item["propagated_from"] = propagated_from
            effective_active_map[r.region_name] = item
        else:
            item["propagated_from"] = []

        effective_by_name[r.region_name] = item

    return {
        "rows": rows,
        "by_name": by_name,
        "children_map": children_map,
        "parent_map": parent_map,
        "direct_active": direct_active,
        "effective_by_name": effective_by_name,
        "effective_active_map": effective_active_map,
        "collect_descendants": _collect_descendants,
        "collect_ancestors": _collect_ancestors,
    }


def _match_pass_regions_with_risks(
    pass_regions: List[str], risk_ctx: Dict[str, Any]
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    检查路线途经区域列表与实时受灾区域集合（含父/子级受灾名称）是否存在交集。
    返回：(命中的受灾区域名称列表, 对应有效风险详情列表)。
    """
    effective_active_map: Dict[str, Dict[str, Any]] = risk_ctx["effective_active_map"]
    direct_active: Dict[str, RegionRisk] = risk_ctx["direct_active"]
    collect_ancestors = risk_ctx["collect_ancestors"]

    affected_names: List[str] = []
    matched_risks: List[Dict[str, Any]] = []
    seen_names: Set[str] = set()

    for raw_reg in pass_regions:
        reg = raw_reg.strip()
        if not reg:
            continue
        matched_risk: Optional[Dict[str, Any]] = None
        if reg in effective_active_map:
            matched_risk = effective_active_map[reg]
        else:
            # 若途经子区域本身未标活，但其直接上级父区域处于激活态，同样视作受灾影响
            for anc in collect_ancestors(reg):
                if anc in direct_active:
                    matched_risk = effective_active_map.get(anc) or direct_active[anc].to_dict()
                    break

        if matched_risk is not None:
            if reg not in seen_names:
                seen_names.add(reg)
                affected_names.append(reg)
            matched_risks.append(matched_risk)

    return affected_names, matched_risks


def _pick_primary_risk(matched_risks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """从命中的多个风险面中选取最具代表性的核心风险源（优先高等级、具体区域）。"""
    type_priority = {
        "SEA": 5,
        "SUB_SEA": 4,
        "COUNTY": 4,
        "CITY": 3,
        "PROVINCE": 2,
    }
    return max(
        matched_risks,
        key=lambda r: (
            RISK_LEVEL_RANK.get(r.get("risk_level") or "无", 0),
            type_priority.get(r.get("region_type") or "", 1),
        ),
    )


def _format_risk_source(primary_risk: Dict[str, Any]) -> str:
    region_name = primary_risk.get("region_name") or "受灾区域"
    risk_type = primary_risk.get("risk_type") or "气象灾害"
    risk_level = primary_risk.get("risk_level") or "红"
    risk_desc = (primary_risk.get("risk_desc") or "").strip()
    level_label = f"{risk_level}色预警" if risk_level != "无" else "预警"
    if risk_desc:
        return f"{region_name} {risk_type}{level_label}：{risk_desc}"
    return f"{region_name} {risk_type}{level_label}"


def _format_capacity_impact(mode: str, primary_risk: Dict[str, Any]) -> str:
    region_name = primary_risk.get("region_name") or "途经区域"
    risk_type = primary_risk.get("risk_type") or "极端天气"
    risk_level = primary_risk.get("risk_level") or "红"
    if mode == "海运":
        return (
            f"受{region_name}{risk_type}{risk_level}色预警影响，航段全面封航停运，"
            f"海运运力下降 100%（预计延误 48~72 小时）"
        )
    if mode == "铁路":
        if risk_level == "红":
            return (
                f"受{region_name}{risk_type}红色预警影响，铁路干线采取防汛限速或临时封锁，"
                f"运力下降 65%（预计延误 8~14 小时）"
            )
        return (
            f"受{region_name}{risk_type}{risk_level}色预警影响，干线列车限速运行，"
            f"运力下降 35%（预计延误 4~8 小时）"
        )
    return (
        f"受{region_name}{risk_type}{risk_level}色预警影响，集港公路局部积水/交通管制阻断，"
        f"汽运运力下降 85%（预计延误 6~12 小时）"
    )


def _build_alternative_advice(
    route_dict: Dict[str, Any],
    normal_routes: List[Dict[str, Any]],
) -> str:
    """结合当前畅通的陆路/铁路/海运替代路线生成针对性避险建议。"""
    mode = route_dict.get("mode", "")
    end_node = route_dict.get("end_node", "")
    start_node = route_dict.get("start_node", "")
    pass_list = route_dict.get("pass_regions_list") or []

    normal_by_id = {r["id"]: r for r in normal_routes}

    if mode == "海运":
        if "上海" in end_node:
            r4 = normal_by_id.get(4)
            if r4:
                return (
                    f"建议立即由海运转陆路，切换「{r4['route_name']}」"
                    f"（当前畅通，基础耗时 {r4['base_hours']} 小时），绕避海上台风封航区"
                )
            return "建议切换沿海铁路联运（沈山-京沪铁路通道）避开东海封航区，保障华东粮源供应"
        if "广州" in end_node or "南沙" in end_node:
            r5 = normal_by_id.get(5)
            r6 = normal_by_id.get(6)
            if r5:
                return (
                    f"建议海运转铁路，切换「{r5['route_name']}」"
                    f"（当前畅通，基础耗时 {r5['base_hours']} 小时），大幅规避海上台风停航风险"
                )
            if r6:
                return (
                    f"建议切换内陆铁路「{r6['route_name']}」"
                    f"（基础耗时 {r6['base_hours']} 小时）或京沪-沪昆东线避险联运直达华南"
                )
            return "建议切换「京哈-京沪-沪昆东线避险铁路联运」，同时规避东海台风与豫中暴雨影响"
        return "建议切换内陆铁路干线替代海运航线，避免港口滞期与船期中断"

    if mode == "铁路":
        # 若因豫中暴雨导致京广铁路受阻，推荐海铁联运或京沪-沪昆东线
        if "广州" in end_node or "南沙" in end_node:
            r2 = normal_by_id.get(2)
            r4 = normal_by_id.get(4)
            if r2 and r4:
                return (
                    f"建议改走「{r2['route_name']}」海铁联运或借道「{r4['route_name']}」"
                    f"转沪昆铁路东线绕行受灾区段"
                )
            if r2:
                return f"建议经营口港切换「{r2['route_name']}」（当前畅通）规避陆域暴雨路段"
            return "建议采用京沪-沪昆东线内陆铁路绕行受灾区段，确保跨区粮食调度不中断"
        if "黑龙江省" in pass_list or "哈尔滨市" in pass_list:
            r8 = normal_by_id.get(8)
            if r8:
                return (
                    f"建议临时分流至内蒙古通辽产区，启用「{r8['route_name']}」"
                    f"（当前畅通，基础耗时 {r8['base_hours']} 小时）向营口港集港外运"
                )
        return "建议启用周边畅通铁路或海铁联运替代干线，分流应急调拨运力"

    # 公路（多为市县级/省级集港快线）
    if "双城区" in pass_list or "哈尔滨市" in pass_list:
        r13 = normal_by_id.get(13)
        if r13:
            return (
                f"建议绕行「{r13['route_name']}」经哈尔滨北站装车发运，"
                f"或由通辽科尔沁粮库协同补位外运"
            )
        return "建议改由哈尔滨北站铁路货场外绕装车，或联动内蒙古通辽科尔沁粮食集散库应急替补外运"
    return "建议切换周边畅通高速辅线或转接就近铁路编组站，确保产区粮食顺利外运"


# ============================================================================
# 路点区属锚点与多段式逐段风控切片引擎
# ============================================================================
# 格式: (站点简称, 所属市/区县, 所属省/直辖市, lng, lat)
LAND_NODE_ANCHORS: Tuple[Tuple[str, str, str, float, float], ...] = (
    ("哈尔滨", "哈尔滨市", "黑龙江省", 126.6424, 45.7569),
    ("齐齐哈尔", "齐齐哈尔市", "黑龙江省", 123.9547, 47.3421),
    ("大庆", "大庆市", "黑龙江省", 125.1038, 46.5893),
    ("佳木斯", "佳木斯市", "黑龙江省", 130.3616, 46.8096),
    ("双城", "双城区", "黑龙江省", 126.3084, 45.3761),
    ("五常", "哈尔滨市", "黑龙江省", 127.1600, 44.9300),
    ("呼兰", "哈尔滨市", "黑龙江省", 126.6000, 45.9800),
    ("长春", "长春市", "吉林省", 125.3245, 43.8868),
    ("四平", "四平市", "吉林省", 124.3708, 43.1703),
    ("通辽", "通辽市", "内蒙古自治区", 122.2631, 43.6174),
    ("甘旗卡", "通辽市", "内蒙古自治区", 122.3574, 42.9428),
    ("彰武", "阜新市", "辽宁省", 122.5402, 42.3863),
    ("新民", "沈阳市", "辽宁省", 122.8288, 41.9985),
    ("余粮堡", "通辽市", "内蒙古自治区", 121.8450, 43.3950),
    ("奈曼旗", "通辽市", "内蒙古自治区", 120.6625, 42.8468),
    ("敖汉旗", "赤峰市", "内蒙古自治区", 119.9065, 42.2870),
    ("赤峰", "赤峰市", "内蒙古自治区", 118.8869, 42.2578),
    ("林西", "赤峰市", "内蒙古自治区", 118.0473, 43.6053),
    ("经棚", "赤峰市", "内蒙古自治区", 117.5425, 43.2648),
    ("桑根达来", "锡林郭勒盟", "内蒙古自治区", 115.9620, 42.6815),
    ("化德", "乌兰察布市", "内蒙古自治区", 114.0102, 41.9056),
    ("集宁", "乌兰察布市", "内蒙古自治区", 113.1145, 41.0341),
    ("卓资", "乌兰察布市", "内蒙古自治区", 112.5777, 40.8958),
    ("呼和浩特", "呼和浩特市", "内蒙古自治区", 111.7492, 40.8426),
    ("萨拉齐", "包头市", "内蒙古自治区", 110.5280, 40.5685),
    ("包头", "包头市", "内蒙古自治区", 109.8404, 40.6574),
    ("乌拉山", "巴彦淖尔市", "内蒙古自治区", 108.6522, 40.7222),
    ("临河", "巴彦淖尔市", "内蒙古自治区", 107.4169, 40.7574),
    ("乌海", "乌海市", "内蒙古自治区", 106.7942, 39.6550),
    ("石嘴山", "石嘴山市", "宁夏回族自治区", 106.3830, 39.0133),
    ("银川", "银川市", "宁夏回族自治区", 106.2309, 38.4872),
    ("中宁", "中卫市", "宁夏回族自治区", 105.6851, 37.4915),
    ("中卫", "中卫市", "宁夏回族自治区", 105.1967, 37.5002),
    ("白银", "白银市", "甘肃省", 104.1376, 36.5448),
    ("沈阳", "沈阳市", "辽宁省", 123.4291, 41.7968),
    ("锦州", "锦州市", "辽宁省", 121.1357, 41.1193),
    ("营口", "营口市", "辽宁省", 122.1326, 40.2660),
    ("大连", "大连市", "辽宁省", 121.6147, 38.9140),
    ("承德", "承德市", "河北省", 117.9624, 40.9515),
    ("张家口", "张家口市", "河北省", 114.8875, 40.8244),
    ("大同", "大同市", "山西省", 113.3001, 40.0768),
    ("山海关", "秦皇岛市", "河北省", 119.7500, 40.0100),
    ("唐山", "唐山市", "河北省", 118.1802, 39.6309),
    ("北京", "北京市", "北京市", 116.4074, 39.9042),
    ("天津", "天津市", "天津市", 117.2010, 39.0842),
    ("保定", "保定市", "河北省", 115.4648, 38.8739),
    ("沧州", "沧州市", "河北省", 116.8388, 38.3044),
    ("石家庄", "石家庄市", "河北省", 114.5149, 38.0428),
    ("邯郸", "邯郸市", "河北省", 114.4907, 36.6256),
    ("德州", "德州市", "山东省", 116.3575, 37.4341),
    ("济南", "济南市", "山东省", 117.0009, 36.6758),
    ("淄博", "淄博市", "山东省", 118.0549, 36.8135),
    ("潍坊", "潍坊市", "山东省", 119.1618, 36.7069),
    ("青岛", "青岛市", "山东省", 120.3826, 36.0671),
    ("日照", "日照市", "山东省", 119.5269, 35.4164),
    ("泰安", "泰安市", "山东省", 117.0876, 36.2003),
    ("安阳", "安阳市", "河南省", 114.3525, 36.1034),
    ("鹤壁", "鹤壁市", "河南省", 114.2974, 35.7482),
    ("新乡", "新乡市", "河南省", 113.8839, 35.3026),
    ("三门峡", "三门峡市", "河南省", 111.1965, 34.7770),
    ("洛阳", "洛阳市", "河南省", 112.4357, 34.6873),
    ("郑州", "郑州市", "河南省", 113.6581, 34.7458),
    ("中牟", "中牟县", "河南省", 114.0185, 34.7186),
    ("开封", "开封市", "河南省", 114.3490, 34.7755),
    ("商丘", "商丘市", "河南省", 115.6563, 34.4396),
    ("许昌", "许昌市", "河南省", 113.8526, 34.0355),
    ("周口", "周口市", "河南省", 114.6969, 33.6261),
    ("漯河", "漯河市", "河南省", 114.0261, 33.5759),
    ("驻马店", "驻马店市", "河南省", 114.0223, 32.9802),
    ("信阳", "信阳市", "河南省", 114.0913, 32.1470),
    ("连云港", "连云港市", "江苏省", 119.1670, 34.6148),
    ("徐州", "徐州市", "江苏省", 117.2063, 34.2660),
    ("蚌埠", "蚌埠市", "安徽省", 117.3897, 32.9163),
    ("阜阳", "阜阳市", "安徽省", 115.8142, 32.8896),
    ("南京", "南京市", "江苏省", 118.7969, 32.0603),
    ("无锡", "无锡市", "江苏省", 120.3119, 31.4912),
    ("上海", "上海市", "上海市", 121.6220, 31.3470),
    ("合肥", "合肥市", "安徽省", 117.2272, 31.8206),
    ("麻城", "黄冈市", "湖北省", 115.0098, 31.1731),
    ("武汉", "武汉市", "湖北省", 114.3055, 30.5928),
    ("宜昌", "宜昌市", "湖北省", 111.2865, 30.6920),
    ("岳阳", "岳阳市", "湖南省", 113.1289, 29.3571),
    ("长沙", "长沙市", "湖南省", 112.9823, 28.1941),
    ("衡阳", "衡阳市", "湖南省", 112.6077, 26.8938),
    ("韶关", "韶关市", "广东省", 113.5975, 24.8104),
    ("广州", "广州市", "广东省", 113.2644, 23.1291),
    ("南沙港", "广州市", "广东省", 113.6632, 22.6590),
    ("西安", "西安市", "陕西省", 108.9628, 34.2775),
    ("汉中", "汉中市", "陕西省", 107.0233, 33.0675),
    ("宝鸡", "宝鸡市", "陕西省", 107.1490, 34.3747),
    ("天水", "天水市", "甘肃省", 105.8902, 34.5681),
    ("兰州", "兰州市", "甘肃省", 103.8510, 36.0342),
    ("广元", "广元市", "四川省", 105.8434, 32.4354),
    ("绵阳", "绵阳市", "四川省", 104.6791, 31.4675),
    ("成都", "成都市", "四川省", 104.0668, 30.5728),
    ("重庆", "重庆市", "重庆市", 106.5516, 29.5630),
)

# 海域区段锚点: (区段名, 子海区, 海域, lng, lat)
SEA_NODE_ANCHORS: Tuple[Tuple[str, str, str, float, float], ...] = (
    ("营口港", "辽东湾", "渤海海域", 122.1326, 40.2660),
    ("渤海海峡", "渤海中部", "渤海海域", 120.8500, 38.6000),
    ("大连港", "黄海北部", "黄海海域", 121.6147, 38.9140),
    ("黄海北航道", "黄海北部", "黄海海域", 123.2000, 36.8000),
    ("黄海南航道", "黄海南部", "黄海海域", 123.0000, 34.0000),
    ("长江口/上海港", "东海北部", "东海海域", 121.6220, 31.3470),
    ("东海北航道", "东海北部", "东海海域", 123.1000, 30.2000),
    ("东海南航道", "东海南部", "东海海域", 121.8000, 26.8000),
    ("南海北航道", "南海北部", "南海海域", 118.2000, 23.2000),
    ("广州南沙港", "南海北部", "南海海域", 113.6632, 22.6590),
)


def _is_valid_china_coord(lng: Any, lat: Any) -> bool:
    try:
        x = float(lng)
        y = float(lat)
    except (TypeError, ValueError):
        return False
    return 72.0 <= x <= 136.5 and 16.0 <= y <= 55.5


def _infer_coord_from_text(text: str) -> Optional[Tuple[float, float]]:
    """当粮库经纬度异常时，按名称/地址关键词反推合理锚点坐标。"""
    s = str(text or "")
    for name, city, prov, lng, lat in LAND_NODE_ANCHORS:
        if name in s or _short_region_name(city) in s:
            return (lng, lat)
    for name, city, prov, lng, lat in LAND_NODE_ANCHORS:
        if _short_region_name(prov) in s:
            return (lng, lat)
    return None


def _infer_point_meta(
    lng: float, lat: float, mode: str, pass_regions: List[str]
) -> Dict[str, str]:
    """根据经纬度及运输方式，推断路点所属站点、市/子海区、省/海域。"""
    if mode == "海运":
        # 首尾若紧贴营口/上海/南沙港，保留港口标识并归属对应海域
        if lat >= 37.6:
            sub_sea = "辽东湾" if lat >= 39.2 else "渤海中部"
            return {"label": "渤海航段", "region": sub_sea, "parent": "渤海海域"}
        if lat >= 32.1:
            sub_sea = "黄海北部" if lat >= 35.0 else "黄海南部"
            return {"label": "黄海航段", "region": sub_sea, "parent": "黄海海域"}
        if lat >= 24.4:
            sub_sea = "东海北部" if lat >= 28.4 else "东海南部"
            return {"label": "东海航段", "region": sub_sea, "parent": "东海海域"}
        return {"label": "南海航段", "region": "南海北部", "parent": "南海海域"}

    best: Optional[Tuple[str, str, str, float, float]] = None
    best_dist = 1e9
    pass_set = set(pass_regions or [])
    for item in LAND_NODE_ANCHORS:
        _, city, prov, alng, alat = item
        d = math.hypot(lng - alng, lat - alat)
        # 若该锚点省/市明确出现在 pass_regions 中，给予轻微距离优先权消除省界模糊
        bonus = 0.85 if (city in pass_set or prov in pass_set) else 1.0
        score = d * bonus
        if score < best_dist:
            best_dist = score
            best = item

    if best is not None and best_dist <= 2.4:
        return {"label": best[0], "region": best[1], "parent": best[2]}
    return {"label": "沿线节点", "region": "", "parent": ""}


def _match_point_active_risk(
    meta: Dict[str, str], risk_ctx: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """
    判断单个路点是否直接落入活跃气象风险区（严格限定在受灾区/市/省/海域内）。
    注意：如果某省仅因下辖单个市/县受灾而被向上传播（省级本身 is_active=False），
    则仅判定该受灾市/县内的路点受阻，同省其他市保持畅通；
    若省级/海域本身 direct_active=True（如河南省暴雨、东海海域台风），则整个省/海域内路点受阻。
    """
    direct_active: Dict[str, RegionRisk] = risk_ctx["direct_active"]
    effective_active_map: Dict[str, Dict[str, Any]] = risk_ctx["effective_active_map"]
    collect_ancestors = risk_ctx["collect_ancestors"]

    reg = (meta.get("region") or "").strip()
    parent = (meta.get("parent") or "").strip()

    if reg and reg in direct_active:
        return effective_active_map.get(reg) or direct_active[reg].to_dict()
    if reg:
        # 检查该点所属区县/市的上级是否直接激活（例如 中牟县 -> 郑州市 / 河南省）
        for anc in collect_ancestors(reg):
            if anc in direct_active:
                return effective_active_map.get(anc) or direct_active[anc].to_dict()
        # 特殊情形：若某市(如 哈尔滨市)下辖区(如 双城区)直接激活，但路点坐标落在该市主城内
        if reg in effective_active_map and reg in ("郑州市", "哈尔滨市"):
            return effective_active_map[reg]
    if parent and parent in direct_active:
        return effective_active_map.get(parent) or direct_active[parent].to_dict()
    return None


def _short_blocked_label(region_names: List[str]) -> str:
    """将受灾区域列表浓缩为简洁区段说明，如 '河南段' / '东海段' / '郑州段'。"""
    if not region_names:
        return ""
    provs: List[str] = []
    for name in region_names:
        short = _short_region_name(name)
        if short and short not in provs:
            provs.append(short)
    return "、".join(provs[:2]) + "段"


def _slice_route_segments(
    route_item: Dict[str, Any], risk_ctx: Dict[str, Any]
) -> Dict[str, Any]:
    """
    多段式路线切片：按相邻坐标边逐段判断风险态，合并连续同态边为 segments。
    实现：郑州/河南受阻仅将河南段标红，哈尔滨—石家庄与武汉—广州段保持正常并附带受阻提示。
    """
    coords = route_item.get("path_coords") or []
    mode = route_item.get("mode") or "铁路"
    pass_list = route_item.get("pass_regions_list") or []

    if len(coords) < 2:
        route_item["segments"] = []
        route_item["blocked_segment_summary"] = ""
        route_item["station_labels"] = []
        return route_item

    pt_metas = [
        _infer_point_meta(float(pt[0]), float(pt[1]), mode, pass_list) for pt in coords
    ]
    pt_risks = [_match_point_active_risk(m, risk_ctx) for m in pt_metas]

    # 汇总去重沿线站点标签（供前端检索与展示）
    station_labels: List[str] = []
    for m in pt_metas:
        lbl = m.get("label") or ""
        if lbl and lbl != "沿线节点" and lbl not in station_labels:
            station_labels.append(lbl)

    # 逐边判断状态（当边两端或中点落入活跃受灾区时，该边标红）
    edge_items: List[Dict[str, Any]] = []
    for i in range(len(coords) - 1):
        p1, p2 = coords[i], coords[i + 1]
        r1, r2 = pt_risks[i], pt_risks[i + 1]
        mid_meta = _infer_point_meta(
            (float(p1[0]) + float(p2[0])) / 2.0,
            (float(p1[1]) + float(p2[1])) / 2.0,
            mode,
            pass_list,
        )
        r_mid = _match_point_active_risk(mid_meta, risk_ctx)

        # 避免跨省边界“单边端点粘连”把正常邻省的整段拉红：
        # 若 p1 与 p2 所属省/海域不同，仅当两端都受灾时标红（保证红段严格卡在受灾省/海域边界内）
        same_parent = (pt_metas[i]["parent"] and pt_metas[i]["parent"] == pt_metas[i + 1]["parent"])
        if r1 and r2:
            hit_risk = _pick_primary_risk([r1, r2])
        elif same_parent and (r1 or r2 or r_mid):
            hit_risk = _pick_primary_risk([r for r in (r1, r2, r_mid) if r])
        else:
            hit_risk = None

        edge_items.append(
            {
                "p1": p1,
                "p2": p2,
                "m1": pt_metas[i],
                "m2": pt_metas[i + 1],
                "status": "BLOCKED" if hit_risk else "NORMAL",
                "risk": hit_risk,
            }
        )

    # 兜底：若路线在业务层判为 BLOCKED，但因坐标稀疏未能逐边命中，则将最接近受灾区的边标红
    if route_item.get("status") == "BLOCKED" and not any(
        e["status"] == "BLOCKED" for e in edge_items
    ):
        aff_set = set(route_item.get("affected_regions") or [])
        fallback_risk = {
            "region_name": (route_item.get("affected_regions") or ["受灾区域"])[0],
            "risk_type": "气象预警",
            "risk_level": "红",
            "risk_desc": route_item.get("risk_source") or "途经气象风险预警区",
        }
        matched_any = False
        for e in edge_items:
            if (
                e["m1"]["region"] in aff_set
                or e["m1"]["parent"] in aff_set
                or e["m2"]["region"] in aff_set
                or e["m2"]["parent"] in aff_set
            ):
                e["status"] = "BLOCKED"
                e["risk"] = fallback_risk
                matched_any = True
        if not matched_any:
            for e in edge_items:
                e["status"] = "BLOCKED"
                e["risk"] = fallback_risk

    # 合并连续同状态的边为 segments
    segments: List[Dict[str, Any]] = []
    blocked_region_names: List[str] = []
    for e in edge_items:
        st = e["status"]
        r_name = (e["risk"] or {}).get("region_name") or (e["m1"]["parent"] or e["m1"]["region"])
        if st == "BLOCKED" and r_name and r_name not in blocked_region_names:
            blocked_region_names.append(r_name)

        if segments and segments[-1]["status"] == st:
            seg = segments[-1]
            seg["path_coords"].append(e["p2"])
            seg["to_label"] = e["m2"]["label"]
            if st == "BLOCKED" and r_name and r_name not in seg["affected_regions"]:
                seg["affected_regions"].append(r_name)
            if st == "BLOCKED" and e["risk"]:
                seg["_risks"].append(e["risk"])
        else:
            segments.append(
                {
                    "segment_index": len(segments),
                    "status": st,
                    "path_coords": [e["p1"], e["p2"]],
                    "from_label": e["m1"]["label"],
                    "to_label": e["m2"]["label"],
                    "affected_regions": [r_name] if (st == "BLOCKED" and r_name) else [],
                    "_risks": [e["risk"]] if (st == "BLOCKED" and e["risk"]) else [],
                }
            )

    blocked_summary = (
        f"该干线{_short_blocked_label(blocked_region_names)}受阻"
        if blocked_region_names
        else ""
    )

    for seg in segments:
        risks_list = seg.pop("_risks", [])
        if seg["status"] == "BLOCKED":
            primary = _pick_primary_risk(risks_list) if risks_list else None
            seg["risk_source"] = (
                _format_risk_source(primary)
                if primary
                else route_item.get("risk_source")
            )
            seg["route_risk_notice"] = (
                f"{seg['from_label']}—{seg['to_label']}区段正处于受灾阻断状态"
            )
        else:
            seg["risk_source"] = None
            seg["route_risk_notice"] = (
                f"{blocked_summary}（当前 {seg['from_label']}—{seg['to_label']} 区段通行正常）"
                if blocked_summary
                else "当前区段通行正常"
            )

    route_item["segments"] = segments
    route_item["blocked_segment_summary"] = blocked_summary
    route_item["station_labels"] = station_labels
    return route_item


def _extract_subroute_from_corridor(
    corridor: Dict[str, Any],
    from_lng: float,
    from_lat: float,
    to_lng: float,
    to_lat: float,
    max_snap_deg: float = 1.65,
) -> Optional[Tuple[List[List[float]], float, List[str]]]:
    """
    若起止坐标均落在某条既有干线附近，截取起止点之间的真实干线轨迹与折算耗时。
    """
    coords = corridor.get("path_coords") or []
    if len(coords) < 2:
        return None

    best_i, dist_i = -1, 1e9
    best_j, dist_j = -1, 1e9
    for idx, pt in enumerate(coords):
        d1 = math.hypot(float(pt[0]) - from_lng, float(pt[1]) - from_lat)
        if d1 < dist_i:
            dist_i, best_i = d1, idx
        d2 = math.hypot(float(pt[0]) - to_lng, float(pt[1]) - to_lat)
        if d2 < dist_j:
            dist_j, best_j = d2, idx

    if dist_i > max_snap_deg or dist_j > max_snap_deg or best_i == best_j:
        return None

    if best_i < best_j:
        sliced = [list(pt) for pt in coords[best_i : best_j + 1]]
    else:
        sliced = [list(pt) for pt in reversed(coords[best_j : best_i + 1])]

    # 首尾平滑吸附到真实起止粮库坐标
    if math.hypot(sliced[0][0] - from_lng, sliced[0][1] - from_lat) > 0.08:
        sliced.insert(0, [round(from_lng, 4), round(from_lat, 4)])
    if math.hypot(sliced[-1][0] - to_lng, sliced[-1][1] - to_lat) > 0.08:
        sliced.append([round(to_lng, 4), round(to_lat, 4)])

    ratio = max(0.08, abs(best_j - best_i) / max(1, len(coords) - 1))
    est_hours = round(max(1.5, float(corridor.get("base_hours") or 12.0) * ratio), 1)

    # 依据切片坐标推断实际途经省市
    mode = corridor.get("mode") or "铁路"
    pass_regs: List[str] = []
    for pt in sliced:
        meta = _infer_point_meta(float(pt[0]), float(pt[1]), mode, corridor.get("pass_regions_list") or [])
        for rname in (meta.get("parent"), meta.get("region")):
            if rname and rname not in pass_regs:
                pass_regs.append(rname)

    return sliced, est_hours, pass_regs


# 真实全国主干货运铁路/国道拓扑补充骨架（与 t_transport_route 联合构图，确保跨干线调拨 100% 沿现实走廊寻路）
REAL_NATIONAL_RAIL_BACKBONE: Tuple[Tuple[str, ...], ...] = (
    # 滨洲 / 哈佳 / 哈大 / 京哈
    ("齐齐哈尔", "大庆", "哈尔滨", "佳木斯"),
    ("哈尔滨", "双城", "长春", "四平", "沈阳", "营口", "大连"),
    ("沈阳", "锦州", "山海关", "唐山", "天津", "北京"),
    ("沈阳", "新民", "彰武", "甘旗卡", "通辽", "余粮堡", "奈曼旗", "敖汉旗", "赤峰", "承德", "北京"),
    # 集通 + 京包 + 包兰（内蒙古真实铁路沿线县级站 -> 宁夏 -> 兰州）
    ("通辽", "余粮堡", "奈曼旗", "敖汉旗", "赤峰", "林西", "经棚", "桑根达来", "化德", "集宁", "卓资", "呼和浩特", "萨拉齐", "包头", "乌拉山", "临河", "乌海", "石嘴山", "银川", "中宁", "中卫", "白银", "兰州"),
    ("北京", "张家口", "大同", "集宁", "卓资", "呼和浩特"),
    # 京广南北主干
    ("北京", "保定", "石家庄", "邯郸", "安阳", "鹤壁", "新乡", "郑州", "许昌", "漯河", "驻马店", "信阳", "武汉", "岳阳", "长沙", "衡阳", "韶关", "广州", "南沙港"),
    # 京沪 + 胶济 + 青盐（华北/华东/港口）
    ("北京", "天津", "沧州", "德州", "济南", "泰安", "徐州", "蚌埠", "南京", "无锡", "上海"),
    ("济南", "淄博", "潍坊", "青岛", "日照", "连云港"),
    # 陇海东西主干
    ("连云港", "徐州", "商丘", "开封", "中牟", "郑州", "洛阳", "三门峡", "西安", "宝鸡", "天水", "兰州"),
    # 商合杭 / 阜漯周 / 沪汉蓉 / 宝成西成（连接安徽/河南/湖北/陕西/四川）
    ("商丘", "阜阳", "合肥", "南京"),
    ("阜阳", "周口", "漯河"),
    ("合肥", "麻城", "武汉", "宜昌", "重庆", "成都"),
    ("蚌埠", "合肥"),
    ("西安", "汉中", "广元", "绵阳", "成都"),
    ("兰州", "广元"),
)

_ANCHOR_COORD_BY_NAME: Dict[str, Tuple[float, float]] = {
    item[0]: (item[3], item[4]) for item in LAND_NODE_ANCHORS
}


def _route_on_real_network(
    from_lng: float,
    from_lat: float,
    to_lng: float,
    to_lat: float,
    mode: str = "铁路",
) -> List[List[float]]:
    """
    基于全国真实货运主干拓扑网执行 Dijkstra 最短路径寻路，
    彻底消除跨干线调拨单拉直飞线的问题（例如 哈尔滨->兰州 真实走京哈+京包+包兰或京广+陇海）。
    """
    if mode == "海运":
        # 海运按真实中国近海航道节点串联（渤海 -> 黄海 -> 东海 -> 南海）
        sea_chain = [
            ("营口港", 122.1326, 40.2660),
            ("渤海海峡", 120.85, 38.60),
            ("大连港", 121.6147, 38.9140),
            ("青岛外海", 120.95, 35.85),
            ("黄海航道", 122.60, 34.00),
            ("长江口", 122.10, 31.35),
            ("东海北", 122.85, 29.20),
            ("东海南", 121.20, 26.20),
            ("台湾海峡", 119.20, 24.00),
            ("珠江口", 114.20, 22.35),
            ("南沙港", 113.6632, 22.6590),
        ]
        si = min(range(len(sea_chain)), key=lambda i: math.hypot(sea_chain[i][1] - from_lng, sea_chain[i][2] - from_lat))
        ti = min(range(len(sea_chain)), key=lambda i: math.hypot(sea_chain[i][1] - to_lng, sea_chain[i][2] - to_lat))
        step = 1 if si <= ti else -1
        pts = [[round(from_lng, 4), round(from_lat, 4)]]
        for idx in range(si, ti + step, step):
            pt = [round(sea_chain[idx][1], 4), round(sea_chain[idx][2], 4)]
            if math.hypot(pt[0] - pts[-1][0], pt[1] - pts[-1][1]) > 0.08:
                pts.append(pt)
        end_pt = [round(to_lng, 4), round(to_lat, 4)]
        if math.hypot(end_pt[0] - pts[-1][0], end_pt[1] - pts[-1][1]) > 0.08:
            pts.append(end_pt)
        return pts if len(pts) >= 2 else [[round(from_lng, 4), round(from_lat, 4)], end_pt]

    # 构建真实陆路（货运铁路/高级国道）无向加权图
    adj: Dict[str, List[Tuple[str, float]]] = {}
    for line in REAL_NATIONAL_RAIL_BACKBONE:
        for i in range(len(line) - 1):
            u, v = line[i], line[i + 1]
            if u not in _ANCHOR_COORD_BY_NAME or v not in _ANCHOR_COORD_BY_NAME:
                continue
            ux, uy = _ANCHOR_COORD_BY_NAME[u]
            vx, vy = _ANCHOR_COORD_BY_NAME[v]
            w = _haversine_km(ux, uy, vx, vy)
            adj.setdefault(u, []).append((v, w))
            adj.setdefault(v, []).append((u, w))

    graph_nodes = list(adj.keys())
    if not graph_nodes:
        return [[round(from_lng, 4), round(from_lat, 4)], [round(to_lng, 4), round(to_lat, 4)]]

    start_node = min(
        graph_nodes,
        key=lambda n: _haversine_km(from_lng, from_lat, _ANCHOR_COORD_BY_NAME[n][0], _ANCHOR_COORD_BY_NAME[n][1]),
    )
    end_node = min(
        graph_nodes,
        key=lambda n: _haversine_km(to_lng, to_lat, _ANCHOR_COORD_BY_NAME[n][0], _ANCHOR_COORD_BY_NAME[n][1]),
    )

    if start_node == end_node:
        return [[round(from_lng, 4), round(from_lat, 4)], [round(to_lng, 4), round(to_lat, 4)]]

    # Dijkstra 最短路径
    dist: Dict[str, float] = {start_node: 0.0}
    prev: Dict[str, Optional[str]] = {start_node: None}
    pq: List[Tuple[float, str]] = [(0.0, start_node)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e18):
            continue
        if u == end_node:
            break
        for v, w in adj.get(u, []):
            nd = d + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))

    if end_node not in prev:
        return [[round(from_lng, 4), round(from_lat, 4)], [round(to_lng, 4), round(to_lat, 4)]]

    node_seq: List[str] = []
    cur: Optional[str] = end_node
    while cur is not None:
        node_seq.append(cur)
        cur = prev.get(cur)
    node_seq.reverse()

    coords: List[List[float]] = []
    start_pt = [round(from_lng, 4), round(from_lat, 4)]
    first_anchor = list(_ANCHOR_COORD_BY_NAME[node_seq[0]])
    if math.hypot(start_pt[0] - first_anchor[0], start_pt[1] - first_anchor[1]) > 0.08:
        coords.append(start_pt)
    for nm in node_seq:
        ax, ay = _ANCHOR_COORD_BY_NAME[nm]
        coords.append([round(ax, 4), round(ay, 4)])
    end_pt = [round(to_lng, 4), round(to_lat, 4)]
    if math.hypot(end_pt[0] - coords[-1][0], end_pt[1] - coords[-1][1]) > 0.08:
        coords.append(end_pt)
    return coords


def _build_smooth_corridor_coords(
    from_lng: float, from_lat: float, to_lng: float, to_lat: float, steps: int = 5, mode: str = "铁路"
) -> List[List[float]]:
    """统一委派给全国真实货运路网 Dijkstra 路由，不再生成脱离现实的大直线。"""
    return _route_on_real_network(from_lng, from_lat, to_lng, to_lat, mode=mode)


def _build_transfer_order_routes(
    all_warehouses: List[Dict[str, Any]],
    evaluated_base_routes: List[Dict[str, Any]],
    risk_ctx: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    将数据库中活跃的应急调拨单（待执行 / 运输中）实时投影为地图路线对象，
    支持沿既有铁路/海运/高级国道截取真实轨迹，并接入逐段气象风险切片。
    """
    wh_by_id = {w["id"]: w for w in all_warehouses}
    active_orders: List[TransferOrder] = (
        TransferOrder.query.filter(TransferOrder.status.in_(("待执行", "运输中")))
        .order_by(TransferOrder.id.desc())
        .all()
    )
    if not active_orders:
        return []

    normal_base = [r for r in evaluated_base_routes if r.get("status") != "BLOCKED"]
    projected: List[Dict[str, Any]] = []

    for order in active_orders:
        fwh = wh_by_id.get(order.from_warehouse_id)
        twh = wh_by_id.get(order.to_warehouse_id)
        if not fwh or not twh:
            continue

        if _is_valid_china_coord(fwh.get("lng"), fwh.get("lat")):
            f_lng, f_lat = float(fwh["lng"]), float(fwh["lat"])
        else:
            inferred = _infer_coord_from_text(f"{fwh.get('name', '')} {fwh.get('address', '')}")
            if not inferred:
                continue
            f_lng, f_lat = inferred

        if _is_valid_china_coord(twh.get("lng"), twh.get("lat")):
            t_lng, t_lat = float(twh["lng"]), float(twh["lat"])
        else:
            inferred = _infer_coord_from_text(f"{twh.get('name', '')} {twh.get('address', '')}")
            if not inferred:
                continue
            t_lng, t_lat = inferred

        raw_mode = (getattr(order, "transport_mode", None) or "自动匹配").strip()
        mode_alias = {
            "铁路": "铁路",
            "货运铁路": "铁路",
            "海运": "海运",
            "公路": "公路",
            "高级国道": "公路",
        }
        preferred_mode = mode_alias.get(raw_mode)

        # 按指定或自动方式在既有干线中寻找最佳匹配走廊
        candidates = evaluated_base_routes
        if preferred_mode:
            mode_filtered = [r for r in evaluated_base_routes if r.get("mode") == preferred_mode]
            if mode_filtered:
                candidates = mode_filtered

        # 优先国级干线，再按铁路 > 海运 > 公路排序
        mode_order = {"铁路": 0, "海运": 1, "公路": 2}
        ordered_candidates = sorted(
            candidates,
            key=lambda r: (
                0 if r.get("level") == "国级" else 1,
                mode_order.get(r.get("mode") or "铁路", 3),
                r.get("id", 999),
            ),
        )

        matched_corridor: Optional[Dict[str, Any]] = None
        matched_slice: Optional[Tuple[List[List[float]], float, List[str]]] = None
        for cand in ordered_candidates:
            sub = _extract_subroute_from_corridor(cand, f_lng, f_lat, t_lng, t_lat)
            if sub is not None:
                matched_corridor = cand
                matched_slice = sub
                break

        dist_km = _haversine_km(f_lng, f_lat, t_lng, t_lat)
        if matched_corridor and matched_slice:
            path_coords, est_hours, pass_regs = matched_slice
            resolved_mode = preferred_mode or matched_corridor.get("mode") or "铁路"
            corridor_name = matched_corridor.get("route_name") or ""
        else:
            resolved_mode = preferred_mode or ("公路" if dist_km < 380 else "铁路")
            path_coords = _route_on_real_network(f_lng, f_lat, t_lng, t_lat, mode=resolved_mode)
            real_km = 0.0
            for pi in range(len(path_coords) - 1):
                real_km += _haversine_km(
                    path_coords[pi][0], path_coords[pi][1], path_coords[pi + 1][0], path_coords[pi + 1][1]
                )
            speed_kmh = 34.0 if resolved_mode == "海运" else (62.0 if resolved_mode == "公路" else 72.0)
            est_hours = round(max(1.5, max(dist_km, real_km) * 1.1 / speed_kmh), 1)
            pass_regs = []
            for pt in path_coords:
                m = _infer_point_meta(float(pt[0]), float(pt[1]), resolved_mode, [])
                for rn in (m.get("parent"), m.get("region")):
                    if rn and rn not in pass_regs:
                        pass_regs.append(rn)
            corridor_name = "全国主干联运路由"

        # 补充起止粮库地址中的省市名，确保下钻到对应省市时能筛选到该调拨单
        for wh_obj in (fwh, twh):
            wh_text = f"{wh_obj.get('name', '')} {wh_obj.get('address', '')}"
            for _, city, prov, _, _ in LAND_NODE_ANCHORS:
                if _short_region_name(city) in wh_text:
                    if prov not in pass_regs:
                        pass_regs.append(prov)
                    if city not in pass_regs:
                        pass_regs.append(city)

        batch_no = f"TR{int(order.id):06d}"
        from_short = fwh["name"].replace("国家储备库", "").replace("中心储备库", "").replace("区域中转库", "")
        to_short = twh["name"].replace("国家储备库", "").replace("中心储备库", "").replace("区域中转库", "")
        qty_val = round(float(order.quantity or 0), 2)

        item: Dict[str, Any] = {
            "id": 100000 + int(order.id),
            "route_name": f"[{batch_no}] {from_short} → {to_short}",
            "mode": resolved_mode,
            "transport_mode": raw_mode,
            "level": "调拨单",
            "start_node": fwh["name"],
            "end_node": twh["name"],
            "path_coords": path_coords,
            "pass_regions": ",".join(pass_regs),
            "pass_regions_list": pass_regs,
            "status": "NORMAL",
            "base_hours": est_hours,
            "risk_source": None,
            "affected_regions": [],
            "is_transfer_order": True,
            "order_id": int(order.id),
            "batch_no": batch_no,
            "order_status": order.status,
            "grain_type": order.grain_type,
            "quantity": qty_val,
            "from_warehouse_id": int(order.from_warehouse_id),
            "to_warehouse_id": int(order.to_warehouse_id),
            "from_warehouse_address": fwh.get("address") or "",
            "to_warehouse_address": twh.get("address") or "",
            "corridor_name": corridor_name,
        }

        affected_regions, matched_risks = _match_pass_regions_with_risks(pass_regs, risk_ctx)
        if matched_risks:
            primary = _pick_primary_risk(matched_risks)
            item["status"] = "BLOCKED"
            item["risk_source"] = _format_risk_source(primary)
            item["affected_regions"] = affected_regions
            item["capacity_impact"] = _format_capacity_impact(resolved_mode, primary)
            item["alternative_advice"] = _build_alternative_advice(item, normal_base)
        else:
            item["capacity_impact"] = f"在途调拨（{order.grain_type} {qty_val}吨），沿线通行顺畅"
            item["alternative_advice"] = "当前调拨通道畅通，按计划发运"

        _slice_route_segments(item, risk_ctx)
        projected.append(item)

    return projected


def _evaluate_all_routes(risk_ctx: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    动态评估 t_transport_route 全部干线状态（两阶段计算：先定阻断态，再生成实时替代建议与逐段风控切片）。
    """
    routes: List[TransportRoute] = TransportRoute.query.order_by(TransportRoute.id.asc()).all()
    evaluated: List[Dict[str, Any]] = []
    normal_routes: List[Dict[str, Any]] = []

    for rt in routes:
        item = rt.to_dict()
        item["is_transfer_order"] = False
        pass_list = item["pass_regions_list"]
        affected_regions, matched_risks = _match_pass_regions_with_risks(pass_list, risk_ctx)

        if matched_risks:
            primary = _pick_primary_risk(matched_risks)
            item["status"] = "BLOCKED"
            item["risk_source"] = _format_risk_source(primary)
            item["affected_regions"] = affected_regions
            item["capacity_impact"] = _format_capacity_impact(item["mode"], primary)
            item["alternative_advice"] = ""
        else:
            item["status"] = "NORMAL" if item["status"] == "BLOCKED" else (item["status"] or "NORMAL")
            item["risk_source"] = None
            item["affected_regions"] = []
            item["capacity_impact"] = "运力正常，干线全天候畅通"
            item["alternative_advice"] = "当前干线运行平稳，可按原计划执行调运"
            normal_routes.append(item)

        evaluated.append(item)

    for item in evaluated:
        if item["status"] == "BLOCKED":
            item["alternative_advice"] = _build_alternative_advice(item, normal_routes)
        _slice_route_segments(item, risk_ctx)

    return evaluated


# ============================================================================
# 1. 多层级海陆联动地图数据聚合 (GET /api/v1/supply/map-data)
# ============================================================================
def _load_enriched_warehouses() -> List[Dict[str, Any]]:
    """加载所有启用粮库，聚合总库存、分品种库存及待处理告警数。"""
    warehouses: List[Warehouse] = (
        Warehouse.query.filter(Warehouse.is_active.is_(True))
        .order_by(Warehouse.id.asc())
        .all()
    )
    if not warehouses:
        return []

    wh_ids = [w.id for w in warehouses]
    stocks: List[GrainStock] = (
        GrainStock.query.filter(GrainStock.warehouse_id.in_(wh_ids))
        .order_by(GrainStock.warehouse_id.asc(), GrainStock.id.asc())
        .all()
    )
    stocks_by_wh: Dict[int, List[Dict[str, Any]]] = {}
    stock_total_by_wh: Dict[int, float] = {}
    for st in stocks:
        qty = float(st.quantity or 0)
        stock_total_by_wh[st.warehouse_id] = stock_total_by_wh.get(st.warehouse_id, 0.0) + qty
        stocks_by_wh.setdefault(st.warehouse_id, []).append(
            {
                "id": st.id,
                "grain_type": st.grain_type,
                "quantity": round(qty, 2),
                "safe_threshold": round(float(st.safe_threshold or 0), 2),
            }
        )

    pending_rows = (
        db.session.query(RiskAlert.warehouse_id, db.func.count(RiskAlert.id))
        .filter(RiskAlert.warehouse_id.in_(wh_ids), RiskAlert.status == "PENDING")
        .group_by(RiskAlert.warehouse_id)
        .all()
    )
    pending_by_wh: Dict[int, int] = {int(wh_id): int(cnt) for wh_id, cnt in pending_rows}

    result: List[Dict[str, Any]] = []
    for w in warehouses:
        item = w.to_dict()
        item["total_stock"] = round(stock_total_by_wh.get(w.id, 0.0), 2)
        item["stocks"] = stocks_by_wh.get(w.id, [])
        item["pending_alerts"] = pending_by_wh.get(w.id, 0)
        result.append(item)
    return result


def _warehouse_matches_region(
    wh: Dict[str, Any], region_name: str, child_names: List[str]
) -> bool:
    """判断粮库是否位于指定省/市区域内。"""
    address = str(wh.get("address") or "")
    name = str(wh.get("name") or "")
    combined = f"{address} {name}"
    tokens = [region_name, _short_region_name(region_name)]
    for child in child_names:
        tokens.append(child)
        short_c = _short_region_name(child)
        if len(short_c) >= 2:
            tokens.append(short_c)
    for tok in tokens:
        if tok and len(tok) >= 2 and tok in combined:
            return True
    return False


def _route_matches_region(
    route: Dict[str, Any], region_name: str, child_names: List[str]
) -> bool:
    """判断干线是否途经指定区域或其下辖子区域。"""
    pass_list: List[str] = route.get("pass_regions_list") or []
    target_set: Set[str] = {region_name, _short_region_name(region_name)}
    for child in child_names:
        target_set.add(child)
        target_set.add(_short_region_name(child))
    target_set.discard("")

    for reg in pass_list:
        if reg in target_set or _short_region_name(reg) in target_set:
            return True
    return False


def _filter_vehicles_for_region(
    all_vehicles: List[Vehicle],
    region_warehouses: List[Dict[str, Any]],
    region_name: str,
    level: str,
    parent_province: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """筛选指定省/市区域的在途/待命车辆。"""
    if level == "sea":
        return []
    if level == "national":
        return [v.to_dict() for v in all_vehicles]

    wh_ids = {w["id"] for w in region_warehouses}
    wh_coords = [
        (float(w["lng"]), float(w["lat"]))
        for w in region_warehouses
        if w.get("lng") is not None and w.get("lat") is not None
    ]

    # 查找与区域内粮库关联的调拨单（用于辅助归属判断）
    order_vehicle_ids: Set[int] = set()
    if wh_ids:
        related_orders = TransferOrder.query.filter(
            db.or_(
                TransferOrder.from_warehouse_id.in_(wh_ids),
                TransferOrder.to_warehouse_id.in_(wh_ids),
            )
        ).all()
        for od in related_orders:
            if od.vehicle_id is not None:
                order_vehicle_ids.add(int(od.vehicle_id))

    province_name = region_name if level == "province" else (parent_province or "")
    max_deg = 3.8 if level == "province" else 2.5

    matched: List[Dict[str, Any]] = []
    for v in all_vehicles:
        hit = False
        plate_prefix = (v.plate_number or "")[:1]
        plate_prov = PLATE_PROVINCE_MAP.get(plate_prefix, "")

        if v.lng is not None and v.lat is not None and wh_coords:
            v_lng = float(v.lng)
            v_lat = float(v.lat)
            for w_lng, w_lat in wh_coords:
                if math.hypot(v_lng - w_lng, v_lat - w_lat) <= max_deg:
                    hit = True
                    break

        if not hit and level == "province" and province_name and plate_prov == province_name:
            hit = True

        if not hit and v.id in order_vehicle_ids:
            # 若车辆正在执行该区域粮库相关订单且位于本省或附近
            if level == "province" or (plate_prov and plate_prov == province_name):
                hit = True

        if hit:
            matched.append(v.to_dict())

    return matched


def get_supply_map_data(level: str = "national", region: str = "") -> Dict[str, Any]:
    """
    获取多层级海陆联动地图数据：
    - level: national | province | city | sea
    - region: 省/市/海域名称
    """
    lvl = str(level or "national").strip().lower()
    if lvl not in ("national", "province", "city", "sea"):
        raise SupplyBusinessError(
            "level 参数不合法，仅支持 national / province / city / sea", code=400
        )

    norm_region = _normalize_region_name(region, lvl)
    if lvl != "national" and not norm_region:
        raise SupplyBusinessError(f"当 level={lvl} 时必须提供 region 参数", code=400)

    risk_ctx = _build_risk_context()
    all_routes = _evaluate_all_routes(risk_ctx)
    all_warehouses = _load_enriched_warehouses()
    transfer_routes = _build_transfer_order_routes(all_warehouses, all_routes, risk_ctx)
    all_vehicles: List[Vehicle] = Vehicle.query.order_by(Vehicle.id.asc()).all()

    effective_by_name: Dict[str, Dict[str, Any]] = risk_ctx["effective_by_name"]
    children_map: Dict[str, List[RegionRisk]] = risk_ctx["children_map"]
    parent_map: Dict[str, str] = risk_ctx["parent_map"]
    collect_descendants = risk_ctx["collect_descendants"]

    filtered_warehouses: List[Dict[str, Any]] = []
    filtered_routes: List[Dict[str, Any]] = []
    filtered_risks: List[Dict[str, Any]] = []
    filtered_vehicles: List[Dict[str, Any]] = []

    if lvl == "national":
        norm_region = "全国"
        filtered_warehouses = all_warehouses
        # 全国视角：全部国级干线（海运/铁路/高级国道）+ 重点省级集港铁路 + 全部活跃调拨单动态路线
        base_national = [
            r
            for r in all_routes
            if r["level"] == "国级" or (r["level"] == "省级" and r["mode"] == "铁路")
        ]
        filtered_routes = transfer_routes + base_national
        filtered_risks = [
            effective_by_name[r.region_name]
            for r in risk_ctx["rows"]
            if r.region_type in ("PROVINCE", "SEA")
        ]
        filtered_vehicles = [v.to_dict() for v in all_vehicles]

    elif lvl == "province":
        descendant_objs = collect_descendants(norm_region)
        descendant_names = [d.region_name for d in descendant_objs]

        filtered_warehouses = [
            w
            for w in all_warehouses
            if _warehouse_matches_region(w, norm_region, descendant_names)
        ]
        wh_id_set = {w["id"] for w in filtered_warehouses}
        matched_transfers = [
            r
            for r in transfer_routes
            if r.get("from_warehouse_id") in wh_id_set
            or r.get("to_warehouse_id") in wh_id_set
            or _route_matches_region(r, norm_region, descendant_names)
        ]
        matched_base = [
            r
            for r in all_routes
            if _route_matches_region(r, norm_region, descendant_names)
        ]
        filtered_routes = matched_transfers + matched_base

        # 该省风险面 + 下辖 CITY 风险面（已自底向上聚合 COUNTY 风险）
        if norm_region in effective_by_name:
            filtered_risks.append(effective_by_name[norm_region])
        for child in children_map.get(norm_region, []):
            if child.region_type == "CITY":
                filtered_risks.append(effective_by_name[child.region_name])

        filtered_vehicles = _filter_vehicles_for_region(
            all_vehicles, filtered_warehouses, norm_region, "province"
        )

    elif lvl == "city":
        descendant_objs = collect_descendants(norm_region)
        descendant_names = [d.region_name for d in descendant_objs]
        parent_prov = parent_map.get(norm_region)

        filtered_warehouses = [
            w
            for w in all_warehouses
            if _warehouse_matches_region(w, norm_region, descendant_names)
        ]
        wh_id_set = {w["id"] for w in filtered_warehouses}
        matched_transfers = [
            r
            for r in transfer_routes
            if r.get("from_warehouse_id") in wh_id_set
            or r.get("to_warehouse_id") in wh_id_set
            or _route_matches_region(r, norm_region, descendant_names)
        ]
        matched_base = [
            r
            for r in all_routes
            if _route_matches_region(r, norm_region, descendant_names)
        ]
        filtered_routes = matched_transfers + matched_base

        # 该市风险面 + 下辖 COUNTY 风险面
        if norm_region in effective_by_name:
            filtered_risks.append(effective_by_name[norm_region])
        for child in children_map.get(norm_region, []):
            if child.region_type == "COUNTY":
                filtered_risks.append(effective_by_name[child.region_name])

        filtered_vehicles = _filter_vehicles_for_region(
            all_vehicles,
            filtered_warehouses,
            norm_region,
            "city",
            parent_province=parent_prov,
        )

    elif lvl == "sea":
        descendant_objs = collect_descendants(norm_region)
        descendant_names = [d.region_name for d in descendant_objs]

        # 周边沿海枢纽港粮库（营口港 id=11、上海港 id=12、广州南沙港 id=13 及其他港口粮库）
        filtered_warehouses = [
            w
            for w in all_warehouses
            if w["id"] in (11, 12, 13)
            or "港" in str(w.get("name") or "")
            or "港" in str(w.get("address") or "")
        ]
        matched_transfers = [
            r
            for r in transfer_routes
            if r["mode"] == "海运" and _route_matches_region(r, norm_region, descendant_names)
        ]
        matched_base = [
            r
            for r in all_routes
            if r["mode"] == "海运" and _route_matches_region(r, norm_region, descendant_names)
        ]
        filtered_routes = matched_transfers + matched_base

        # 该海域风险面 + 下辖 SUB_SEA 子海区风险面
        if norm_region in effective_by_name:
            filtered_risks.append(effective_by_name[norm_region])
        for child in children_map.get(norm_region, []):
            if child.region_type == "SUB_SEA":
                filtered_risks.append(effective_by_name[child.region_name])

        filtered_vehicles = []

    active_risks_in_view = [r for r in filtered_risks if r.get("is_active")]
    blocked_count = sum(1 for r in filtered_routes if r.get("status") == "BLOCKED")
    active_transfer_count = sum(1 for r in filtered_routes if r.get("is_transfer_order"))
    summary = {
        "warehouse_count": len(filtered_warehouses),
        "total_capacity": round(
            sum(float(w.get("capacity") or 0) for w in filtered_warehouses), 2
        ),
        "total_stock": round(
            sum(float(w.get("total_stock") or 0) for w in filtered_warehouses), 2
        ),
        "pending_alerts": sum(int(w.get("pending_alerts") or 0) for w in filtered_warehouses),
        "vehicle_count": len(filtered_vehicles),
        "route_count": len(filtered_routes),
        "active_transfer_count": active_transfer_count,
        "blocked_route_count": blocked_count,
        "normal_route_count": len(filtered_routes) - blocked_count,
        "active_risk_count": len(active_risks_in_view),
        "active_risk_regions": [r["region_name"] for r in active_risks_in_view],
    }

    return {
        "level": lvl,
        "region": norm_region,
        "warehouses": filtered_warehouses,
        "vehicles": filtered_vehicles,
        "routes": filtered_routes,
        "risks": filtered_risks,
        "summary": summary,
    }


# ============================================================================
# 2. 动态避险路径规划接口 (POST /api/v1/supply/plan)
# ============================================================================
def _resolve_warehouse(
    warehouses: List[Dict[str, Any]],
    warehouse_id: Optional[int],
    keyword: Optional[str],
    default_id: int,
    label: str,
) -> Dict[str, Any]:
    """根据显式 ID 或名称/地名关键词匹配启用粮库。"""
    by_id = {w["id"]: w for w in warehouses}
    if warehouse_id is not None:
        if warehouse_id not in by_id:
            raise SupplyBusinessError(f"指定的{label}（ID={warehouse_id}）不存在或已停用", code=400)
        return by_id[warehouse_id]

    kw = str(keyword or "").strip()
    if kw:
        # 1) 精确匹配名称
        for w in warehouses:
            if w["name"] == kw:
                return w

        # 2) 优先匹配示范粮库关键词表
        preferred_ids = (3, 10, 11, 12, 13, 1, 2)
        for pid in preferred_ids:
            if pid not in by_id:
                continue
            hints = WAREHOUSE_KEYWORD_HINTS.get(pid, ())
            if any(h in kw or kw in h for h in hints):
                return by_id[pid]

        # 3) 名称/地址子串匹配（优先示范粮库）
        ordered = sorted(
            warehouses,
            key=lambda x: (0 if x["id"] in preferred_ids else 1, x["id"]),
        )
        short_kw = _short_region_name(kw)
        for w in ordered:
            hay = f"{w['name']} {w['address']}"
            if kw in hay or (len(short_kw) >= 2 and short_kw in hay):
                return w

        raise SupplyBusinessError(f"未匹配到{label}「{kw}」对应的启用粮库", code=400)

    if default_id in by_id:
        return by_id[default_id]
    if warehouses:
        return warehouses[0]
    raise SupplyBusinessError("系统中暂无启用中的粮库", code=400)


def _merge_path_coords(segments: List[List[List[float]]]) -> List[List[float]]:
    """拼接多段路线的经纬度坐标，去除接缝处重复点。"""
    merged: List[List[float]] = []
    for seg in segments:
        for pt in seg:
            if not merged or merged[-1] != pt:
                merged.append(pt)
    return merged


def _build_synthetic_segment(
    route_id: int,
    route_name: str,
    mode: str,
    start_node: str,
    end_node: str,
    path_coords: List[List[float]],
    pass_regions: List[str],
    base_hours: float,
    level: str = "国级",
) -> Dict[str, Any]:
    """构建动态避险/补位路段对象（与数据库 TransportRoute 字段结构对齐）。"""
    return {
        "id": route_id,
        "route_name": route_name,
        "mode": mode,
        "level": level,
        "start_node": start_node,
        "end_node": end_node,
        "path_coords": path_coords,
        "pass_regions": ",".join(pass_regions),
        "pass_regions_list": list(pass_regions),
        "base_hours": float(base_hours),
        "status": "NORMAL",
        "risk_source": None,
        "affected_regions": [],
    }


def _evaluate_candidate_plan(
    name: str,
    mode: str,
    segments: List[Dict[str, Any]],
    risk_ctx: Dict[str, Any],
    is_baseline_preferred: bool = False,
) -> Dict[str, Any]:
    """结合实时 t_region_risk 评估单个候选路径方案（支持单段及多段联运）。"""
    base_hours = round(sum(float(s.get("base_hours") or 0.0) for s in segments), 1)
    delay_hours = 0.0
    all_affected: List[str] = []
    seen_affected: Set[str] = set()
    all_matched_risks: List[Dict[str, Any]] = []
    evaluated_segments: List[Dict[str, Any]] = []

    for seg in segments:
        pass_list = seg.get("pass_regions_list") or []
        affected, matched = _match_pass_regions_with_risks(pass_list, risk_ctx)
        seg_copy = {
            "id": seg.get("id"),
            "route_name": seg.get("route_name"),
            "mode": seg.get("mode"),
            "level": seg.get("level", "国级"),
            "start_node": seg.get("start_node"),
            "end_node": seg.get("end_node"),
            "base_hours": float(seg.get("base_hours") or 0.0),
            "path_coords": seg.get("path_coords") or [],
            "pass_regions": seg.get("pass_regions") or ",".join(pass_list),
            "affected_regions": affected,
        }
        if matched:
            primary = _pick_primary_risk(matched)
            seg_copy["status"] = "BLOCKED"
            seg_copy["risk_source"] = _format_risk_source(primary)
            seg_mode = seg.get("mode", "")
            rl = primary.get("risk_level", "红")
            if seg_mode == "海运":
                delay_hours += 72.0 if rl == "红" else 36.0
            elif seg_mode == "公路":
                delay_hours += 14.0 if rl == "红" else 7.0
            else:
                delay_hours += 10.0 if rl == "红" else 5.0
            for reg in affected:
                if reg not in seen_affected:
                    seen_affected.add(reg)
                    all_affected.append(reg)
            all_matched_risks.extend(matched)
        else:
            seg_copy["status"] = "NORMAL"
            seg_copy["risk_source"] = None
        evaluated_segments.append(seg_copy)

    if all_matched_risks:
        primary_overall = _pick_primary_risk(all_matched_risks)
        status = "BLOCKED"
        risk_warning = _format_risk_source(primary_overall)
    else:
        status = "NORMAL"
        risk_warning = None

    estimated_hours = round(base_hours + delay_hours, 1)
    path_coords = _merge_path_coords([s["path_coords"] for s in evaluated_segments])

    return {
        "name": name,
        "mode": mode,
        "status": status,
        "base_hours": base_hours,
        "estimated_hours": estimated_hours,
        "delay_hours": round(delay_hours, 1),
        "risk_warning": risk_warning,
        "affected_regions": all_affected,
        "path_coords": path_coords,
        "routes": evaluated_segments,
        "_baseline_preferred": is_baseline_preferred,
    }


def _generate_candidate_plans(
    from_wh: Dict[str, Any],
    to_wh: Dict[str, Any],
    db_routes_by_id: Dict[int, Dict[str, Any]],
    risk_ctx: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """为起止粮库构建全部候选方案（含数据库真实海运/铁路多段联运 + 内陆避险绕行通道）。"""
    fid = from_wh["id"]
    tid = to_wh["id"]
    pair = (fid, tid)
    candidates: List[Dict[str, Any]] = []

    r1 = db_routes_by_id.get(1)  # 营口港 -> 上海港 (海运, 42h)
    r2 = db_routes_by_id.get(2)  # 营口港 -> 广州南沙港 (海运, 78h)
    r4 = db_routes_by_id.get(4)  # 哈尔滨 -> 上海港 (铁路, 28.5h)
    r5 = db_routes_by_id.get(5)  # 哈尔滨 -> 广州南沙港 (铁路, 36h)
    r6 = db_routes_by_id.get(6)  # 通辽 -> 广州南沙港 (铁路, 34.5h)
    r7 = db_routes_by_id.get(7)  # 哈尔滨 -> 营口港 (铁路, 11.5h)
    r8 = db_routes_by_id.get(8)  # 通辽 -> 营口港 (铁路, 8.5h)

    if pair == (3, 12):
        # 哈尔滨 -> 上海外高桥港
        if r7 and r1:
            candidates.append(
                _evaluate_candidate_plan(
                    name="北粮南运海铁联运方案（哈尔滨→营口港→上海港）",
                    mode="海铁联运",
                    segments=[r7, r1],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        if r4:
            candidates.append(
                _evaluate_candidate_plan(
                    name=r4["route_name"],
                    mode="铁路",
                    segments=[r4],
                    risk_ctx=risk_ctx,
                )
            )

    elif pair == (3, 13):
        # 哈尔滨 -> 广州南沙港
        if r7 and r2:
            candidates.append(
                _evaluate_candidate_plan(
                    name="北粮南运海铁联运方案（哈尔滨→营口港→广州南沙港）",
                    mode="海铁联运",
                    segments=[r7, r2],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        if r5:
            candidates.append(
                _evaluate_candidate_plan(
                    name=r5["route_name"],
                    mode="铁路",
                    segments=[r5],
                    risk_ctx=risk_ctx,
                )
            )
        # 东线避险铁路联运（绕开东海海域与豫中郑州暴雨区）
        east_bypass = _build_synthetic_segment(
            route_id=9001,
            route_name="京哈-京沪-沪昆东线避险铁路联运（哈尔滨→天津→南京→南昌→广州）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [126.3084, 45.3761],
                [125.32, 43.88],
                [123.43, 41.8],
                [119.60, 39.93],
                [117.20, 39.12],
                [117.00, 36.65],
                [118.79, 32.06],
                [115.86, 28.68],
                [113.6632, 22.659],
            ],
            pass_regions=[
                "黑龙江省", "哈尔滨市", "双城区", "吉林省", "辽宁省",
                "河北省", "天津市", "山东省", "江苏省", "安徽省", "江西省",
                "广东省", "广州市", "南沙区",
            ],
            base_hours=40.5,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=east_bypass["route_name"],
                mode="铁路",
                segments=[east_bypass],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (11, 12):
        # 营口港 -> 上海外高桥港
        if r1:
            candidates.append(
                _evaluate_candidate_plan(
                    name=r1["route_name"],
                    mode="海运",
                    segments=[r1],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        coastal_rail = _build_synthetic_segment(
            route_id=9002,
            route_name="沈山-京沪沿海避险铁路通道（营口港→天津→上海外高桥）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.1326, 40.266],
                [121.13, 41.11],
                [119.60, 39.93],
                [117.20, 39.12],
                [117.00, 36.65],
                [118.79, 32.06],
                [121.622, 31.347],
            ],
            pass_regions=[
                "辽宁省", "营口市", "鲅鱼圈区", "锦州市",
                "河北省", "天津市", "山东省", "江苏省", "上海市",
            ],
            base_hours=22.5,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=coastal_rail["route_name"],
                mode="铁路",
                segments=[coastal_rail],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (11, 13):
        # 营口港 -> 广州南沙港
        if r2:
            candidates.append(
                _evaluate_candidate_plan(
                    name=r2["route_name"],
                    mode="海运",
                    segments=[r2],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        jg_rail = _build_synthetic_segment(
            route_id=9003,
            route_name="京哈-京广内陆直达铁路避险通道（营口港→武汉→广州南沙）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.1326, 40.266],
                [119.60, 39.93],
                [116.40, 39.90],
                [114.0185, 34.7186],
                [114.3055, 30.5928],
                [112.94, 28.23],
                [113.6632, 22.659],
            ],
            pass_regions=[
                "辽宁省", "营口市", "鲅鱼圈区", "河北省", "北京市",
                "河南省", "郑州市", "湖北省", "武汉市", "湖南省",
                "广东省", "广州市", "南沙区",
            ],
            base_hours=31.5,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=jg_rail["route_name"],
                mode="铁路",
                segments=[jg_rail],
                risk_ctx=risk_ctx,
            )
        )
        east_rail = _build_synthetic_segment(
            route_id=9004,
            route_name="沈山-京沪-沪昆东线避险铁路通道（营口港→南京→南昌→广州南沙）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.1326, 40.266],
                [119.60, 39.93],
                [117.20, 39.12],
                [117.00, 36.65],
                [118.79, 32.06],
                [115.86, 28.68],
                [113.6632, 22.659],
            ],
            pass_regions=[
                "辽宁省", "营口市", "鲅鱼圈区", "河北省", "天津市",
                "山东省", "江苏省", "安徽省", "江西省", "广东省", "广州市", "南沙区",
            ],
            base_hours=34.5,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=east_rail["route_name"],
                mode="铁路",
                segments=[east_rail],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (10, 12):
        # 通辽 -> 上海外高桥港
        if r8 and r1:
            candidates.append(
                _evaluate_candidate_plan(
                    name="蒙东海铁联运方案（通辽→营口港→上海外高桥港）",
                    mode="海铁联运",
                    segments=[r8, r1],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        tl_sh_rail = _build_synthetic_segment(
            route_id=9005,
            route_name="京通-京沪内陆直达铁路通道（通辽→天津→上海外高桥）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.2631, 43.6174],
                [118.89, 42.26],
                [117.20, 39.12],
                [117.00, 36.65],
                [118.79, 32.06],
                [121.622, 31.347],
            ],
            pass_regions=[
                "内蒙古自治区", "通辽市", "科尔沁区",
                "河北省", "天津市", "山东省", "江苏省", "上海市",
            ],
            base_hours=26.0,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=tl_sh_rail["route_name"],
                mode="铁路",
                segments=[tl_sh_rail],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (10, 13):
        # 通辽 -> 广州南沙港
        if r8 and r2:
            candidates.append(
                _evaluate_candidate_plan(
                    name="蒙东海铁联运方案（通辽→营口港→广州南沙港）",
                    mode="海铁联运",
                    segments=[r8, r2],
                    risk_ctx=risk_ctx,
                    is_baseline_preferred=True,
                )
            )
        if r6:
            candidates.append(
                _evaluate_candidate_plan(
                    name=r6["route_name"],
                    mode="铁路",
                    segments=[r6],
                    risk_ctx=risk_ctx,
                )
            )
        tl_east_rail = _build_synthetic_segment(
            route_id=9006,
            route_name="京通-京沪-沪昆东线避险铁路通道（通辽→南京→南昌→广州南沙）",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.2631, 43.6174],
                [118.89, 42.26],
                [117.20, 39.12],
                [117.00, 36.65],
                [118.79, 32.06],
                [115.86, 28.68],
                [113.6632, 22.659],
            ],
            pass_regions=[
                "内蒙古自治区", "通辽市", "科尔沁区", "河北省", "天津市",
                "山东省", "江苏省", "安徽省", "江西省", "广东省", "广州市", "南沙区",
            ],
            base_hours=38.0,
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=tl_east_rail["route_name"],
                mode="铁路",
                segments=[tl_east_rail],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (3, 11) and r7:
        candidates.append(
            _evaluate_candidate_plan(
                name=r7["route_name"],
                mode="铁路",
                segments=[r7],
                risk_ctx=risk_ctx,
                is_baseline_preferred=True,
            )
        )
        hwy = _build_synthetic_segment(
            route_id=9007,
            route_name="G1京哈-G15沈海高速应急公路通道（哈尔滨→沈阳→营口港）",
            mode="公路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [126.3084, 45.3761],
                [125.32, 43.88],
                [123.43, 41.80],
                [122.1326, 40.266],
            ],
            pass_regions=["黑龙江省", "哈尔滨市", "吉林省", "辽宁省", "沈阳市", "营口市", "鲅鱼圈区"],
            base_hours=13.5,
            level="省级",
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=hwy["route_name"],
                mode="公路",
                segments=[hwy],
                risk_ctx=risk_ctx,
            )
        )

    elif pair == (10, 11) and r8:
        candidates.append(
            _evaluate_candidate_plan(
                name=r8["route_name"],
                mode="铁路",
                segments=[r8],
                risk_ctx=risk_ctx,
                is_baseline_preferred=True,
            )
        )
        hwy = _build_synthetic_segment(
            route_id=9008,
            route_name="G2511新鲁-盘海营高速应急公路通道（通辽→盘锦→营口港）",
            mode="公路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[
                [122.2631, 43.6174],
                [122.07, 41.12],
                [122.1326, 40.266],
            ],
            pass_regions=["内蒙古自治区", "通辽市", "科尔沁区", "辽宁省", "盘锦市", "营口市", "鲅鱼圈区"],
            base_hours=10.0,
            level="省级",
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=hwy["route_name"],
                mode="公路",
                segments=[hwy],
                risk_ctx=risk_ctx,
            )
        )

    # 匹配数据库中任何其他直接匹配起止节点的干线（含反向）
    if not candidates:
        for rt in db_routes_by_id.values():
            if rt["start_node"] == from_wh["name"] and rt["end_node"] == to_wh["name"]:
                candidates.append(
                    _evaluate_candidate_plan(
                        name=rt["route_name"],
                        mode=rt["mode"],
                        segments=[rt],
                        risk_ctx=risk_ctx,
                        is_baseline_preferred=(rt["mode"] == "海运"),
                    )
                )
            elif rt["start_node"] == to_wh["name"] and rt["end_node"] == from_wh["name"]:
                rev = dict(rt)
                rev["start_node"] = from_wh["name"]
                rev["end_node"] = to_wh["name"]
                rev["path_coords"] = list(reversed(rt["path_coords"]))
                candidates.append(
                    _evaluate_candidate_plan(
                        name=f"{rt['route_name']}（返程方向）",
                        mode=rt["mode"],
                        segments=[rev],
                        risk_ctx=risk_ctx,
                        is_baseline_preferred=(rt["mode"] == "海运"),
                    )
                )

    # 任意其他起止粮库兜底：生成公路直达 + 铁路避险双候选方案
    if not candidates:
        lng1, lat1 = float(from_wh["lng"]), float(from_wh["lat"])
        lng2, lat2 = float(to_wh["lng"]), float(to_wh["lat"])
        dist_km = max(120.0, _haversine_km(lng1, lat1, lng2, lat2) * 1.18)
        mid_lng = round((lng1 + lng2) / 2.0, 4)
        mid_lat = round((lat1 + lat2) / 2.0, 4)
        alt_lng = round(mid_lng + 0.8, 4)
        alt_lat = round(mid_lat - 0.5, 4)

        inferred_regions: List[str] = []
        for reg_name in risk_ctx["by_name"].keys():
            if reg_name in (from_wh.get("address") or "") or reg_name in (to_wh.get("address") or ""):
                inferred_regions.append(reg_name)

        road_seg = _build_synthetic_segment(
            route_id=9101,
            route_name=f"{_short_region_name(from_wh['name'])}-{_short_region_name(to_wh['name'])}高速公路直达干线",
            mode="公路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[[lng1, lat1], [mid_lng, mid_lat], [lng2, lat2]],
            pass_regions=inferred_regions,
            base_hours=round(dist_km / 65.0, 1),
        )
        rail_seg = _build_synthetic_segment(
            route_id=9102,
            route_name=f"{_short_region_name(from_wh['name'])}-{_short_region_name(to_wh['name'])}铁路干线保供通道",
            mode="铁路",
            start_node=from_wh["name"],
            end_node=to_wh["name"],
            path_coords=[[lng1, lat1], [alt_lng, alt_lat], [lng2, lat2]],
            pass_regions=[r for r in inferred_regions if r not in ("中牟县", "双城区")],
            base_hours=round(dist_km / 78.0, 1),
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=road_seg["route_name"],
                mode="公路",
                segments=[road_seg],
                risk_ctx=risk_ctx,
                is_baseline_preferred=True,
            )
        )
        candidates.append(
            _evaluate_candidate_plan(
                name=rail_seg["route_name"],
                mode="铁路",
                segments=[rail_seg],
                risk_ctx=risk_ctx,
            )
        )

    return candidates


def plan_supply_routes(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    结合实时 t_region_risk 动态评估起止粮库间的全部海陆候选路线，
    自动识别受阻干线并推荐最优避险替代方案。
    """
    all_warehouses = _load_enriched_warehouses()
    if len(all_warehouses) < 2:
        raise SupplyBusinessError("可用粮库数量不足，无法执行路径规划", code=400)

    from_wh_id = _parse_optional_int(payload.get("from_warehouse_id"), "起点粮库ID")
    to_wh_id = _parse_optional_int(payload.get("to_warehouse_id"), "终点粮库ID")
    start_kw = payload.get("start")
    end_kw = payload.get("end")

    grain_type = str(payload.get("grain_type") or "玉米").strip() or "玉米"
    quantity = _parse_positive_float(payload.get("quantity"), "调拨数量", default=1500.0)

    from_wh = _resolve_warehouse(
        all_warehouses, from_wh_id, start_kw, default_id=3, label="起点粮库"
    )
    to_wh = _resolve_warehouse(
        all_warehouses, to_wh_id, end_kw, default_id=13, label="终点粮库"
    )
    if from_wh["id"] == to_wh["id"]:
        raise SupplyBusinessError("起点粮库与终点粮库不能相同，请重新选择", code=400)

    risk_ctx = _build_risk_context()
    db_routes = [r.to_dict() for r in TransportRoute.query.order_by(TransportRoute.id.asc()).all()]
    db_routes_by_id = {r["id"]: r for r in db_routes}

    candidates = _generate_candidate_plans(from_wh, to_wh, db_routes_by_id, risk_ctx)

    # 选定原方案：优先传统海运/海铁联运基线方案，否则取首条方案
    baseline_list = [c for c in candidates if c.get("_baseline_preferred")]
    original_plan = baseline_list[0] if baseline_list else candidates[0]

    # 选定推荐避险方案：优先完全畅通(NORMAL)中耗时最短的方案；若全受影响则取延误最小/铁路优先方案
    normal_candidates = [c for c in candidates if c["status"] == "NORMAL"]
    if normal_candidates:
        recommended_plan = min(
            normal_candidates,
            key=lambda c: (c["estimated_hours"], 0 if c["mode"] == "铁路" else 1),
        )
    else:
        recommended_plan = min(
            candidates,
            key=lambda c: (c["estimated_hours"], 0 if c["mode"] == "铁路" else 1),
        )

    hours_saved = round(
        max(0.0, original_plan["estimated_hours"] - recommended_plan["estimated_hours"]),
        1,
    )

    if original_plan["status"] != "NORMAL" and recommended_plan["status"] == "NORMAL":
        aff_str = "、".join(original_plan["affected_regions"][:3]) or "受灾区域"
        reason = (
            f"原方案途经受灾区域（{aff_str}）触发阻断预警，预计耗时增至 {original_plan['estimated_hours']} 小时；"
            f"推荐切换「{recommended_plan['name']}」（{recommended_plan['mode']}），"
            f"全程避开风险区且预计仅需 {recommended_plan['estimated_hours']} 小时，"
            f"较原方案节省 {hours_saved} 小时，保障 {quantity:g} 吨{grain_type}安全按期送达。"
        )
    elif original_plan["status"] != "NORMAL" and recommended_plan["status"] != "NORMAL":
        aff_str = "、".join(original_plan["affected_regions"][:3]) or "起止区域"
        reason = (
            f"受{aff_str}极端气象影响，当前起止走廊常规线路均存在不同程度受阻；"
            f"「{recommended_plan['name']}」（{recommended_plan['mode']}）抗灾韧性最高，"
            f"预计耗时 {recommended_plan['estimated_hours']} 小时（可比原方案节省 {hours_saved} 小时）；"
            f"建议优先采用该铁路应急通道，或协同由未受灾的内蒙古通辽/辽宁营口港粮库分流保供。"
        )
    elif recommended_plan is not original_plan:
        reason = (
            f"当前海陆通道整体畅通，推荐采用「{recommended_plan['name']}」（{recommended_plan['mode']}），"
            f"预计耗时 {recommended_plan['estimated_hours']} 小时，较传统海铁方案节省 {hours_saved} 小时，"
            f"可高效完成 {quantity:g} 吨{grain_type}应急调拨。"
        )
    else:
        reason = (
            f"当前「{recommended_plan['name']}」（{recommended_plan['mode']}）全程畅通无风险，"
            f"预计耗时 {recommended_plan['estimated_hours']} 小时，建议按此最优方案下达调拨指令。"
        )

    has_active_risk = any(c["status"] != "NORMAL" for c in candidates)

    # 清理内部辅助标记并补全标准字段
    alternatives: List[Dict[str, Any]] = []
    for c in candidates:
        c_clean = {k: v for k, v in c.items() if not k.startswith("_")}
        c_clean["is_original"] = c is original_plan
        c_clean["is_recommended"] = c is recommended_plan
        c_clean["hours_saved"] = round(
            max(0.0, original_plan["estimated_hours"] - c_clean["estimated_hours"]), 1
        )
        c_clean["reason"] = reason if c is recommended_plan else (
            c_clean["risk_warning"] or "备选常规通道"
        )
        alternatives.append(c_clean)

    original_out = next(a for a in alternatives if a["is_original"])
    recommended_out = next(a for a in alternatives if a["is_recommended"])

    concise_warehouses = [
        {
            "id": w["id"],
            "name": w["name"],
            "address": w["address"],
            "lng": w["lng"],
            "lat": w["lat"],
            "stocks": [
                {"grain_type": s["grain_type"], "quantity": s["quantity"]}
                for s in w.get("stocks", [])
            ],
        }
        for w in all_warehouses
    ]

    return {
        "start": from_wh["name"],
        "end": to_wh["name"],
        "from_warehouse_id": from_wh["id"],
        "to_warehouse_id": to_wh["id"],
        "grain_type": grain_type,
        "quantity": quantity,
        "has_active_risk": has_active_risk,
        "original_plan": original_out,
        "recommended_plan": recommended_out,
        "alternatives": alternatives,
        "warehouses": concise_warehouses,
    }


# ============================================================================
# 3. 气象灾害模拟演练接口 (POST /api/v1/supply/simulate-risk)
# ============================================================================
def _create_or_refresh_simulation_alert(
    preferred_warehouse_id: int,
    alert_type: str,
    metric_value: str,
) -> Optional[Dict[str, Any]]:
    """
    向 t_risk_alert 写入一条高危 PENDING 告警（5 分钟内同粮库同类型防重复刷屏）。
    """
    rule = (
        AlertRule.query.filter_by(category="weather", is_enabled=True)
        .order_by(AlertRule.id.asc())
        .first()
    )
    if rule is None:
        rule = AlertRule.query.filter_by(category="weather").order_by(AlertRule.id.asc()).first()
    if rule is None:
        rule = AlertRule.query.order_by(AlertRule.id.asc()).first()
    if rule is None:
        return None

    wh = db.session.get(Warehouse, preferred_warehouse_id)
    if wh is None or not wh.is_active:
        wh = (
            Warehouse.query.filter(Warehouse.is_active.is_(True))
            .order_by(Warehouse.id.asc())
            .first()
        )
    if wh is None:
        return None

    now = datetime.now()
    recent_cutoff = now - timedelta(minutes=5)
    existing = (
        RiskAlert.query.filter(
            RiskAlert.warehouse_id == wh.id,
            RiskAlert.alert_type == alert_type,
            RiskAlert.status == "PENDING",
            RiskAlert.created_at >= recent_cutoff,
        )
        .order_by(RiskAlert.id.desc())
        .first()
    )

    if existing is not None:
        existing.metric_value = metric_value[:100]
        existing.risk_level = "高"
        existing.created_at = now
        existing.last_remind_at = now
        alert_obj = existing
    else:
        alert_obj = RiskAlert(
            warehouse_id=wh.id,
            rule_id=rule.id,
            alert_type=alert_type[:50],
            risk_level="高",
            metric_value=metric_value[:100],
            status="PENDING",
            created_at=now,
        )
        db.session.add(alert_obj)
        db.session.flush()

    return alert_obj.to_dict()


def _deactivate_regions(region_names: Tuple[str, ...]) -> None:
    """将指定区域的模拟风险恢复为平静状态。"""
    rows = RegionRisk.query.filter(RegionRisk.region_name.in_(region_names)).all()
    for r in rows:
        r.is_active = False
        r.risk_level = "无"
        if r.region_name in DEFAULT_CALM_DESC:
            r.risk_desc = DEFAULT_CALM_DESC[r.region_name]


def simulate_region_risk(payload: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    """
    演示专用：一键触发/解除东海强台风、产区县级暴雨或全部模拟风险重置。
    """
    raw_scenario = str(payload.get("scenario") or "").strip()
    scenario = SCENARIO_ALIASES.get(raw_scenario) or SCENARIO_ALIASES.get(raw_scenario.lower())
    if not scenario:
        raise SupplyBusinessError(
            "不支持的模拟场景，请传入 east_sea_typhoon（东海台风）、harbin_rainstorm（产区暴雨）或 reset（重置）",
            code=400,
        )

    is_active = False if scenario == "reset" else _parse_bool(payload.get("active"), default=True)
    created_alert: Optional[Dict[str, Any]] = None
    msg = ""

    east_sea_regions = ("东海海域", "东海北部", "东海南部")
    harbin_regions = ("黑龙江省", "哈尔滨市", "双城区")

    try:
        if scenario == "reset":
            _deactivate_regions(east_sea_regions + harbin_regions)
            msg = "已解除东海台风与哈尔滨产区暴雨模拟风险，相关海陆干线恢复正常通行"

        elif scenario == "east_sea_typhoon":
            if is_active:
                rows = RegionRisk.query.filter(
                    RegionRisk.region_name.in_(east_sea_regions)
                ).all()
                for r in rows:
                    r.is_active = True
                    r.risk_type = "台风"
                    r.risk_level = "红"
                    r.risk_desc = (
                        "东海12级强台风红色预警，长江口外海至舟山航段全面封航，海运干线被迫停航"
                    )
                created_alert = _create_or_refresh_simulation_alert(
                    preferred_warehouse_id=12,
                    alert_type="东海12级台风封航高危预警",
                    metric_value="东海海域 12级台风红色预警（海运干线阻断）",
                )
                msg = "已激活「东海12级强台风红色预警」，东海航线已实时联动标红阻断并生成高危告警"
            else:
                _deactivate_regions(east_sea_regions)
                msg = "已解除「东海强台风」模拟预警，东海海运航线恢复正常通航"

        elif scenario == "harbin_rainstorm":
            if is_active:
                rows = RegionRisk.query.filter(
                    RegionRisk.region_name.in_(harbin_regions)
                ).all()
                for r in rows:
                    r.is_active = True
                    r.risk_type = "暴雨"
                    r.risk_level = "红"
                    r.risk_desc = (
                        "哈尔滨双城区特大暴雨红色预警，松嫩产区县级集港公路局部积水阻断"
                    )
                created_alert = _create_or_refresh_simulation_alert(
                    preferred_warehouse_id=3,
                    alert_type="哈尔滨双城区特大暴雨预警",
                    metric_value="哈尔滨双城区特大暴雨红色预警（县级集港公路阻断）",
                )
                msg = "已激活「哈尔滨双城区特大暴雨红色预警」，松嫩产区集港线路已实时联动阻断并生成高危告警"
            else:
                _deactivate_regions(harbin_regions)
                msg = "已解除「哈尔滨产区暴雨」模拟预警，松嫩产区集港道路恢复畅通"

        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.exception("模拟区域气象风险写入失败 (scenario=%s): %s", scenario, exc)
        raise SupplyBusinessError("更新模拟气象风险状态失败，请稍后重试", code=500) from exc

    # 提交后重新计算实时受灾面与受阻干线数
    risk_ctx = _build_risk_context()
    evaluated_routes = _evaluate_all_routes(risk_ctx)
    active_risks = [
        risk_ctx["effective_by_name"][r.region_name]
        for r in risk_ctx["rows"]
        if risk_ctx["effective_by_name"][r.region_name]["is_active"]
    ]
    blocked_routes_count = sum(1 for r in evaluated_routes if r["status"] == "BLOCKED")

    result_data = {
        "scenario": scenario,
        "active": is_active,
        "active_risks": active_risks,
        "blocked_routes_count": blocked_routes_count,
        "created_alert": created_alert,
    }
    return result_data, msg


# ============================================================================
# 4. 智能路线与起止区间检索 (GET /api/v1/supply/routes/search)
# ============================================================================
def _resolve_anchor_point(
    keyword: str, warehouses: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """把城市/粮库关键词解析为 {label, lng, lat, warehouse_id, warehouse_name}。"""
    kw = str(keyword or "").strip()
    if not kw:
        return None
    short_kw = _short_region_name(kw)

    # 1) 优先匹配启用粮库
    for w in warehouses:
        hay = f"{w.get('name', '')} {w.get('address', '')}"
        if kw in hay or (len(short_kw) >= 2 and short_kw in hay):
            if _is_valid_china_coord(w.get("lng"), w.get("lat")):
                return {
                    "label": short_kw or kw,
                    "lng": float(w["lng"]),
                    "lat": float(w["lat"]),
                    "warehouse_id": w["id"],
                    "warehouse_name": w["name"],
                }
            inferred = _infer_coord_from_text(hay)
            if inferred:
                return {
                    "label": short_kw or kw,
                    "lng": inferred[0],
                    "lat": inferred[1],
                    "warehouse_id": w["id"],
                    "warehouse_name": w["name"],
                }

    # 2) 匹配标准交通枢纽城市
    for name, city, prov, lng, lat in LAND_NODE_ANCHORS:
        if kw in (name, city, prov) or (len(short_kw) >= 2 and (short_kw in name or short_kw in city)):
            return {
                "label": name,
                "lng": lng,
                "lat": lat,
                "warehouse_id": None,
                "warehouse_name": f"{city}货运枢纽",
            }
    return None


def _route_haystack(route: Dict[str, Any]) -> str:
    parts = [
        route.get("route_name"),
        route.get("start_node"),
        route.get("end_node"),
        route.get("pass_regions"),
        route.get("mode"),
        route.get("batch_no"),
        route.get("grain_type"),
        route.get("corridor_name"),
        route.get("from_warehouse_address"),
        route.get("to_warehouse_address"),
        " ".join(route.get("station_labels") or []),
    ]
    return " ".join(str(p) for p in parts if p).lower()


def search_supply_routes(
    keyword: str = "",
    from_warehouse_id: Optional[Any] = None,
    mode: str = "",
    only_transfers: bool = False,
) -> Dict[str, Any]:
    """
    智能路线检索：
    - 若传入 from_warehouse_id（如郑州仓管员）并输入目标词（如「武汉」），自动检索并截取
      「郑州 → 武汉」对应的活跃调拨单 + 铁路/海运/高级国道区段；
    - 支持双端输入（如「郑州 武汉」「郑州到广州」「哈尔滨->上海」）；
    - 支持单关键词模糊检索（批次号、城市、粮库名、干线名、国道编号）。
    """
    kw_raw = str(keyword or "").strip()
    mode_filter = str(mode or "").strip()
    mode_norm_map = {
        "铁路": "铁路",
        "货运铁路": "铁路",
        "海运": "海运",
        "公路": "公路",
        "高级国道": "公路",
    }
    mode_target = mode_norm_map.get(mode_filter, "")

    anchor_wh_id = _parse_optional_int(from_warehouse_id, "from_warehouse_id")

    risk_ctx = _build_risk_context()
    all_base_routes = _evaluate_all_routes(risk_ctx)
    all_warehouses = _load_enriched_warehouses()
    transfer_routes = _build_transfer_order_routes(all_warehouses, all_base_routes, risk_ctx)
    wh_by_id = {w["id"]: w for w in all_warehouses}

    anchor_wh = wh_by_id.get(anchor_wh_id) if anchor_wh_id else None
    anchor_info: Optional[Dict[str, Any]] = None
    if anchor_wh:
        if _is_valid_china_coord(anchor_wh.get("lng"), anchor_wh.get("lat")):
            a_lng, a_lat = float(anchor_wh["lng"]), float(anchor_wh["lat"])
        else:
            inferred = _infer_coord_from_text(f"{anchor_wh['name']} {anchor_wh.get('address', '')}")
            a_lng, a_lat = inferred if inferred else (113.6581, 34.7458)
        meta = _infer_point_meta(a_lng, a_lat, "铁路", [])
        lbl = meta.get("label") or anchor_wh["name"]
        # 若粮库名直接包含某地级市简称（如“中原郑州一号”），优先展示地级市名而非区县名（如“中牟”）
        for cname, city, _, _, _ in LAND_NODE_ANCHORS:
            if cname in anchor_wh["name"] and city.endswith("市"):
                lbl = cname
                break
        anchor_info = {
            "label": lbl,
            "lng": a_lng,
            "lat": a_lat,
            "warehouse_id": anchor_wh["id"],
            "warehouse_name": anchor_wh["name"],
        }

    # 解析是否为双端查询（如 "郑州 武汉" / "郑州到武汉" / "郑州->武汉" / "郑州-武汉"）
    pair_tokens = [
        t.strip()
        for t in re.split(r"[\s,，;；/]+|->|→|至|到|-", kw_raw)
        if t.strip()
    ]

    origin_pt: Optional[Dict[str, Any]] = None
    dest_pt: Optional[Dict[str, Any]] = None

    if len(pair_tokens) >= 2:
        origin_pt = _resolve_anchor_point(pair_tokens[0], all_warehouses)
        dest_pt = _resolve_anchor_point(pair_tokens[1], all_warehouses)
    elif len(pair_tokens) == 1 and anchor_info is not None:
        # 仓管员（如郑州仓）搜「武汉」，自动构成 郑州 -> 武汉
        cand_dest = _resolve_anchor_point(pair_tokens[0], all_warehouses)
        if cand_dest and cand_dest["label"] != anchor_info["label"]:
            origin_pt = anchor_info
            dest_pt = cand_dest

    results: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()

    # 1) 双端起止模式（精准匹配调拨单 + 干线区段截取 + 无干线直达推荐）
    if origin_pt and dest_pt:
        o_lbl = origin_pt["label"]
        d_lbl = dest_pt["label"]
        # 1a. 命中的活跃调拨单
        for tr in transfer_routes:
            if mode_target and tr.get("mode") != mode_target:
                continue
            hay = _route_haystack(tr)
            if (o_lbl.lower() in hay and d_lbl.lower() in hay) or (
                origin_pt.get("warehouse_id") in (tr.get("from_warehouse_id"), tr.get("to_warehouse_id"))
                and dest_pt.get("warehouse_id") in (tr.get("from_warehouse_id"), tr.get("to_warehouse_id"))
            ):
                key = f"tr:{tr['order_id']}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    results.append(tr)

        # 1b. 从既有干线截取精准区间（如 京广铁路 郑州→武汉段、G107京广国道 郑州→武汉段）
        if not only_transfers:
            normal_base = [r for r in all_base_routes if r.get("status") != "BLOCKED"]
            for base in all_base_routes:
                if mode_target and base.get("mode") != mode_target:
                    continue
                sub = _extract_subroute_from_corridor(
                    base, origin_pt["lng"], origin_pt["lat"], dest_pt["lng"], dest_pt["lat"]
                )
                if sub is None:
                    continue
                sliced_coords, est_hours, pass_regs = sub
                sub_item: Dict[str, Any] = {
                    "id": 200000 + int(base["id"]),
                    "parent_route_id": int(base["id"]),
                    "is_subroute": True,
                    "is_transfer_order": False,
                    "route_name": f"{o_lbl} → {d_lbl}（{base['route_name']}区段）",
                    "mode": base["mode"],
                    "level": "区间匹配",
                    "start_node": origin_pt["warehouse_name"],
                    "end_node": dest_pt["warehouse_name"],
                    "from_warehouse_id": origin_pt.get("warehouse_id"),
                    "to_warehouse_id": dest_pt.get("warehouse_id"),
                    "path_coords": sliced_coords,
                    "pass_regions": ",".join(pass_regs),
                    "pass_regions_list": pass_regs,
                    "base_hours": est_hours,
                    "status": "NORMAL",
                    "risk_source": None,
                    "affected_regions": [],
                    "corridor_name": base["route_name"],
                }
                affected, matched = _match_pass_regions_with_risks(pass_regs, risk_ctx)
                if matched:
                    primary = _pick_primary_risk(matched)
                    sub_item["status"] = "BLOCKED"
                    sub_item["risk_source"] = _format_risk_source(primary)
                    sub_item["affected_regions"] = affected
                    sub_item["capacity_impact"] = _format_capacity_impact(base["mode"], primary)
                    sub_item["alternative_advice"] = _build_alternative_advice(sub_item, normal_base)
                else:
                    sub_item["capacity_impact"] = f"{o_lbl}至{d_lbl}区间畅通（预计 {est_hours} 小时）"
                    sub_item["alternative_advice"] = "该区间当前通行顺畅，可直接采用"
                _slice_route_segments(sub_item, risk_ctx)
                key = f"sub:{base['id']}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    results.append(sub_item)

            # 1c. 若无既有干线直接连接，提供点对点直达建议路线（方便一键载入规划台）
            if not any(not r.get("is_transfer_order") for r in results):
                dist_km = _haversine_km(origin_pt["lng"], origin_pt["lat"], dest_pt["lng"], dest_pt["lat"])
                est_mode = mode_target or ("公路" if dist_km < 380 else "铁路")
                coords = _build_smooth_corridor_coords(
                    origin_pt["lng"], origin_pt["lat"], dest_pt["lng"], dest_pt["lat"], steps=6
                )
                est_hours = round(max(1.5, dist_km * 1.18 / (62.0 if est_mode == "公路" else 72.0)), 1)
                pass_regs = []
                for pt in coords:
                    m = _infer_point_meta(float(pt[0]), float(pt[1]), est_mode, [])
                    for rn in (m.get("parent"), m.get("region")):
                        if rn and rn not in pass_regs:
                            pass_regs.append(rn)
                direct_item: Dict[str, Any] = {
                    "id": 299999,
                    "is_subroute": True,
                    "is_transfer_order": False,
                    "route_name": f"{o_lbl} → {d_lbl}（推荐直达联运通道）",
                    "mode": est_mode,
                    "level": "智能推荐",
                    "start_node": origin_pt["warehouse_name"],
                    "end_node": dest_pt["warehouse_name"],
                    "from_warehouse_id": origin_pt.get("warehouse_id"),
                    "to_warehouse_id": dest_pt.get("warehouse_id"),
                    "path_coords": coords,
                    "pass_regions": ",".join(pass_regs),
                    "pass_regions_list": pass_regs,
                    "base_hours": est_hours,
                    "status": "NORMAL",
                    "risk_source": None,
                    "affected_regions": [],
                    "capacity_impact": f"直达联运约 {round(dist_km)} 公里，预计耗时 {est_hours} 小时",
                    "alternative_advice": "可在规划台一键生成调拨单",
                }
                affected, matched = _match_pass_regions_with_risks(pass_regs, risk_ctx)
                if matched:
                    primary = _pick_primary_risk(matched)
                    direct_item["status"] = "BLOCKED"
                    direct_item["risk_source"] = _format_risk_source(primary)
                    direct_item["affected_regions"] = affected
                _slice_route_segments(direct_item, risk_ctx)
                results.append(direct_item)

    # 2) 单关键词 / 空关键词列表检索（补充或全量过滤）
    if not (origin_pt and dest_pt):
        pool = list(transfer_routes) if only_transfers else (list(transfer_routes) + list(all_base_routes))
        kw_tokens = [tok.lower() for tok in pair_tokens if tok]
        for r in pool:
            if mode_target and r.get("mode") != mode_target:
                continue
            # 若带锚点仓但未输入关键词，优先筛选涉及本仓或本仓所在城市的路线
            if anchor_info and not kw_tokens:
                a_lbl = anchor_info["label"].lower()
                if (
                    r.get("is_transfer_order")
                    and anchor_info["warehouse_id"] not in (r.get("from_warehouse_id"), r.get("to_warehouse_id"))
                ):
                    continue
                if not r.get("is_transfer_order") and a_lbl not in _route_haystack(r):
                    continue
            elif kw_tokens:
                hay = _route_haystack(r)
                if not all(tok in hay for tok in kw_tokens):
                    continue
            key = f"tr:{r['order_id']}" if r.get("is_transfer_order") else f"rt:{r['id']}"
            if key not in seen_keys:
                seen_keys.add(key)
                results.append(r)

    return {
        "items": results,
        "total": len(results),
        "anchor": anchor_info,
        "origin": origin_pt,
        "destination": dest_pt,
        "is_pair_query": bool(origin_pt and dest_pt),
    }


# ============================================================================
# 5. 免 Referer 地理边界代理与离线缓存 (GET /api/v1/supply/geo/<adcode>)
# ============================================================================
_GEO_MEMORY_CACHE: Dict[str, str] = {}


def _simplify_ring_fast(ring: Any, eps: float) -> Any:
    if not isinstance(ring, list) or len(ring) <= 20:
        return ring
    out = [[round(float(ring[0][0]), 4), round(float(ring[0][1]), 4)]]
    prev = ring[0]
    eps2 = eps * eps
    for pt in ring[1:-1]:
        dx = float(pt[0]) - float(prev[0])
        dy = float(pt[1]) - float(prev[1])
        if dx * dx + dy * dy >= eps2:
            out.append([round(float(pt[0]), 4), round(float(pt[1]), 4)])
            prev = pt
    last = [round(float(ring[-1][0]), 4), round(float(ring[-1][1]), 4)]
    out.append(last)
    if len(out) < 4:
        return [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in ring]
    return out


def _simplify_geojson_payload(data: Dict[str, Any], adcode: str) -> Dict[str, Any]:
    eps = 0.012 if adcode.endswith("0000") else 0.004
    features = []
    for f in data.get("features") or []:
        props = f.get("properties") or {}
        clean_props = {
            k: props[k]
            for k in ("adcode", "name", "center", "centroid", "level", "childrenNum", "subFeatureIndex")
            if k in props
        }
        geom = f.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates")
        if gtype == "Polygon" and isinstance(coords, list):
            coords = [_simplify_ring_fast(r, eps) for r in coords]
        elif gtype == "MultiPolygon" and isinstance(coords, list):
            coords = [[_simplify_ring_fast(r, eps) for r in poly] for poly in coords]
        features.append(
            {"type": "Feature", "properties": clean_props, "geometry": {"type": gtype, "coordinates": coords}}
        )
    return {"type": "FeatureCollection", "features": features}


def get_geo_boundary_by_adcode(adcode: str) -> str:
    """
    获取指定 6 位行政区划代码的 GeoJSON 字符串：
    1. 优先读内存缓存；
    2. 再读本地离线资产 static/geo/provinces/<adcode>.json 或运行期缓存 static/geo/cache/<adcode>.json；
    3. 未命中时由服务端免 Referer 拉取阿里云 DataV GeoAtlas，抽稀并缓存，彻底规避浏览器跨域 403。
    """
    import json
    import os
    import urllib.request

    code = str(adcode or "").strip()
    if not re.fullmatch(r"\d{6}", code):
        raise SupplyBusinessError("行政区划代码必须为 6 位数字", code=400)

    if code in _GEO_MEMORY_CACHE:
        return _GEO_MEMORY_CACHE[code]

    base_geo_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "static", "geo")
    )
    local_candidates = (
        os.path.join(base_geo_dir, "provinces", f"{code}.json"),
        os.path.join(base_geo_dir, "cache", f"{code}.json"),
    )
    for fp in local_candidates:
        if os.path.isfile(fp):
            try:
                with open(fp, "r", encoding="utf-8") as fh:
                    text = fh.read()
                if text and text.lstrip().startswith("{"):
                    _GEO_MEMORY_CACHE[code] = text
                    return text
            except OSError:
                pass

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    urls = (
        f"https://geo.datav.aliyun.com/areas_v3/bound/{code}_full.json",
        f"https://geo.datav.aliyun.com/areas_v3/bound/{code}.json",
    )
    raw_data: Optional[Dict[str, Any]] = None
    last_err: Optional[Exception] = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw_data = json.loads(resp.read().decode("utf-8"))
                break
        except Exception as exc:
            last_err = exc
            continue

    if raw_data is None:
        logger.warning("拉取行政区边界失败 (adcode=%s): %s", code, last_err)
        raise SupplyBusinessError(f"暂无法获取行政区 {code} 的边界数据，请稍后重试", code=502)

    simplified = _simplify_geojson_payload(raw_data, code)
    payload_text = json.dumps(simplified, ensure_ascii=False, separators=(",", ":"))
    _GEO_MEMORY_CACHE[code] = payload_text

    # 异步落盘缓存至 static/geo/cache/（不影响主流程）
    try:
        cache_dir = os.path.join(base_geo_dir, "cache")
        os.makedirs(cache_dir, exist_ok=True)
        with open(os.path.join(cache_dir, f"{code}.json"), "w", encoding="utf-8") as fh:
            fh.write(payload_text)
    except OSError:
        pass

    return payload_text
