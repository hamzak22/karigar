-- migrate:up

-- Notify the user when the team works on their support request. The team edits rows in the
-- Supabase dashboard, where no app code runs, so the notification is written by a trigger in
-- the same transaction as the edit (REQ-NTF-6). Types and wording are listed with the others
-- in app/services/notification_templates.py; keep the two in step.
ALTER TABLE notifications DROP CONSTRAINT notifications_ref_type_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_ref_type_check
  CHECK (ref_type IN ('JOB', 'BID', 'BOOKING', 'REVIEW', 'TICKET'));

-- One notification per edit: a new or changed reply wins over a status change in the same
-- edit. Clearing the reply, or moving a request back to OPEN, sends nothing.
CREATE FUNCTION support_tickets_notify() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
DECLARE
  kind text;
  msg  text;
BEGIN
  IF NEW.reply IS DISTINCT FROM OLD.reply AND length(btrim(coalesce(NEW.reply, ''))) > 0 THEN
    kind := 'SUPPORT_REPLY';
    msg  := 'The Karigar team replied to your request: ' || NEW.subject;
  ELSIF NEW.status IS DISTINCT FROM OLD.status AND NEW.status = 'RESOLVED' THEN
    kind := 'SUPPORT_RESOLVED';
    msg  := 'Your request was marked resolved: ' || NEW.subject;
  ELSIF NEW.status IS DISTINCT FROM OLD.status AND NEW.status = 'IN_PROGRESS' THEN
    kind := 'SUPPORT_IN_PROGRESS';
    msg  := 'The Karigar team is looking into your request: ' || NEW.subject;
  ELSE
    RETURN NULL;
  END IF;
  INSERT INTO notifications (user_id, type, message, ref_type, ref_id)
  VALUES (NEW.user_id, kind, left(msg, 200), 'TICKET', NEW.ticket_id);
  RETURN NULL;
END;
$$;

CREATE TRIGGER support_tickets_notify AFTER UPDATE OF reply, status ON support_tickets
  FOR EACH ROW EXECUTE FUNCTION support_tickets_notify();

-- migrate:down

DROP TRIGGER IF EXISTS support_tickets_notify ON support_tickets;
DROP FUNCTION IF EXISTS support_tickets_notify();
DELETE FROM notifications WHERE ref_type = 'TICKET';
ALTER TABLE notifications DROP CONSTRAINT notifications_ref_type_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_ref_type_check
  CHECK (ref_type IN ('JOB', 'BID', 'BOOKING', 'REVIEW'));
