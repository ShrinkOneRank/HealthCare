-- 初始化数据库与表脚本 for MySQL
-- 请先确认 MySQL 服务可用并根据需要修改字符集/排序规则

CREATE DATABASE IF NOT EXISTS `healthcare_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `healthcare_db`;

-- 1) users 表（用户档案）
CREATE TABLE IF NOT EXISTS `users` (
  `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `name` VARCHAR(100) DEFAULT NULL,
  `age` INT DEFAULT NULL,
  `blood_type` VARCHAR(10) DEFAULT NULL,
  `birth_date` DATE DEFAULT NULL,
  `height` DOUBLE DEFAULT NULL,
  `weight` DOUBLE DEFAULT NULL,
  `allergies` TEXT,
  `major_illness_history` TEXT,
  `phone` VARCHAR(50) DEFAULT NULL,
  `is_owner` TINYINT(1) NOT NULL DEFAULT 0,
  `relation_to_owner` VARCHAR(100) DEFAULT NULL,
  `household_id` BIGINT DEFAULT NULL,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2) households 表（家庭分组）
CREATE TABLE IF NOT EXISTS `households` (
  `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `name` VARCHAR(200) DEFAULT NULL,
  `owner_user_id` BIGINT DEFAULT NULL,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 添加 households.owner_user_id 的外键（引用 users.id）
-- 因为 users 表已创建，下面添加外键约束
ALTER TABLE `households`
  ADD CONSTRAINT `fk_households_owner` FOREIGN KEY (`owner_user_id`) REFERENCES `users`(`id`) ON DELETE SET NULL ON UPDATE CASCADE;

-- 3) 现在为 users.household_id 添加外键引用到 households(id)
ALTER TABLE `users`
  ADD CONSTRAINT `fk_users_household` FOREIGN KEY (`household_id`) REFERENCES `households`(`id`) ON DELETE SET NULL ON UPDATE CASCADE;

-- 4) accounts 表（认证凭据）
CREATE TABLE IF NOT EXISTS `accounts` (
  `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` BIGINT DEFAULT NULL,
  `phone` VARCHAR(50) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY `uk_accounts_phone` (`phone`),
  KEY `idx_accounts_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE `accounts`
  ADD CONSTRAINT `fk_accounts_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE ON UPDATE CASCADE;

-- 5) measurements 表（测量记录）
CREATE TABLE IF NOT EXISTS `measurements` (
  `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` BIGINT NOT NULL,
  `weight` DOUBLE DEFAULT NULL,
  `systolic` INT DEFAULT NULL,
  `diastolic` INT DEFAULT NULL,
  `glucose` DOUBLE DEFAULT NULL,
  `sleep_hours` DOUBLE DEFAULT NULL,
  `measured_at` DATETIME DEFAULT NULL,
  `note` TEXT,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY `idx_measurements_user_id` (`user_id`),
  KEY `idx_measurements_measured_at` (`measured_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE `measurements`
  ADD CONSTRAINT `fk_measurements_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE ON UPDATE CASCADE;

-- 6) reports 表（存储生成的 PDF 报表元数据）
CREATE TABLE IF NOT EXISTS `reports` (
  `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  `user_id` BIGINT NOT NULL,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `start_at` DATETIME DEFAULT NULL,
  `end_at` DATETIME DEFAULT NULL,
  `pdf_path` VARCHAR(500) DEFAULT NULL,
  `analysis_text` LONGTEXT,
  KEY `idx_reports_user_id` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

ALTER TABLE `reports`
  ADD CONSTRAINT `fk_reports_user` FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE ON UPDATE CASCADE;

-- 额外索引/优化建议：
-- 在生产环境可根据查询需求添加更多索引，例如按 (user_id, measured_at) 的复合索引

SELECT 'INIT_SQL_DONE' AS status;
