-- แยกแถวเก่าที่กด "เลือกคันนี้ไปโชว์รูม" จากหน้ารายละเอียดรถ (/car/:id) ออกจากผลแนะนำ
-- รันใน Neon SQL Editor ทีละส่วน (ดูผลก่อน แล้วค่อยรัน UPDATE)
-- ก่อนแก้: ปุ่มนี้บันทึก source='form', action='select', ไม่มี search_id เสมอ
-- (ปุ่มเลือกในหน้า /advisor ส่ง search_id ทุกครั้งและ source='steps'/'quick'/...)

-- 1) ดูจำนวนแถวที่น่าจะได้รับผลกระทบ
SELECT count(*) AS affected_rows, count(DISTINCT session_id) AS sessions
FROM result_click
WHERE action = 'select' AND source = 'form' AND search_id IS NULL;

-- 2) แยกว่าตอบคำถามก่อนไหม: เครื่องที่มี search_log ภายใน 2 ชม. ก่อนกด = ตอบแล้ว (car_page), ที่เหลือ = browse
SELECT
  count(*) FILTER (WHERE EXISTS (
    SELECT 1 FROM search_log s WHERE s.session_id = c.session_id
      AND s.created_at BETWEEN c.created_at - interval '2 hours' AND c.created_at)) AS answered_first,
  count(*) FILTER (WHERE NOT EXISTS (
    SELECT 1 FROM search_log s WHERE s.session_id = c.session_id
      AND s.created_at BETWEEN c.created_at - interval '2 hours' AND c.created_at)) AS browse_only
FROM result_click c
WHERE c.action = 'select' AND c.source = 'form' AND c.search_id IS NULL;

-- 3) แท็กใหม่ (รันเมื่อพอใจกับตัวเลขข้างบน)
BEGIN;
UPDATE result_click c
SET source = 'browse', rank = 0
WHERE c.action = 'select' AND c.source = 'form' AND c.search_id IS NULL
  AND NOT EXISTS (
    SELECT 1 FROM search_log s WHERE s.session_id = c.session_id
      AND s.created_at BETWEEN c.created_at - interval '2 hours' AND c.created_at);

UPDATE result_click c
SET source = 'car_page'
WHERE c.action = 'select' AND c.source = 'form' AND c.search_id IS NULL;
COMMIT;
