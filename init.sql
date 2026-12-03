-- ============================================================================
-- Grain Shield 粮食供应链网络风险预警系统 - MySQL 8.0 初始化建表与测试数据脚本
-- 数据库名: grain_shield
-- 字符集: utf8mb4 / utf8mb4_unicode_ci
-- 说明: 共 12 张表（10 张核心业务表 + 2 张支撑表），严格与 SQLAlchemy ORM 一致
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `grain_shield`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `grain_shield`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `t_region_risk`;
DROP TABLE IF EXISTS `t_transport_route`;
DROP TABLE IF EXISTS `t_audit_log`;
DROP TABLE IF EXISTS `t_api_config`;
DROP TABLE IF EXISTS `t_transfer_request`;
DROP TABLE IF EXISTS `t_risk_alert`;
DROP TABLE IF EXISTS `t_alert_rule`;
DROP TABLE IF EXISTS `t_transfer_order`;
DROP TABLE IF EXISTS `t_vehicle`;
DROP TABLE IF EXISTS `t_warehouse_road`;
DROP TABLE IF EXISTS `t_road_status`;
DROP TABLE IF EXISTS `t_weather_alert`;
DROP TABLE IF EXISTS `t_grain_stock`;
DROP TABLE IF EXISTS `t_system_user`;
DROP TABLE IF EXISTS `t_warehouse`;

SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- 2. 粮库节点表 (t_warehouse) —— 被用户/库存/告警/调拨表引用，优先创建
-- ----------------------------------------------------------------------------
CREATE TABLE `t_warehouse` (
  `id`               INT            NOT NULL AUTO_INCREMENT COMMENT '粮库主键ID',
  `name`             VARCHAR(100)   NOT NULL COMMENT '粮库名称',
  `address`          VARCHAR(255)   NOT NULL COMMENT '详细地址',
  `lng`              DECIMAL(10, 6) NOT NULL COMMENT '经度',
  `lat`              DECIMAL(10, 6) NOT NULL COMMENT '纬度',
  `capacity`         DECIMAL(12, 2) NOT NULL DEFAULT 0.00 COMMENT '总库容(吨)',
  `type`             VARCHAR(50)    NOT NULL COMMENT '粮库类型(中央储备库/省级储备库/区域中转库)',
  `current_temp`     DECIMAL(5, 2)  NULL     COMMENT '当前仓温(℃)',
  `current_humidity` DECIMAL(5, 2)  NULL     COMMENT '当前湿度(%)',
  `status`           VARCHAR(20)    NOT NULL DEFAULT 'NORMAL' COMMENT '运行状态(NORMAL/WARNING/DANGER)',
  `is_active`        TINYINT(1)     NOT NULL DEFAULT 1 COMMENT '是否启用: 1启用 0停用',
  `manager_name`     VARCHAR(50)    NOT NULL COMMENT '负责人姓名',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮库节点档案与实时环境表';

-- ----------------------------------------------------------------------------
-- 1. 系统用户表 (t_system_user)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_system_user` (
  `id`            INT          NOT NULL AUTO_INCREMENT COMMENT '用户主键ID',
  `username`      VARCHAR(50)  NOT NULL COMMENT '登录账号',
  `password_hash` VARCHAR(255) NOT NULL COMMENT 'Werkzeug pbkdf2:sha256 密码哈希',
  `real_name`     VARCHAR(50)  NOT NULL COMMENT '真实姓名',
  `role`          VARCHAR(20)  NOT NULL COMMENT '角色: admin/dispatch/wh',
  `warehouse_id`  INT          NULL     COMMENT '所属粮库ID，仅wh角色非空',
  `status`        TINYINT      NOT NULL DEFAULT 1 COMMENT '账号状态: 1启用 0禁用',
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_system_user_username` (`username`),
  KEY `idx_system_user_warehouse_id` (`warehouse_id`),
  CONSTRAINT `fk_system_user_warehouse`
    FOREIGN KEY (`warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE SET NULL,
  CONSTRAINT `ck_system_user_role`
    CHECK (`role` IN ('admin', 'dispatch', 'wh')),
  CONSTRAINT `ck_system_user_wh_binding`
    CHECK ((`role` = 'wh' AND `warehouse_id` IS NOT NULL) OR (`role` <> 'wh' AND `warehouse_id` IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户表';

-- ----------------------------------------------------------------------------
-- 3. 粮食库存表 (t_grain_stock)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_grain_stock` (
  `id`             INT            NOT NULL AUTO_INCREMENT COMMENT '库存主键ID',
  `warehouse_id`   INT            NOT NULL COMMENT '所属粮库ID',
  `grain_type`     VARCHAR(50)    NOT NULL COMMENT '粮食品种(小麦/稻谷/玉米/大豆)',
  `quantity`       DECIMAL(12, 2) NOT NULL DEFAULT 0.00 COMMENT '当前库存量(吨)',
  `safe_threshold` DECIMAL(12, 2) NOT NULL DEFAULT 0.00 COMMENT '安全库存警戒线(吨)',
  `updated_at`     DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_warehouse_grain` (`warehouse_id`, `grain_type`),
  KEY `idx_grain_stock_warehouse_id` (`warehouse_id`),
  CONSTRAINT `fk_grain_stock_warehouse`
    FOREIGN KEY (`warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE CASCADE,
  CONSTRAINT `ck_grain_stock_quantity_nonneg` CHECK (`quantity` >= 0),
  CONSTRAINT `ck_grain_stock_threshold_nonneg` CHECK (`safe_threshold` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮库分品种库存表';

-- ----------------------------------------------------------------------------
-- 4. 气象灾害预警表 (t_weather_alert)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_weather_alert` (
  `id`             INT          NOT NULL AUTO_INCREMENT COMMENT '气象预警ID',
  `disaster_type`  VARCHAR(50)  NOT NULL COMMENT '灾害类型(暴雨/高温/台风/大风等)',
  `level`          VARCHAR(10)  NOT NULL COMMENT '预警等级(红/橙/黄)',
  `region`         VARCHAR(100) NOT NULL COMMENT '影响区域',
  `content`        TEXT         NOT NULL COMMENT '预警正文内容',
  `effective_time` DATETIME     NOT NULL COMMENT '生效时间',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '入库时间',
  PRIMARY KEY (`id`),
  KEY `idx_weather_alert_region` (`region`),
  CONSTRAINT `ck_weather_alert_level` CHECK (`level` IN ('红', '橙', '黄'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='气象灾害预警信息表';

-- ----------------------------------------------------------------------------
-- 5. 道路路况表 (t_road_status)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_road_status` (
  `id`         INT          NOT NULL AUTO_INCREMENT COMMENT '道路主键ID',
  `road_name`  VARCHAR(100) NOT NULL COMMENT '道路/高速名称',
  `status`     VARCHAR(20)  NOT NULL DEFAULT '畅通' COMMENT '通行状态(畅通/拥堵/封闭)',
  `severity`   INT          NOT NULL DEFAULT 0 COMMENT '严重程度(0正常/1轻度/2中度/3严重)',
  `updated_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
  PRIMARY KEY (`id`),
  KEY `idx_road_status_name` (`road_name`),
  CONSTRAINT `ck_road_status_enum` CHECK (`status` IN ('畅通', '拥堵', '封闭'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='干线道路通行状态表';

-- ----------------------------------------------------------------------------
-- 6. 粮库-道路关联表 (t_warehouse_road)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_warehouse_road` (
  `id`           INT NOT NULL AUTO_INCREMENT COMMENT '关联主键ID',
  `warehouse_id` INT NOT NULL COMMENT '粮库ID',
  `road_id`      INT NOT NULL COMMENT '道路ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_warehouse_road` (`warehouse_id`, `road_id`),
  KEY `idx_wr_warehouse_id` (`warehouse_id`),
  KEY `idx_wr_road_id` (`road_id`),
  CONSTRAINT `fk_wr_warehouse`
    FOREIGN KEY (`warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_wr_road`
    FOREIGN KEY (`road_id`) REFERENCES `t_road_status` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮库与周边干线道路关联表';

-- ----------------------------------------------------------------------------
-- 6b. 供应链运输干线表 (t_transport_route)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_transport_route` (
  `id`           INT           NOT NULL AUTO_INCREMENT COMMENT '运输干线主键ID',
  `route_name`   VARCHAR(120)  NOT NULL COMMENT '干线/航线名称',
  `mode`         VARCHAR(20)   NOT NULL COMMENT '运输方式(海运/铁路/公路)',
  `level`        VARCHAR(20)   NOT NULL COMMENT '线路级别(国级/省级/市县级)',
  `start_node`   VARCHAR(100)  NOT NULL COMMENT '起点节点名称',
  `end_node`     VARCHAR(100)  NOT NULL COMMENT '终点节点名称',
  `path_coords`  TEXT          NOT NULL COMMENT 'JSON经纬度坐标数组',
  `pass_regions` VARCHAR(500)  NOT NULL DEFAULT '' COMMENT '逗号分隔的途经省/市/县/海域名称',
  `status`       VARCHAR(20)   NOT NULL DEFAULT 'NORMAL' COMMENT '干线状态(NORMAL/CONGESTED/BLOCKED)',
  `base_hours`   DECIMAL(8, 2) NOT NULL DEFAULT 0.00 COMMENT '基础运输耗时(小时)',
  `risk_source`  VARCHAR(255)  NULL     COMMENT '当前风险来源说明',
  PRIMARY KEY (`id`),
  KEY `idx_transport_route_name` (`route_name`),
  KEY `idx_transport_route_mode` (`mode`),
  KEY `idx_transport_route_level` (`level`),
  KEY `idx_transport_route_status` (`status`),
  CONSTRAINT `ck_transport_route_mode` CHECK (`mode` IN ('海运', '铁路', '公路')),
  CONSTRAINT `ck_transport_route_level` CHECK (`level` IN ('国级', '省级', '市县级')),
  CONSTRAINT `ck_transport_route_status` CHECK (`status` IN ('NORMAL', 'CONGESTED', 'BLOCKED')),
  CONSTRAINT `ck_transport_route_base_hours_nonneg` CHECK (`base_hours` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='北粮南运海陆运输干线表';

-- ----------------------------------------------------------------------------
-- 6c. 陆域/海域气象风险表 (t_region_risk)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_region_risk` (
  `id`            INT          NOT NULL AUTO_INCREMENT COMMENT '风险记录主键ID',
  `region_name`   VARCHAR(100) NOT NULL COMMENT '区域/海域名称',
  `parent_region` VARCHAR(100) NULL     COMMENT '上级区域名称',
  `region_type`   VARCHAR(20)  NOT NULL COMMENT '区域类型(PROVINCE/CITY/COUNTY/SEA/SUB_SEA)',
  `risk_type`     VARCHAR(30)  NOT NULL DEFAULT '无' COMMENT '气象风险类型(台风/暴雨/大雾/暴雪/大风/无)',
  `risk_level`    VARCHAR(10)  NOT NULL DEFAULT '无' COMMENT '预警等级(无/黄/橙/红)',
  `risk_desc`     VARCHAR(500) NULL     COMMENT '风险详情描述',
  `is_active`     TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否激活(1激活/0未激活)',
  PRIMARY KEY (`id`),
  KEY `idx_region_risk_name` (`region_name`),
  KEY `idx_region_risk_parent` (`parent_region`),
  KEY `idx_region_risk_type` (`region_type`),
  KEY `idx_region_risk_active` (`is_active`),
  CONSTRAINT `ck_region_risk_type` CHECK (`region_type` IN ('PROVINCE', 'CITY', 'COUNTY', 'SEA', 'SUB_SEA')),
  CONSTRAINT `ck_region_risk_level` CHECK (`risk_level` IN ('无', '黄', '橙', '红'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='陆域与海域气象风险状态表';

-- ----------------------------------------------------------------------------
-- 7. 风险预警规则表 (t_alert_rule)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_alert_rule` (
  `id`            INT            NOT NULL AUTO_INCREMENT COMMENT '规则主键ID',
  `rule_name`     VARCHAR(100)   NOT NULL COMMENT '规则名称(唯一)',
  `category`      VARCHAR(20)    NOT NULL COMMENT '监测维度(temp/humidity/stock/weather/road)',
  `warehouse_id`  INT            NULL     COMMENT '作用粮库ID，为空表示全域规则',
  `operator`      VARCHAR(10)    NOT NULL COMMENT '比较运算符(>/</>=/<=/=)',
  `threshold`     DECIMAL(12, 2) NOT NULL COMMENT '触发阈值',
  `risk_level`    VARCHAR(10)    NOT NULL COMMENT '风险等级(高/中/低)',
  `trigger_count` INT            NOT NULL DEFAULT 1 COMMENT '连续超标触发次数N',
  `duration_min`  INT            NOT NULL DEFAULT 0 COMMENT '持续超标分钟M',
  `is_enabled`    TINYINT(1)     NOT NULL DEFAULT 1 COMMENT '是否启用(1是/0否)',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_alert_rule_name` (`rule_name`),
  KEY `idx_alert_rule_warehouse_id` (`warehouse_id`),
  CONSTRAINT `fk_alert_rule_warehouse`
    FOREIGN KEY (`warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE CASCADE,
  CONSTRAINT `ck_alert_rule_category`
    CHECK (`category` IN ('temp', 'humidity', 'stock', 'weather', 'road')),
  CONSTRAINT `ck_alert_rule_operator`
    CHECK (`operator` IN ('>', '<', '>=', '<=', '=')),
  CONSTRAINT `ck_alert_rule_risk_level`
    CHECK (`risk_level` IN ('高', '中', '低')),
  CONSTRAINT `ck_alert_rule_trigger_count` CHECK (`trigger_count` >= 1),
  CONSTRAINT `ck_alert_rule_duration_min` CHECK (`duration_min` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='风险预警规则配置表';

-- ----------------------------------------------------------------------------
-- 8. 风险告警工单表 (t_risk_alert)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_risk_alert` (
  `id`             INT          NOT NULL AUTO_INCREMENT COMMENT '告警工单ID',
  `warehouse_id`   INT          NOT NULL COMMENT '关联粮库ID',
  `rule_id`        INT          NOT NULL COMMENT '命中规则ID',
  `alert_type`     VARCHAR(50)  NOT NULL COMMENT '告警类型描述',
  `risk_level`     VARCHAR(10)  NOT NULL COMMENT '风险等级(高/中/低)',
  `metric_value`   VARCHAR(100) NOT NULL COMMENT '触发时的指标快照值',
  `status`         VARCHAR(20)  NOT NULL DEFAULT 'PENDING' COMMENT '处置状态(PENDING/CONFIRMED)',
  `handler_id`     INT          NULL     COMMENT '确认处置人用户ID',
  `remark`         VARCHAR(500) NULL     COMMENT '处置回执备注',
  `confirmed_at`   DATETIME     NULL     COMMENT '确认时间',
  `last_remind_at` DATETIME     NULL     COMMENT '最近一次超时提醒时间',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '告警生成时间',
  PRIMARY KEY (`id`),
  KEY `idx_risk_alert_warehouse_id` (`warehouse_id`),
  KEY `idx_risk_alert_rule_id` (`rule_id`),
  KEY `idx_risk_alert_status` (`status`),
  KEY `idx_risk_alert_created_at` (`created_at`),
  CONSTRAINT `fk_risk_alert_warehouse`
    FOREIGN KEY (`warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_risk_alert_rule`
    FOREIGN KEY (`rule_id`) REFERENCES `t_alert_rule` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_risk_alert_handler`
    FOREIGN KEY (`handler_id`) REFERENCES `t_system_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `ck_risk_alert_level` CHECK (`risk_level` IN ('高', '中', '低')),
  CONSTRAINT `ck_risk_alert_status` CHECK (`status` IN ('PENDING', 'CONFIRMED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='风险告警工单表';

-- ----------------------------------------------------------------------------
-- 9. 运输车辆表 (t_vehicle) —— order_id 外键在创建 t_transfer_order 后追加
-- ----------------------------------------------------------------------------
CREATE TABLE `t_vehicle` (
  `id`             INT            NOT NULL AUTO_INCREMENT COMMENT '车辆主键ID',
  `plate_number`   VARCHAR(20)    NOT NULL COMMENT '车牌号(唯一)',
  `lng`            DECIMAL(10, 6) NULL     COMMENT '最新GPS经度',
  `lat`            DECIMAL(10, 6) NULL     COMMENT '最新GPS纬度',
  `driving_status` VARCHAR(20)    NOT NULL DEFAULT '空闲' COMMENT '行驶状态(空闲/行驶中/停靠/异常)',
  `order_id`       INT            NULL     COMMENT '当前绑定调拨单ID',
  `updated_at`     DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后定位更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_vehicle_plate_number` (`plate_number`),
  KEY `idx_vehicle_order_id` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮食运输车辆与实时GPS状态表';

-- ----------------------------------------------------------------------------
-- 10. 粮食调拨订单表 (t_transfer_order)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_transfer_order` (
  `id`                INT            NOT NULL AUTO_INCREMENT COMMENT '调拨单主键ID',
  `from_warehouse_id` INT            NOT NULL COMMENT '调出粮库ID',
  `to_warehouse_id`   INT            NOT NULL COMMENT '调入粮库ID',
  `grain_type`        VARCHAR(50)    NOT NULL COMMENT '调拨粮食品种',
  `quantity`          DECIMAL(12, 2) NOT NULL COMMENT '调拨数量(吨，必须>0)',
  `vehicle_id`        INT            NULL     COMMENT '承运车辆ID',
  `status`            VARCHAR(20)    NOT NULL DEFAULT '待执行' COMMENT '订单状态(待执行/运输中/已完成/已作废)',
  `transport_mode`    VARCHAR(20)    NOT NULL DEFAULT '自动匹配' COMMENT '运输方式(自动匹配/铁路/海运/公路)',
  `creator_id`        INT            NOT NULL COMMENT '制单人用户ID',
  `created_at`        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
  PRIMARY KEY (`id`),
  KEY `idx_transfer_from_wh` (`from_warehouse_id`),
  KEY `idx_transfer_to_wh` (`to_warehouse_id`),
  KEY `idx_transfer_vehicle` (`vehicle_id`),
  KEY `idx_transfer_status` (`status`),
  KEY `idx_transfer_created_at` (`created_at`),
  CONSTRAINT `fk_transfer_from_wh`
    FOREIGN KEY (`from_warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_transfer_to_wh`
    FOREIGN KEY (`to_warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_transfer_vehicle`
    FOREIGN KEY (`vehicle_id`) REFERENCES `t_vehicle` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_transfer_creator`
    FOREIGN KEY (`creator_id`) REFERENCES `t_system_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `ck_transfer_order_quantity_pos` CHECK (`quantity` > 0),
  CONSTRAINT `ck_transfer_order_diff_warehouse` CHECK (`from_warehouse_id` <> `to_warehouse_id`),
  CONSTRAINT `ck_transfer_order_status` CHECK (`status` IN ('待执行', '运输中', '已完成', '已作废'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮食应急调拨订单表';

-- 补充 t_vehicle.order_id -> t_transfer_order.id 外键约束，避免循环依赖建表报错
ALTER TABLE `t_vehicle`
  ADD CONSTRAINT `fk_vehicle_order`
  FOREIGN KEY (`order_id`) REFERENCES `t_transfer_order` (`id`) ON DELETE SET NULL;

-- ----------------------------------------------------------------------------
-- 10b. 粮库转运申请表 (t_transfer_request)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_transfer_request` (
  `id`                INT            NOT NULL AUTO_INCREMENT COMMENT '申请主键ID',
  `from_warehouse_id` INT            NULL     COMMENT '供粮粮库ID(审批后指定)',
  `to_warehouse_id`   INT            NOT NULL COMMENT '申请补库粮库ID',
  `grain_type`        VARCHAR(50)    NOT NULL COMMENT '粮食品种',
  `quantity`          DECIMAL(12, 2) NOT NULL COMMENT '申请数量(吨)',
  `status`            VARCHAR(20)    NOT NULL DEFAULT '待审批' COMMENT '状态(待审批/已批准/已驳回)',
  `creator_id`        INT            NOT NULL COMMENT '申请人ID',
  `reviewer_id`       INT            NULL     COMMENT '审批人ID',
  `order_id`          INT            NULL     COMMENT '审批生成的调拨单ID',
  `review_note`       VARCHAR(500)   NULL     COMMENT '审批意见/驳回原因',
  `created_at`        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `reviewed_at`       DATETIME       NULL     COMMENT '审批时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_transfer_request_order_id` (`order_id`),
  KEY `idx_transfer_request_from_wh` (`from_warehouse_id`),
  KEY `idx_transfer_request_to_wh` (`to_warehouse_id`),
  KEY `idx_transfer_request_status` (`status`),
  KEY `idx_transfer_request_creator_id` (`creator_id`),
  KEY `idx_transfer_request_created_at` (`created_at`),
  CONSTRAINT `fk_transfer_request_from_wh`
    FOREIGN KEY (`from_warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_transfer_request_to_wh`
    FOREIGN KEY (`to_warehouse_id`) REFERENCES `t_warehouse` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_transfer_request_creator`
    FOREIGN KEY (`creator_id`) REFERENCES `t_system_user` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_transfer_request_reviewer`
    FOREIGN KEY (`reviewer_id`) REFERENCES `t_system_user` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_transfer_request_order`
    FOREIGN KEY (`order_id`) REFERENCES `t_transfer_order` (`id`) ON DELETE SET NULL,
  CONSTRAINT `ck_transfer_request_status` CHECK (`status` IN ('待审批', '已批准', '已驳回')),
  CONSTRAINT `ck_transfer_request_diff_warehouse` CHECK (`from_warehouse_id` IS NULL OR `from_warehouse_id` <> `to_warehouse_id`),
  CONSTRAINT `ck_transfer_request_quantity_pos` CHECK (`quantity` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='粮库转运申请及调度审批记录';

-- ----------------------------------------------------------------------------
-- 11. 外部数据源配置表 (t_api_config)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_api_config` (
  `id`                INT          NOT NULL AUTO_INCREMENT COMMENT '配置主键ID',
  `api_name`          VARCHAR(50)  NOT NULL COMMENT '数据源名称(气象/交通/IoT/GPS)',
  `base_url`          VARCHAR(255) NOT NULL COMMENT '接口基础地址',
  `api_key`           VARCHAR(255) NOT NULL DEFAULT '' COMMENT '鉴权密钥',
  `pull_interval_sec` INT          NOT NULL DEFAULT 60 COMMENT '拉取周期(秒)',
  `connection_status` VARCHAR(20)  NOT NULL DEFAULT 'NORMAL' COMMENT '连接状态(NORMAL/DISCONNECTED)',
  `last_sync_at`      DATETIME     NULL     COMMENT '最近同步时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_api_config_name` (`api_name`),
  CONSTRAINT `ck_api_config_conn_status` CHECK (`connection_status` IN ('NORMAL', 'DISCONNECTED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外部数据源接口配置表';

-- ----------------------------------------------------------------------------
-- 12. 操作审计日志表 (t_audit_log)
-- ----------------------------------------------------------------------------
CREATE TABLE `t_audit_log` (
  `id`         BIGINT       NOT NULL AUTO_INCREMENT COMMENT '日志主键ID',
  `user_id`    INT          NULL     COMMENT '操作人ID',
  `username`   VARCHAR(50)  NULL     COMMENT '操作人账号',
  `role`       VARCHAR(20)  NULL     COMMENT '操作人角色',
  `action`     VARCHAR(100) NOT NULL COMMENT '业务动作名称',
  `endpoint`   VARCHAR(255) NOT NULL COMMENT '请求接口路径',
  `params`     TEXT         NULL     COMMENT '脱敏后的请求参数快照',
  `result`     VARCHAR(500) NULL     COMMENT '执行结果摘要',
  `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录时间',
  PRIMARY KEY (`id`),
  KEY `idx_audit_log_user_id` (`user_id`),
  KEY `idx_audit_log_username` (`username`),
  KEY `idx_audit_log_action` (`action`),
  KEY `idx_audit_log_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统操作审计日志表';

-- ============================================================================
-- 初始测试数据写入（满足演示账号与首页丰富展示需求）
-- ============================================================================

-- 1) 初始模拟粮库（原 3 座核心库 + 4 座北粮南运示范链节点库）
INSERT INTO `t_warehouse`
  (`id`, `name`, `address`, `lng`, `lat`, `capacity`, `type`, `current_temp`, `current_humidity`, `status`, `manager_name`)
VALUES
  (1, '中原郑州一号中心储备库', '河南省郑州市中牟县官渡粮食物流园8号', 114.018500, 34.718600, 50000.00, '中央储备库', 31.80, 68.50, 'WARNING', '张建国'),
  (2, '江淮合肥二号区域中转库', '安徽省合肥市肥西县桃花工业园粮储路16号', 117.168200, 31.792400, 35000.00, '区域中转库', 23.40, 58.20, 'NORMAL',  '李明华'),
  (3, '松嫩哈尔滨三号国家储备库', '黑龙江省哈尔滨市双城区新兴仓储大道22号', 126.308400, 45.376100, 60000.00, '中央储备库', 18.60, 52.00, 'NORMAL',  '王志强'),
  (10, '内蒙古通辽科尔沁粮食集散库', '内蒙古自治区通辽市科尔沁区粮食物流园区6号', 122.263100, 43.617400, 55000.00, '省级储备库', 16.40, 48.20, 'NORMAL',  '巴特尔'),
  (11, '辽宁营口鲅鱼圈港中转储备库', '辽宁省营口市鲅鱼圈区疏港大道粮食码头1号', 122.132600, 40.266000, 80000.00, '区域中转库', 19.20, 61.50, 'NORMAL',  '赵海峰'),
  (12, '上海外高桥粮食保税枢纽库', '上海市浦东新区外高桥港区粮油专用泊位12号', 121.622000, 31.347000, 70000.00, '中央储备库', 22.80, 66.00, 'NORMAL',  '陈思远'),
  (13, '广州南沙港华南粮食储备中心', '广东省广州市南沙区龙穴岛粮食码头88号', 113.663200, 22.659000, 75000.00, '中央储备库', 25.60, 69.00, 'NORMAL',  '林志明');

-- 2) 3 个初始演示账号（admin/admin123, dispatch/dispatch123, wh/wh123 绑定 1 号粮库）
INSERT INTO `t_system_user`
  (`id`, `username`, `password_hash`, `real_name`, `role`, `warehouse_id`, `status`, `created_at`)
VALUES
  (1, 'admin',    'pbkdf2:sha256:1000000$rApQT1otCdZabRrr$88f4b5b39eb6c480e99a8a76adba397fd4f13501d176f7537ab10a9d5538c3ee', '系统管理员',   'admin',    NULL, 1, '2026-11-20 09:00:00'),
  (2, 'dispatch', 'pbkdf2:sha256:1000000$s18CAp8kuqPLR4YE$fcf3ecec11e7e78182b45ce9d47a9438e23eefe2a3ba513087af4de3a185a735', '全局调度员',   'dispatch', NULL, 1, '2026-11-20 09:05:00'),
  (3, 'wh',       'pbkdf2:sha256:1000000$XnMJjXjsnANFISn3$d39a77351a0929d44fab096bb1b3ac9f5faa09baee5259ac0d3124c1f61e5b12', '郑州库管理员', 'wh',       1,    1, '2026-11-20 09:10:00');

-- 3) 6 条分品种粮食库存（含 1 条低于安全阈值的库存样本）
INSERT INTO `t_grain_stock`
  (`id`, `warehouse_id`, `grain_type`, `quantity`, `safe_threshold`, `updated_at`)
VALUES
  (1, 1, '小麦', 18500.00, 10000.00, '2026-11-30 14:30:00'),
  (2, 1, '玉米',  4200.00,  5000.00, '2026-11-30 14:30:00'),
  (3, 2, '稻谷', 14600.00,  8000.00, '2026-11-30 14:35:00'),
  (4, 2, '小麦',  9800.00,  6000.00, '2026-11-30 14:35:00'),
  (5, 3, '玉米', 24500.00, 12000.00, '2026-11-30 14:40:00'),
  (6, 3, '大豆', 15200.00,  8000.00, '2026-11-30 14:40:00'),
  (7, 10, '玉米', 32000.00, 15000.00, '2026-11-30 14:42:00'),
  (8, 10, '大豆', 11800.00,  6000.00, '2026-11-30 14:42:00'),
  (9, 11, '玉米', 41000.00, 18000.00, '2026-11-30 14:45:00'),
  (10, 11, '稻谷', 16500.00,  8000.00, '2026-11-30 14:45:00'),
  (11, 12, '玉米', 18200.00, 12000.00, '2026-11-30 14:46:00'),
  (12, 12, '小麦', 21000.00, 10000.00, '2026-11-30 14:46:00'),
  (13, 13, '玉米', 14800.00, 12000.00, '2026-11-30 14:48:00'),
  (14, 13, '稻谷', 26000.00, 14000.00, '2026-11-30 14:48:00');

-- 4) 3 条气象灾害预警（红/橙/黄全覆盖）
INSERT INTO `t_weather_alert`
  (`id`, `disaster_type`, `level`, `region`, `content`, `effective_time`, `created_at`)
VALUES
  (1, '暴雨', '红', '河南省郑州市中牟县', '预计未来6小时降水量将达100毫米以上，请重点做好低洼粮库防汛排涝与仓房防潮措施。', '2026-11-30 12:00:00', '2026-11-30 11:55:00'),
  (2, '大风', '橙', '安徽省合肥市肥西县', '预计未来12小时将出现8至9级阵风，干线运粮车辆需注意减速避险。',             '2026-11-30 13:00:00', '2026-11-30 12:50:00'),
  (3, '暴雪', '黄', '黑龙江省哈尔滨市双城区', '预计未来24小时降雪量将达6毫米以上，可能影响周边高速及运粮通道通行。',         '2026-11-30 14:00:00', '2026-11-30 13:45:00');

-- 5) 4 条道路通行路况（畅通/拥堵/封闭全覆盖）
INSERT INTO `t_road_status`
  (`id`, `road_name`, `status`, `severity`, `updated_at`)
VALUES
  (1, 'G30连霍高速(郑州-开封段)', '封闭', 3, '2026-11-30 14:50:00'),
  (2, 'G4京港澳高速(郑州南段)',   '拥堵', 2, '2026-11-30 14:52:00'),
  (3, 'G40沪陕高速(合肥西段)',    '畅通', 0, '2026-11-30 14:55:00'),
  (4, 'G1京哈高速(双城-哈尔滨段)', '拥堵', 1, '2026-11-30 14:56:00');

-- 6) 5 条粮库-道路关联记录
INSERT INTO `t_warehouse_road` (`id`, `warehouse_id`, `road_id`) VALUES
  (1, 1, 1),
  (2, 1, 2),
  (3, 2, 3),
  (4, 3, 4),
  (5, 2, 2);

-- 7) 5 条预设风险预警规则（涵盖温湿度、库存、气象与路况）
INSERT INTO `t_alert_rule`
  (`id`, `rule_name`, `category`, `warehouse_id`, `operator`, `threshold`, `risk_level`, `trigger_count`, `duration_min`, `is_enabled`)
VALUES
  (1, '全域粮仓高温高危预警',     'temp',     NULL, '>=', 30.00,  '高', 3, 15, 1),
  (2, '全域粮仓高湿防霉预警',     'humidity', NULL, '>=', 70.00,  '中', 2, 20, 1),
  (3, '郑州一号库低库存安全预警', 'stock',    1,    '<',  5000.00,'中', 1, 0,  1),
  (4, '重大气象灾害橙红色预警',   'weather',  NULL, '>=', 2.00,   '高', 1, 0,  1),
  (5, '核心运粮干线封闭阻断预警', 'road',     NULL, '>=', 3.00,   '高', 1, 10, 1);

-- 8) 4 条外部数据源接口配置（气象/交通/IoT/GPS）
INSERT INTO `t_api_config`
  (`id`, `api_name`, `base_url`, `api_key`, `pull_interval_sec`, `connection_status`, `last_sync_at`)
VALUES
  (1, '气象', 'https://api.weather.mock.local/v1/alerts',  'GS-WEATHER-KEY-2026', 300, 'NORMAL', '2026-11-30 15:00:00'),
  (2, '交通', 'https://api.traffic.mock.local/v1/roads',   'GS-TRAFFIC-KEY-2026', 180, 'NORMAL', '2026-11-30 15:00:00'),
  (3, 'IoT',  'http://127.0.0.1:5000/api/v1/collect/iot',  'GS-IOT-TOKEN-2026',    30, 'NORMAL', '2026-11-30 15:05:00'),
  (4, 'GPS',  'http://127.0.0.1:5000/api/v1/collect/gps',  'GS-GPS-TOKEN-2026',    15, 'NORMAL', '2026-11-30 15:05:00');

-- 9) 4 条历史与待处理风险告警工单
INSERT INTO `t_risk_alert`
  (`id`, `warehouse_id`, `rule_id`, `alert_type`, `risk_level`, `metric_value`, `status`, `handler_id`, `remark`, `confirmed_at`, `last_remind_at`, `created_at`)
VALUES
  (1, 1, 1, '粮仓高温超标', '高', '31.8℃ (连续3次超限)', 'PENDING',   NULL, NULL,                              NULL,                  '2026-11-30 15:10:00', '2026-11-30 14:40:00'),
  (2, 1, 3, '玉米库存低于安全线', '中', '4200.00吨 < 5000.00吨', 'PENDING', NULL, NULL,                          NULL,                  NULL,                  '2026-11-30 14:45:00'),
  (3, 1, 5, '周边干线高速封闭', '高', 'G30连霍高速(郑州-开封段) 封闭', 'CONFIRMED', 2, '已通知在途车辆改道G4辅线并启动应急预案', '2026-11-30 15:02:00', '2026-11-30 14:55:00', '2026-11-30 14:50:00'),
  (4, 2, 2, '仓房湿度偏高预警', '中', '72.4%',            'CONFIRMED', 2, '已联动合肥二号库开启除湿通风机组，湿度已降至58.2%', '2026-11-29 18:20:00', NULL, '2026-11-29 17:40:00');

-- 10) 3 辆运粮车辆（order_id 先置 NULL，待调拨单写入后回填绑定）
INSERT INTO `t_vehicle`
  (`id`, `plate_number`, `lng`, `lat`, `driving_status`, `order_id`, `updated_at`)
VALUES
  (1, '豫A·88261', 115.426800, 33.412900, '行驶中', NULL, '2026-11-30 15:08:00'),
  (2, '皖A·61905', 117.168200, 31.792400, '空闲',   NULL, '2026-11-30 14:50:00'),
  (3, '黑A·30918', 126.308400, 45.376100, '停靠',   NULL, '2026-11-30 14:55:00');

-- 11) 4 条粮食应急调拨订单（待执行/运输中/已完成/已作废全覆盖）
INSERT INTO `t_transfer_order`
  (`id`, `from_warehouse_id`, `to_warehouse_id`, `grain_type`, `quantity`, `vehicle_id`, `status`, `creator_id`, `created_at`)
VALUES
  (1, 2, 1, '玉米', 1200.00, 1, '运输中', 2, '2026-11-30 13:20:00'),
  (2, 3, 1, '玉米', 1500.00, 3, '待执行', 2, '2026-11-30 15:00:00'),
  (3, 1, 2, '小麦',  800.00, 2, '已完成', 2, '2026-11-28 10:15:00'),
  (4, 2, 3, '稻谷',  500.00, NULL, '已作废', 2, '2026-11-27 16:40:00');

-- 回填在途车辆的当前调拨单外键
UPDATE `t_vehicle` SET `order_id` = 1 WHERE `id` = 1;

-- 12) 3 条初始操作审计日志
INSERT INTO `t_audit_log`
  (`id`, `user_id`, `username`, `role`, `action`, `endpoint`, `params`, `result`, `created_at`)
VALUES
  (1, 1, 'admin',    'admin',    '初始化预警规则', 'POST /api/v1/admin/rules',            '{"body":{"rule_name":"全域粮仓高温高危预警","threshold":30}}', 'code=200, msg=success', '2026-11-30 09:30:00'),
  (2, 2, 'dispatch', 'dispatch', '创建应急调拨单', 'POST /api/v1/business/orders',        '{"body":{"from_warehouse_id":2,"to_warehouse_id":1,"grain_type":"玉米","quantity":1200}}', 'code=200, msg=success', '2026-11-30 13:20:00'),
  (3, 2, 'dispatch', 'dispatch', '确认风险告警',   'POST /api/v1/alerts/3/confirm',       '{"path":{"alert_id":3},"body":{"remark":"已通知在途车辆改道G4辅线并启动应急预案"}}', 'code=200, msg=success', '2026-11-30 15:02:00');

-- 13) “北粮南运、海陆并进”示范链运输干线数据 (t_transport_route)
INSERT INTO `t_transport_route`
  (`id`, `route_name`, `mode`, `level`, `start_node`, `end_node`, `path_coords`, `pass_regions`, `status`, `base_hours`, `risk_source`)
VALUES
  (1 , '营口港-上海港北粮海运干线', '海运', '国级', '辽宁营口鲅鱼圈港中转储备库', '上海外高桥粮食保税枢纽库',
       '[[122.1326,40.266],[121.35,39.55],[120.95,38.7],[121.55,38.1],[122.75,37.55],[123.45,36.1],[123.55,34.4],[123.2,32.8],[122.45,31.85],[121.622,31.347]]',
       '辽宁省,营口市,渤海海域,辽东湾,渤海海峡,黄海海域,黄海北部,黄海南部,东海海域,东海北部,上海市',
       'NORMAL', 42.00, NULL),
  (2 , '营口港-广州南沙港华南海运干线', '海运', '国级', '辽宁营口鲅鱼圈港中转储备库', '广州南沙港华南粮食储备中心',
       '[[122.1326,40.266],[121.35,39.55],[120.95,38.7],[121.6,38.05],[122.85,37.45],[123.7,35.6],[123.85,33.4],[123.55,31.1],[123.15,29.0],[122.25,26.8],[120.55,24.85],[119.2,23.45],[117.4,22.35],[115.3,21.85],[114.1,22.05],[113.6632,22.659]]',
       '辽宁省,营口市,渤海海域,辽东湾,渤海海峡,黄海海域,黄海北部,黄海南部,东海海域,东海北部,东海南部,南海海域,南海北部,广东省,广州市,南沙区',
       'NORMAL', 78.00, NULL),
  (3 , '大连港-上海港近海穿梭航线', '海运', '国级', '辽宁大连北良港', '上海外高桥粮食保税枢纽库',
       '[[121.62,38.92],[122.45,38.05],[123.1,36.6],[123.25,34.8],[123.05,33.1],[122.35,31.95],[121.622,31.347]]',
       '辽宁省,大连市,黄海海域,黄海北部,黄海南部,东海海域,东海北部,上海市',
       'NORMAL', 34.00, NULL),
  (4 , '京哈-京沪粮食货运铁路干线', '铁路', '国级', '松嫩哈尔滨三号国家储备库', '上海外高桥粮食保税枢纽库',
       '[[126.3084,45.3761],[125.3235,43.8171],[124.3504,43.1664],[123.4315,41.8057],[121.127,41.1068],[119.5996,39.9354],[118.1802,39.6309],[117.201,39.0842],[116.3575,37.4341],[117.1201,36.6512],[117.2841,34.2058],[117.3897,32.9163],[118.7969,32.0603],[120.3119,31.4912],[121.622,31.347]]',
       '黑龙江省,哈尔滨市,双城区,吉林省,长春市,辽宁省,沈阳市,锦州市,河北省,天津市,山东省,济南市,江苏省,徐州市,南京市,上海市',
       'NORMAL', 28.50, NULL),
  (5 , '京哈-京广北粮南运货运铁路干线', '铁路', '国级', '松嫩哈尔滨三号国家储备库', '广州南沙港华南粮食储备中心',
       '[[126.3084,45.3761],[125.3235,43.8171],[123.4315,41.8057],[121.127,41.1068],[119.5996,39.9354],[116.322,39.8949],[115.479,38.8632],[114.4847,38.011],[114.4894,37.0652],[114.4775,36.6075],[114.3422,36.0987],[114.1976,35.8998],[113.8682,35.3026],[113.6581,34.7458],[113.835,34.0226],[114.0365,33.5758],[114.0247,32.9801],[114.075,32.1268],[113.9169,30.9248],[114.3162,30.5307],[113.1289,29.3571],[113.0124,28.1945],[112.6317,26.8938],[113.5975,24.8104],[113.2573,23.1494],[113.6632,22.659]]',
       '黑龙江省,哈尔滨市,双城区,吉林省,长春市,辽宁省,沈阳市,河北省,石家庄市,北京市,河南省,安阳市,鹤壁市,新乡市,郑州市,中牟县,许昌市,漯河市,驻马店市,信阳市,湖北省,武汉市,湖南省,长沙市,广东省,广州市,南沙区',
       'NORMAL', 36.00, NULL),
  (6 , '通辽-京广内陆粮食货运铁路通道', '铁路', '国级', '内蒙古通辽科尔沁粮食集散库', '广州南沙港华南粮食储备中心',
       '[[122.2631,43.6174],[118.8869,42.2578],[117.9624,40.953],[116.322,39.8949],[114.4847,38.011],[114.3422,36.0987],[114.1976,35.8998],[113.8682,35.3026],[113.6581,34.7458],[113.835,34.0226],[114.0365,33.5758],[114.0247,32.9801],[114.075,32.1268],[114.3162,30.5307],[113.0124,28.1945],[113.0147,25.7705],[113.2573,23.1494],[113.6632,22.659]]',
       '内蒙古自治区,通辽市,科尔沁区,赤峰市,河北省,北京市,河南省,安阳市,新乡市,郑州市,许昌市,漯河市,驻马店市,信阳市,湖北省,武汉市,湖南省,长沙市,广东省,广州市,南沙区',
       'NORMAL', 34.50, NULL),
  (7 , '哈大产区-营口港集港货运铁路', '铁路', '省级', '松嫩哈尔滨三号国家储备库', '辽宁营口鲅鱼圈港中转储备库',
       '[[126.3084,45.3761],[126.04,44.98],[125.7,44.52],[125.3235,43.8171],[124.3504,43.1664],[123.8414,42.2862],[123.4315,41.8057],[122.9946,41.1078],[122.68,40.66],[122.1326,40.266]]',
       '黑龙江省,哈尔滨市,双城区,吉林省,长春市,辽宁省,沈阳市,鞍山市,营口市,鲅鱼圈区',
       'NORMAL', 11.50, NULL),
  (8 , '通辽科尔沁-营口港集港货运铁路', '铁路', '省级', '内蒙古通辽科尔沁粮食集散库', '辽宁营口鲅鱼圈港中转储备库',
       '[[122.2631,43.6174],[122.54,42.98],[122.63,42.38],[122.83,41.99],[122.45,41.45],[122.0707,41.1199],[122.24,40.66],[122.1326,40.266]]',
       '内蒙古自治区,通辽市,科尔沁区,辽宁省,盘锦市,营口市,鲅鱼圈区',
       'NORMAL', 8.50, NULL),
  (9 , '沈阳-营口鲅鱼圈疏港高速干线', '公路', '省级', '沈阳苏家屯粮食编组站', '辽宁营口鲅鱼圈港中转储备库',
       '[[123.34,41.66],[123.02,41.12],[122.62,40.66],[122.1326,40.2660]]',
       '辽宁省,沈阳市,鞍山市,营口市,鲅鱼圈区',
       'NORMAL', 3.20, NULL),
  (10, '广州南沙港-珠三角粮食疏港快线', '公路', '省级', '广州南沙港华南粮食储备中心', '广州番禺粮食应急分拨仓',
       '[[113.6632,22.6590],[113.53,22.80],[113.38,22.94],[113.26,23.13]]',
       '广东省,广州市,南沙区,番禺区',
       'NORMAL', 1.80, NULL),
  (11, '松嫩双城-哈尔滨南站集港公路专线', '公路', '市县级', '松嫩哈尔滨三号国家储备库', '哈尔滨南站铁路装车点',
       '[[126.3084,45.3761],[126.42,45.50],[126.55,45.62],[126.63,45.72]]',
       '黑龙江省,哈尔滨市,双城区,南岗区',
       'NORMAL', 1.20, NULL),
  (12, '五常稻米产区-双城枢纽运粮专线', '公路', '市县级', '五常优质稻谷集收购库', '松嫩哈尔滨三号国家储备库',
       '[[127.16,44.93],[126.86,45.08],[126.58,45.24],[126.3084,45.3761]]',
       '黑龙江省,哈尔滨市,五常市,双城区',
       'NORMAL', 1.80, NULL),
  (13, '呼兰-哈尔滨北站产区运粮快线', '公路', '市县级', '呼兰粮食收储中心', '哈尔滨北站铁路货场',
       '[[126.60,45.98],[126.58,45.88],[126.55,45.80]]',
       '黑龙江省,哈尔滨市,呼兰区,松北区',
       'NORMAL', 1.00, NULL),
  (14, '科尔沁-通辽铁路货场产区公路专线', '公路', '市县级', '内蒙古通辽科尔沁粮食集散库', '通辽东铁路粮食装车枢纽',
       '[[122.2631,43.6174],[122.34,43.63],[122.42,43.65]]',
       '内蒙古自治区,通辽市,科尔沁区',
       'NORMAL', 0.80, NULL),
  (15, '陇海-连云港东西粮食货运铁路', '铁路', '国级', '兰州粮库', '江苏连云港粮食港区',
       '[[103.851,36.0342],[104.6263,35.5807],[105.8902,34.5681],[107.149,34.3747],[108.9628,34.2775],[110.2856,34.5624],[110.892,34.5234],[111.1965,34.777],[111.7629,34.7662],[112.4357,34.6873],[112.785,34.7254],[112.9766,34.7621],[113.3834,34.7873],[113.6581,34.7458],[114.0185,34.7186],[114.349,34.7755],[114.8206,34.8235],[115.1462,34.6458],[115.6563,34.4396],[117.2063,34.266],[119.167,34.6148]]',
       '甘肃省,兰州市,陕西省,西安市,河南省,三门峡市,洛阳市,郑州市,中牟县,开封市,商丘市,江苏省,徐州市,连云港市',
       'NORMAL', 24.00, NULL),
  -- 高级国道粮食货运干线（国级）
  (16, 'G107京广高级国道货运干线', '公路', '国级', '北京丰台粮食公路枢纽', '广州南沙港华南粮食储备中心',
       '[[116.38,39.85],[115.49,38.86],[114.52,38.04],[114.48,36.60],[114.36,36.10],[114.28,35.75],[113.89,35.30],[113.68,34.75],[113.85,34.03],[114.03,33.58],[114.02,32.98],[114.09,32.13],[114.30,30.59],[113.13,29.37],[112.98,28.19],[112.61,26.89],[113.59,24.80],[113.30,23.13],[113.6632,22.6590]]',
       '北京市,河北省,石家庄市,河南省,安阳市,新乡市,郑州市,许昌市,漯河市,驻马店市,信阳市,湖北省,武汉市,湖南省,长沙市,广东省,广州市',
       'NORMAL', 38.00, NULL),
  (17, 'G102京哈高级国道货运干线', '公路', '国级', '松嫩哈尔滨三号国家储备库', '北京通州粮食公路枢纽',
       '[[126.3084,45.3761],[125.32,43.89],[124.37,43.17],[123.43,41.80],[122.13,40.27],[121.13,41.11],[119.75,40.01],[118.18,39.63],[116.65,39.91]]',
       '黑龙江省,哈尔滨市,双城区,吉林省,长春市,辽宁省,沈阳市,营口市,河北省,唐山市,北京市',
       'NORMAL', 22.00, NULL),
  (18, 'G310陇海高级国道货运干线', '公路', '国级', '兰州粮库', '江苏连云港粮食港区',
       '[[103.85,36.04],[105.72,34.58],[107.15,34.36],[108.95,34.28],[111.19,34.77],[112.45,34.62],[113.66,34.75],[114.02,34.72],[114.35,34.79],[115.65,34.42],[117.20,34.26],[119.18,34.60]]',
       '甘肃省,兰州市,陕西省,西安市,河南省,三门峡市,洛阳市,郑州市,中牟县,开封市,商丘市,江苏省,徐州市,连云港市',
       'NORMAL', 30.00, NULL),
  (19, 'G104京福华东高级国道货运干线', '公路', '国级', '北京通州粮食公路枢纽', '上海外高桥粮食保税枢纽库',
       '[[116.40,39.90],[117.20,39.12],[116.84,38.31],[116.36,37.44],[117.00,36.66],[117.12,35.60],[117.20,34.26],[118.30,33.15],[118.78,32.06],[120.30,31.57],[121.622,31.347]]',
       '北京市,天津市,河北省,山东省,济南市,江苏省,徐州市,南京市,上海市',
       'NORMAL', 24.00, NULL);

-- 14) 陆域与海域气象风险预置数据 (t_region_risk)
INSERT INTO `t_region_risk`
  (`id`, `region_name`, `parent_region`, `region_type`, `risk_type`, `risk_level`, `risk_desc`, `is_active`)
VALUES
  -- 4 大战略海域
  (1,  '渤海海域',     '全国',         'SEA',      '无',   '无', '海况平稳，营口港及渤海湾航线通行正常', 0),
  (2,  '黄海海域',     '全国',         'SEA',      '无',   '无', '风力4-5级，近海货轮正常航行', 0),
  (3,  '东海海域',     '全国',         'SEA',      '台风', '无', '东海热带气旋监测中，当前未触发封航预警', 0),
  (4,  '南海海域',     '全国',         'SEA',      '无',   '无', '南海北部航道能见度良好，南沙港作业正常', 0),
  -- 8 个战略子海区
  (5,  '辽东湾',       '渤海海域',     'SUB_SEA',  '无',   '无', '营口鲅鱼圈港出港航道正常', 0),
  (6,  '渤海海峡',     '渤海海域',     'SUB_SEA',  '无',   '无', '老铁山水道双向通航畅通', 0),
  (7,  '黄海北部',     '黄海海域',     'SUB_SEA',  '无',   '无', '大连至成山头航段通航正常', 0),
  (8,  '黄海南部',     '黄海海域',     'SUB_SEA',  '无',   '无', '连云港外海航段风浪平稳', 0),
  (9,  '东海北部',     '东海海域',     'SUB_SEA',  '台风', '无', '长江口外海及舟山北航道气象监测正常', 0),
  (10, '东海南部',     '东海海域',     'SUB_SEA',  '台风', '无', '温州外海至台湾海峡北口航段正常', 0),
  (11, '南海北部',     '南海海域',     'SUB_SEA',  '无',   '无', '珠江口及南沙港进港航道正常', 0),
  (12, '南海中部',     '南海海域',     'SUB_SEA',  '无',   '无', '深海航区气象正常', 0),
  -- 示范重点省份
  (13, '黑龙江省',     '全国',         'PROVINCE', '暴雨', '无', '松嫩平原主产区气象正常，集港通道畅通', 0),
  (14, '内蒙古自治区', '全国',         'PROVINCE', '无',   '无', '蒙东玉米产区天气晴好，外运正常', 0),
  (15, '辽宁省',       '全国',         'PROVINCE', '无',   '无', '营口及大连港口疏港铁路公路运行平稳', 0),
  (16, '河南省',       '全国',         'PROVINCE', '暴雨', '橙', '豫中局地强降雨，中牟周边道路存在短时积水缓行', 1),
  (17, '上海市',       '全国',         'PROVINCE', '无',   '无', '外高桥港区装卸及接驳正常', 0),
  (18, '广东省',       '全国',         'PROVINCE', '无',   '无', '南沙港及珠三角陆运网络畅通', 0),
  -- 示范地级市
  (19, '哈尔滨市',     '黑龙江省',     'CITY',     '暴雨', '无', '全市运粮主干线通行正常', 0),
  (20, '通辽市',       '内蒙古自治区', 'CITY',     '无',   '无', '科尔沁玉米集散铁路正常编组发运', 0),
  (21, '营口市',       '辽宁省',       'CITY',     '无',   '无', '鲅鱼圈港全天候正常装船', 0),
  (22, '郑州市',       '河南省',       'CITY',     '暴雨', '红', '郑州东部及中牟县暴雨红色预警，注意京广通道防汛', 1),
  (23, '广州市',       '广东省',       'CITY',     '无',   '无', '南沙港及疏港公路正常', 0),
  -- 示范区县
  (24, '双城区',       '哈尔滨市',     'COUNTY',   '暴雨', '无', '双城国家储备库周边道路通行正常', 0),
  (25, '五常市',       '哈尔滨市',     'COUNTY',   '暴雨', '无', '五常产区外运公路通行正常', 0),
  (26, '呼兰区',       '哈尔滨市',     'COUNTY',   '无',   '无', '呼兰粮运通道正常', 0),
  (27, '科尔沁区',     '通辽市',       'COUNTY',   '无',   '无', '科尔沁粮库及铁路装车点正常', 0),
  (28, '鲅鱼圈区',     '营口市',       'COUNTY',   '无',   '无', '鲅鱼圈港区风力3级，装卸顺畅', 0),
  (29, '中牟县',       '郑州市',       'COUNTY',   '暴雨', '红', '中牟县暴雨红色预警，G30连霍高速局部封闭', 1),
  (30, '南沙区',       '广州市',       'COUNTY',   '无',   '无', '南沙港龙穴岛码头正常作业', 0);
