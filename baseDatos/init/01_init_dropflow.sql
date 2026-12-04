-- DropFlow Initial Oracle 21c XE Multitenant Bootstrap (Sprint 0 -> Production Ready)
-- Executed automatically on first Oracle XE container initialization.
ALTER SESSION SET CONTAINER = XEPDB1;

DECLARE
    v_user_exists NUMBER;
BEGIN
    SELECT COUNT(*)
      INTO v_user_exists
      FROM dba_users
     WHERE username = 'DROPFLOW';

    IF v_user_exists = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER dropflow IDENTIFIED BY "DropFlowLocal2026!" DEFAULT TABLESPACE users QUOTA UNLIMITED ON users';
        EXECUTE IMMEDIATE 'GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE, CREATE VIEW, CREATE PROCEDURE, CREATE ANY CONTEXT TO dropflow';
        EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_RLS TO dropflow';
    END IF;
END;
/
