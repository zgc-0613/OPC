SELECT kind, id, title, source_url, category, owner, location, summary, services, verification_status,
       CONCAT(kind, ':', id, ':', SHA2(JSON_ARRAY(title, source_url, category, owner, location,
              summary, services, verification_status), 256)) AS evidence_stamp
FROM (
    SELECT 'university' AS kind, id, record_name AS title, TRIM(source_url) AS source_url,
           record_type_label AS category, institution_name AS owner,
           CONCAT_WS(' ', province, city, district) AS location, summary_text AS summary,
           NULL AS services, verification_status
    FROM university_opc_records
    WHERE verification_status = 'verified' AND TRIM(COALESCE(summary_text, '')) <> ''
    UNION ALL
    SELECT 'platform', id, name, TRIM(url), category, owner, NULL, summary, services, verification_status
    FROM platform_sites
    WHERE status = 'published' AND (TRIM(COALESCE(summary, '')) <> '' OR TRIM(COALESCE(services, '')) <> '')
) AS directory_rows
WHERE TRIM(title) <> '' AND (LOWER(source_url) LIKE 'https://%' OR LOWER(source_url) LIKE 'http://%')
