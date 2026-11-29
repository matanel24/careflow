-- Story #157 "Log every AI request and response" (task 158)
-- Adds the logging columns to ai_requests. Run once in Supabase -> SQL Editor.
-- Do not edit schema.sql; new changes go only in database/migrations/.

ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS user_name   TEXT;
ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS feature     TEXT DEFAULT 'clinic_chat';
ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS response_ms INT;
ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS status      TEXT DEFAULT 'ok';
ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS error       TEXT;
ALTER TABLE ai_requests ADD COLUMN IF NOT EXISTS model       TEXT;

ALTER TABLE ai_requests DROP CONSTRAINT IF EXISTS ai_requests_status_check;
ALTER TABLE ai_requests ADD CONSTRAINT ai_requests_status_check
  CHECK (status IN ('ok', 'unsure', 'timeout', 'error'));

-- Fast lookup of the newest log rows
CREATE INDEX IF NOT EXISTS ai_requests_created_at_idx ON ai_requests (created_at DESC);

-- Retention: logs are kept for at least 12 months. There is no automatic delete job.

-- Fictitious sample rows (no real patient data; identifiers already masked)
INSERT INTO ai_requests (question, answer, user_name, feature, response_ms, status, error, model) VALUES
('מה שעות הפתיחה של המרפאה?', 'המרפאה פתוחה בימים א׳-ה׳ 08:00-20:00, ובשישי 08:00-13:00.', 'אורח', 'clinic_chat', 1240, 'ok', NULL, 'gemini-flash-lite-latest'),
('התקשרו אליי ל-***, האם אפשר לקבל טיפול שיניים?', 'לא בטוח, אעביר אותך לנציג אנושי.', 'אורח', 'clinic_chat', 980, 'unsure', NULL, 'gemini-flash-lite-latest'),
('איך מבטלים תור?', 'מצטערים, העוזר אינו זמין כרגע. אפשר להתקשר למוקד *5555.', 'אורח', 'clinic_chat', 10003, 'timeout', 'ReadTimeout', 'gemini-flash-lite-latest');
