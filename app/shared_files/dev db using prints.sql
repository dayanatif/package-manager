

SET NOCOUNT ON;

PRINT '';
PRINT '=========================================================';
PRINT 'DEV DATABASE AUDIT SCRIPT STARTED';
PRINT '=========================================================';
PRINT 'Database  : ' + DB_NAME();
PRINT 'Executed By : ' + SYSTEM_USER;
PRINT 'Date Time : ' + CONVERT(VARCHAR, GETDATE(), 120);
PRINT '=========================================================';
PRINT '';



/*
=========================================================
1. DATABASE INFORMATION
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '1. DATABASE INFORMATION';
PRINT '=========================================================';

SELECT
    DB_NAME() AS DatabaseName,
    @@SERVERNAME AS ServerName,
    @@VERSION AS SQLServerVersion,
    GETDATE() AS CurrentDateTime;



/*
=========================================================
2. ALL TABLES
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '2. ALL TABLES';
PRINT '=========================================================';

SELECT
    TABLE_SCHEMA,
    TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_SCHEMA, TABLE_NAME;



/*
=========================================================
3. ROW COUNT FOR ALL TABLES
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '3. ROW COUNT FOR ALL TABLES';
PRINT '=========================================================';

SELECT
    SCHEMA_NAME(t.schema_id) AS SchemaName,
    t.name AS TableName,
    SUM(p.rows) AS RowCounts
FROM sys.tables t
INNER JOIN sys.partitions p
    ON t.object_id = p.object_id
WHERE p.index_id IN (0,1)
GROUP BY t.schema_id, t.name
ORDER BY RowCounts DESC;



/*
=========================================================
4. TOP 20 TABLES WITH MAX RECORDS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '4. TOP 20 TABLES WITH MAX RECORDS';
PRINT '=========================================================';

SELECT TOP 20
    SCHEMA_NAME(t.schema_id) AS SchemaName,
    t.name AS TableName,
    SUM(p.rows) AS RowCounts
FROM sys.tables t
INNER JOIN sys.partitions p
    ON t.object_id = p.object_id
WHERE p.index_id IN (0,1)
GROUP BY t.schema_id, t.name
ORDER BY RowCounts DESC;



/*
=========================================================
5. TABLES WITH ZERO RECORDS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '5. TABLES WITH ZERO RECORDS';
PRINT '=========================================================';

SELECT
    SCHEMA_NAME(t.schema_id) AS SchemaName,
    t.name AS TableName,
    SUM(ISNULL(p.rows,0)) AS RowCounts
FROM sys.tables t
LEFT JOIN sys.partitions p
    ON t.object_id = p.object_id
    AND p.index_id IN (0,1)
GROUP BY t.schema_id, t.name
HAVING SUM(ISNULL(p.rows,0)) = 0
ORDER BY t.name;



/*
=========================================================
6. ALL COLUMNS DETAILS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '6. ALL COLUMNS DETAILS';
PRINT '=========================================================';

SELECT
    TABLE_SCHEMA,
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE,
    CHARACTER_MAXIMUM_LENGTH,
    IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
ORDER BY TABLE_NAME, ORDINAL_POSITION;



/*
=========================================================
7. SENSITIVE FIELD DISCOVERY
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '7. SENSITIVE FIELD DISCOVERY';
PRINT '=========================================================';

SELECT
    TABLE_SCHEMA,
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE
       COLUMN_NAME LIKE '%user%'
    OR COLUMN_NAME LIKE '%name%'
    OR COLUMN_NAME LIKE '%email%'
    OR COLUMN_NAME LIKE '%phone%'
    OR COLUMN_NAME LIKE '%mobile%'
    OR COLUMN_NAME LIKE '%address%'
    OR COLUMN_NAME LIKE '%password%'
    OR COLUMN_NAME LIKE '%token%'
    OR COLUMN_NAME LIKE '%secret%'
    OR COLUMN_NAME LIKE '%cnic%'
ORDER BY TABLE_NAME, COLUMN_NAME;



/*
=========================================================
8. TABLES WITH AUDIT COLUMNS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '8. TABLES WITH AUDIT COLUMNS';
PRINT '=========================================================';

SELECT
    TABLE_SCHEMA,
    TABLE_NAME,
    COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE COLUMN_NAME IN
(
    'created_at',
    'updated_at',
    'created_date',
    'updated_date',
    'modified_at',
    'modified_date'
)
ORDER BY TABLE_NAME;



/*
=========================================================
9. TABLES MISSING AUDIT COLUMNS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '9. TABLES MISSING AUDIT COLUMNS';
PRINT '=========================================================';

SELECT
    t.name AS TableName
FROM sys.tables t
WHERE NOT EXISTS
(
    SELECT 1
    FROM INFORMATION_SCHEMA.COLUMNS c
    WHERE c.TABLE_NAME = t.name
    AND c.COLUMN_NAME IN ('created_at','updated_at')
)
ORDER BY t.name;



/*
=========================================================
10. PRIMARY KEYS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '10. PRIMARY KEYS';
PRINT '=========================================================';

SELECT
    KU.TABLE_SCHEMA,
    KU.TABLE_NAME,
    KU.COLUMN_NAME
FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS AS TC
INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE AS KU
    ON TC.CONSTRAINT_NAME = KU.CONSTRAINT_NAME
WHERE TC.CONSTRAINT_TYPE = 'PRIMARY KEY'
ORDER BY KU.TABLE_NAME;



/*
=========================================================
11. TABLES WITHOUT PRIMARY KEYS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '11. TABLES WITHOUT PRIMARY KEYS';
PRINT '=========================================================';

SELECT
    t.name AS TableName
FROM sys.tables t
LEFT JOIN sys.indexes i
    ON t.object_id = i.object_id
    AND i.is_primary_key = 1
WHERE i.object_id IS NULL
ORDER BY t.name;



/*
=========================================================
12. FOREIGN KEY RELATIONSHIPS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '12. FOREIGN KEY RELATIONSHIPS';
PRINT '=========================================================';

SELECT
    fk.name AS ForeignKeyName,
    OBJECT_NAME(fk.parent_object_id) AS ParentTable,
    c1.name AS ParentColumn,
    OBJECT_NAME(fk.referenced_object_id) AS ReferencedTable,
    c2.name AS ReferencedColumn
FROM sys.foreign_key_columns fkc
INNER JOIN sys.foreign_keys fk
    ON fkc.constraint_object_id = fk.object_id
INNER JOIN sys.columns c1
    ON fkc.parent_object_id = c1.object_id
    AND fkc.parent_column_id = c1.column_id
INNER JOIN sys.columns c2
    ON fkc.referenced_object_id = c2.object_id
    AND fkc.referenced_column_id = c2.column_id
ORDER BY ParentTable;



/*
=========================================================
13. INDEX INFORMATION
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '13. INDEX INFORMATION';
PRINT '=========================================================';

SELECT
    t.name AS TableName,
    ind.name AS IndexName,
    ind.type_desc AS IndexType
FROM sys.indexes ind
INNER JOIN sys.tables t
    ON ind.object_id = t.object_id
WHERE ind.name IS NOT NULL
ORDER BY t.name, ind.name;



/*
=========================================================
14. TABLE SIZE INFORMATION
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '14. TABLE SIZE INFORMATION';
PRINT '=========================================================';

EXEC sp_MSforeachtable 'EXEC sp_spaceused "?"';



/*
=========================================================
15. IDENTITY COLUMNS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '15. IDENTITY COLUMNS';
PRINT '=========================================================';

SELECT
    OBJECT_NAME(object_id) AS TableName,
    name AS IdentityColumn
FROM sys.identity_columns
ORDER BY TableName;



/*
=========================================================
16. TABLES WITH SOFT DELETE COLUMNS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '16. TABLES WITH SOFT DELETE COLUMNS';
PRINT '=========================================================';

SELECT
    TABLE_NAME,
    COLUMN_NAME
FROM INFORMATION_SCHEMA.COLUMNS
WHERE
       COLUMN_NAME LIKE '%deleted%'
    OR COLUMN_NAME LIKE '%is_deleted%'
ORDER BY TABLE_NAME;



/*
=========================================================
17. STORED PROCEDURES
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '17. STORED PROCEDURES';
PRINT '=========================================================';

SELECT
    name AS ProcedureName,
    create_date,
    modify_date
FROM sys.procedures
ORDER BY modify_date DESC;



/*
=========================================================
18. VIEWS
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '18. VIEWS';
PRINT '=========================================================';

SELECT
    TABLE_SCHEMA,
    TABLE_NAME
FROM INFORMATION_SCHEMA.VIEWS
ORDER BY TABLE_NAME;



/*
=========================================================
19. QUICK SAMPLE DATA (TOP 5)
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT '19. QUICK SAMPLE DATA';
PRINT '=========================================================';

DECLARE @SQL NVARCHAR(MAX) = '';

SELECT @SQL = @SQL + '
PRINT ''---------------------------------------------'';
PRINT ''TABLE: ' + s.name + '.' + t.name + ''';
SELECT TOP 5 * FROM [' + s.name + '].[' + t.name + '];
'
FROM sys.tables t
INNER JOIN sys.schemas s
    ON t.schema_id = s.schema_id;

EXEC sp_executesql @SQL;



/*
=========================================================
20. DATABASE AUDIT COMPLETED
=========================================================
*/

PRINT '';
PRINT '=========================================================';
PRINT 'DATABASE AUDIT COMPLETED';
PRINT '=========================================================';
PRINT 'Completed At : ' + CONVERT(VARCHAR, GETDATE(), 120);
PRINT '=========================================================';
PRINT '';