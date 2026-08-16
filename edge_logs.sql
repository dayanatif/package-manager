-- phpMyAdmin SQL Dump
-- version 5.2.3
-- https://www.phpmyadmin.net/
--
-- Host: vm-mgmt1
-- Generation Time: Jul 30, 2026 at 09:08 AM
-- Server version: 10.11.18-MariaDB
-- PHP Version: 8.3.31

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `stats-database`
--

-- --------------------------------------------------------

--
-- Table structure for table `edge_logs`
--

CREATE TABLE `edge_logs` (
  `id` bigint(20) UNSIGNED NOT NULL,
  `timestamp` datetime NOT NULL COMMENT 'Log timestamp',
  `username` varchar(50) NOT NULL DEFAULT '' COMMENT 'User who executed the command',
  `store_name` varchar(50) NOT NULL DEFAULT '' COMMENT 'Store name (e.g., Crace, Belconnen)',
  `machine_name` varchar(50) NOT NULL DEFAULT '' COMMENT 'Machine hostname',
  `command` varchar(255) NOT NULL DEFAULT '' COMMENT 'Command executed',
  `full_message` text NOT NULL COMMENT 'Full log message',
  `role` enum('admin','manager','user','system') DEFAULT 'user' COMMENT 'User role',
  `log_level` enum('INFO','WARNING','ERROR','DEBUG','SUCCESS') DEFAULT 'INFO' COMMENT 'Log level',
  `created_at` timestamp NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Edge Package Manager logs';

--
-- Dumping data for table `edge_logs`
--

INSERT INTO `edge_logs` (`id`, `timestamp`, `username`, `store_name`, `machine_name`, `command`, `full_message`, `role`, `log_level`, `created_at`) VALUES
(1, '2026-07-22 08:40:50', 'kashif', 'Crace', 'KNGDEV01', 'Logged in as MANAGER\r', '[2026-07-22 08:40:50] [kashif] [Crace] [KNGDEV01] Logged in as MANAGER\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(2, '2026-07-22 08:40:50', 'SYSTEM', 'Crace', 'KNGDEV01', 'License activated - Store: Crace\r', '[2026-07-22 08:40:50] [SYSTEM] [Crace] [KNGDEV01] License activated - Store: Crace\r', 'system', 'INFO', '2026-07-21 22:46:48'),
(3, '2026-07-22 08:40:50', 'kashif', 'Crace', 'KNGDEV01', 'Listed installed packages\r', '[2026-07-22 08:40:50] [kashif] [Crace] [KNGDEV01] Listed installed packages\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(4, '2026-07-22 08:41:02', 'kashif', 'Crace', 'KNGDEV01', 'Logged in as MANAGER\r', '[2026-07-22 08:41:02] [kashif] [Crace] [KNGDEV01] Logged in as MANAGER\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(5, '2026-07-22 08:41:02', 'SYSTEM', 'Crace', 'KNGDEV01', 'License activated - Store: Crace\r', '[2026-07-22 08:41:02] [SYSTEM] [Crace] [KNGDEV01] License activated - Store: Crace\r', 'system', 'INFO', '2026-07-21 22:46:48'),
(6, '2026-07-22 08:41:02', 'kashif', 'Crace', 'KNGDEV01', 'Version checked\r', '[2026-07-22 08:41:02] [kashif] [Crace] [KNGDEV01] Version checked\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(7, '2026-07-22 08:41:18', 'kashif', 'Crace', 'KNGDEV01', 'Logged in as MANAGER\r', '[2026-07-22 08:41:18] [kashif] [Crace] [KNGDEV01] Logged in as MANAGER\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(8, '2026-07-22 08:41:18', 'SYSTEM', 'Crace', 'KNGDEV01', 'License activated - Store: Crace\r', '[2026-07-22 08:41:18] [SYSTEM] [Crace] [KNGDEV01] License activated - Store: Crace\r', 'system', 'INFO', '2026-07-21 22:46:48'),
(9, '2026-07-22 08:41:18', 'kashif', 'Crace', 'KNGDEV01', 'Listed available packages\r', '[2026-07-22 08:41:18] [kashif] [Crace] [KNGDEV01] Listed available packages\r', 'user', 'INFO', '2026-07-21 22:46:48'),
(10, '2026-07-22 08:42:16', 'ts-admin', 'Crace', 'KNGDEV01', 'Logged in as ADMIN\r', '[2026-07-22 08:42:16] [ts-admin] [Crace] [KNGDEV01] Logged in as ADMIN\r', 'user', 'INFO', '2026-07-21 22:46:50'),
(11, '2026-07-22 08:42:16', 'ts-admin', 'Crace', 'KNGDEV01', 'Listed installed packages\r', '[2026-07-22 08:42:16] [ts-admin] [Crace] [KNGDEV01] Listed installed packages\r', 'user', 'INFO', '2026-07-21 22:46:50'),
(12, '2026-07-22 08:42:31', 'ts-admin', 'Crace', 'KNGDEV01', 'Logged in as ADMIN\r', '[2026-07-22 08:42:31] [ts-admin] [Crace] [KNGDEV01] Logged in as ADMIN\r', 'user', 'INFO', '2026-07-21 22:46:50'),
(13, '2026-07-22 08:42:31', 'ts-admin', 'Crace', 'KNGDEV01', 'Listed available packages\r', '[2026-07-22 08:42:31] [ts-admin] [Crace] [KNGDEV01] Listed available packages\r', 'user', 'INFO', '2026-07-21 22:46:50'),
(14, '2026-07-22 08:42:41', 'ts-admin', 'Crace', 'KNGDEV01', 'Logged in as ADMIN\r', '[2026-07-22 08:42:41] [ts-admin] [Crace] [KNGDEV01] Logged in as ADMIN\r', 'user', 'INFO', '2026-07-21 22:46:50'),
(15, '2026-07-22 08:42:41', 'ts-admin', 'Crace', 'KNGDEV01', 'Cleaned cache\r', '[2026-07-22 08:42:41] [ts-admin] [Crace] [KNGDEV01] Cleaned cache\r', 'user', 'INFO', '2026-07-21 22:46:50');

--
-- Indexes for dumped tables
--

--
-- Indexes for table `edge_logs`
--
ALTER TABLE `edge_logs`
  ADD PRIMARY KEY (`id`),
  ADD KEY `idx_timestamp` (`timestamp`),
  ADD KEY `idx_store_name` (`store_name`),
  ADD KEY `idx_machine_name` (`machine_name`),
  ADD KEY `idx_username` (`username`),
  ADD KEY `idx_log_level` (`log_level`);

--
-- AUTO_INCREMENT for dumped tables
--

--
-- AUTO_INCREMENT for table `edge_logs`
--
ALTER TABLE `edge_logs`
  MODIFY `id` bigint(20) UNSIGNED NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=16;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
