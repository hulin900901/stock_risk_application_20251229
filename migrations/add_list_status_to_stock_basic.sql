-- 为 stock_basic 表添加 list_status 字段
-- 迁移脚本：修复 "Unknown column 'list_status'" 错误

USE quantitative_trading;

-- 检查并添加 list_status 字段
ALTER TABLE stock_basic 
ADD COLUMN IF NOT EXISTS list_status VARCHAR(1) DEFAULT 'L' COMMENT '上市状态 (L上市, D退市, P暂停上市)' AFTER delist_date;

-- 添加索引
CREATE INDEX IF NOT EXISTS idx_list_status ON stock_basic(list_status);

-- 更新现有数据：如果有退市日期则标记为退市，否则标记为上市
UPDATE stock_basic 
SET list_status = CASE 
    WHEN delist_date IS NOT NULL THEN 'D'
    WHEN is_active = 0 THEN 'D'
    ELSE 'L'
END
WHERE list_status IS NULL OR list_status = '';

-- 验证
SELECT COUNT(*) as total_stocks, 
       SUM(CASE WHEN list_status = 'L' THEN 1 ELSE 0 END) as listed,
       SUM(CASE WHEN list_status = 'D' THEN 1 ELSE 0 END) as delisted
FROM stock_basic;
