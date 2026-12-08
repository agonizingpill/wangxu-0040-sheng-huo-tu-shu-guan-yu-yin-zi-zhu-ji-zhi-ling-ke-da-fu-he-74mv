CREATE TABLE keyboard_rechecks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    revision text NOT NULL, intent text NOT NULL, locale text NOT NULL,
    screen_path text NOT NULL, key_trace text NOT NULL,
    terminal_ref text NOT NULL, reached_intent text NOT NULL,
    checked_by text NOT NULL, checked_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY(revision,intent,locale) REFERENCES spoken_commands(revision,intent,locale)
);
CREATE OR REPLACE FUNCTION reject_voucher_tamper() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Signed vouchers and recheck records are append-only';
END;
$$;
CREATE TRIGGER voice_publications_keep_original
    BEFORE UPDATE OR DELETE ON voice_publications
    FOR EACH ROW EXECUTE FUNCTION reject_voucher_tamper();
CREATE TRIGGER keyboard_rechecks_keep_original
    BEFORE UPDATE OR DELETE ON keyboard_rechecks
    FOR EACH ROW EXECUTE FUNCTION reject_voucher_tamper();
