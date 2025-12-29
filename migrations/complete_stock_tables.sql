-- 完整的股票数据库表结构迁移
-- 包含：基本信息、历史行情、实时行情、分时数据

USE quantitative_trading;

-- ============================================
-- 1. 修复 stock_basic 表 - 添加 list_status 字段
-- ============================================
ALTER TABLE stock_basic 
ADD COLUMN IF NOT EXISTS list_status VARCHAR(1) DEFAULT 'L' COMMENT '上市状态 (L上市, D退市, P暂停上市)' AFTER delist_date;

CREATE INDEX IF NOT EXISTS idx_list_status ON stock_basic(list_status);

-- 更新现有数据
UPDATE stock_basic 
SET list_status = CASE 
    WHEN delist_date IS NOT NULL THEN 'D'
    WHEN is_active = 0 THEN 'D'
    ELSE 'L'
END
WHERE list_status IS NULL OR list_status = '';

-- ============================================
-- 2. 创建实时行情表 stock_realtime
-- ============================================
CREATE TABLE IF NOT EXISTS stock_realtime (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '自增ID',
    ts_code VARCHAR(20) NOT NULL UNIQUE COMMENT '股票代码',
    name VARCHAR(50) COMMENT '股票名称',
    price DECIMAL(10, 2) COMMENT '最新价',
    open DECIMAL(10, 2) COMMENT '今开',
    high DECIMAL(10, 2) COMMENT '最高',
    low DECIMAL(10, 2) COMMENT '最低',
    pre_close DECIMAL(10, 2) COMMENT '昨收',
    `change` DECIMAL(10, 2) COMMENT '涨跌额',
    pct_change DECIMAL(10, 4) COMMENT '涨跌幅(%)',
    volume BIGINT COMMENT '成交量',
    amount DECIMAL(20, 2) COMMENT '成交额',
    amplitude DECIMAL(10, 4) COMMENT '振幅(%)',
    turnover_rate DECIMAL(10, 4) COMMENT '换手率(%)',
    volume_ratio DECIMAL(10, 4) COMMENT '量比',
    pe DECIMAL(10, 4) COMMENT '市盈率',
    pb DECIMAL(10, 4) COMMENT '市净率',
    total_mv DECIMAL(20, 2) COMMENT '总市值(万元)',
    circ_mv DECIMAL(20, 2) COMMENT '流通市值(万元)',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_ts_code (ts_code),
    INDEX idx_updated_at (updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='股票实时行情表';

-- ============================================
-- 3. 创建分时数据表 stock_intraday
-- ============================================
CREATE TABLE IF NOT EXISTS stock_intraday (
    id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '自增ID',
    ts_code VARCHAR(20) NOT NULL COMMENT '股票代码',
    trade_date DATE NOT NULL COMMENT '交易日期',
    trade_time DATETIME NOT NULL COMMENT '交易时间',
    price DECIMAL(10, 2) COMMENT '成交价',
    avg_price DECIMAL(10, 2) COMMENT '均价',
    volume BIGINT COMMENT '成交量',
    amount DECIMAL(20, 2) COMMENT '成交额',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_ts_code (ts_code),
    INDEX idx_trade_date (trade_date),
    INDEX idx_trade_time (trade_time),
    INDEX idx_ts_code_date (ts_code, trade_date),
    UNIQUE KEY uk_ts_code_time (ts_code, trade_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='股票分时行情表(分钟级)';

-- ============================================
-- 4. 优化 stock_daily 表索引
-- ============================================
-- 确保有复合索引以加速查询
CREATE INDEX IF NOT EXISTS idx_ts_code_date ON stock_daily(ts_code, trade_date);

-- ============================================
-- 5. 创建数据统计视图（可选）
-- ============================================
CREATE OR REPLACE VIEW v_stock_data_stats AS
SELECT 
    'stock_basic' as table_name,
    COUNT(*) as total_count,
    COUNT(CASE WHEN list_status = 'L' THEN 1 END) as listed_count
FROM stock_basic
UNION ALL
SELECT 
    'stock_daily' as table_name,
    COUNT(*) as total_count,
    COUNT(DISTINCT ts_code) as stock_count
FROM stock_daily
UNION ALL
SELECT 
    'stock_realtime' as table_name,
    COUNT(*) as total_count,
    COUNT(*) as updated_today
FROM stock_realtime
WHERE DATE(updated_at) = CURDATE()
UNION ALL
SELECT 
    'stock_intraday' as table_name,
    COUNT(*) as total_count,
    COUNT(DISTINCT ts_code) as stock_count
FROM stock_intraday
WHERE trade_date = CURDATE();

-- ============================================
-- 6. 验证表结构
-- ============================================
SELECT 
    '表创建完成！' as message,
    (SELECT COUNT(*) FROM information_schema.tables 
     WHERE table_schema = 'quantitative_trading' 
     AND table_name IN ('stock_basic', 'stock_daily', 'stock_realtime', 'stock_intraday')) as created_tables;

-- 显示统计信息
SELECT * FROM v_stock_data_stats;

-- 显示stock_basic表信息
SELECT 
    COUNT(*) as total_stocks,
    SUM(CASE WHEN list_status = 'L' THEN 1 ELSE 0 END) as listed,
    SUM(CASE WHEN list_status = 'D' THEN 1 ELSE 0 END) as delisted
FROM stock_basic;
