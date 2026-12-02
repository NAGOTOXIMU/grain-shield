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

-- 1) 3 个模拟粮库
INSERT INTO `t_warehouse`
  (`id`, `name`, `address`, `lng`, `lat`, `capacity`, `type`, `current_temp`, `current_humidity`, `status`, `manager_name`)
VALUES
  (1, '中原郑州一号中心储备库', '河南省郑州市中牟县官渡粮食物流园8号', 114.018500, 34.718600, 50000.00, '中央储备库', 31.80, 68.50, 'WARNING', '张建国'),
  (2, '江淮合肥二号区域中转库', '安徽省合肥市肥西县桃花工业园粮储路16号', 117.168200, 31.792400, 35000.00, '区域中转库', 23.40, 58.20, 'NORMAL',  '李明华'),
  (3, '松嫩哈尔滨三号国家储备库', '黑龙江省哈尔滨市双城区新兴仓储大道22号', 126.308400, 45.376100, 60000.00, '中央储备库', 18.60, 52.00, 'NORMAL',  '王志强');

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
  (6, 3, '大豆', 15200.00,  8000.00, '2026-11-30 14:40:00');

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
