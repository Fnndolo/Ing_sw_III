-- =============================================================================
-- DropFlow — Migration 003: Proof of Delivery (Digital Signature & OTP)
-- Target PDB: XEPDB1 | Schema: DROPFLOW
-- =============================================================================
ALTER SESSION SET CONTAINER = XEPDB1;

ALTER TABLE dropflow.orders ADD (
    otp_code         VARCHAR2(4),
    otp_expires_at   TIMESTAMP WITH TIME ZONE,
    delivery_method  VARCHAR2(20),
    courier_id       VARCHAR2(80),
    signature_data   CLOB,
    delivered_at     TIMESTAMP WITH TIME ZONE,
    CONSTRAINT chk_orders_delivery_method CHECK (
        delivery_method IS NULL OR delivery_method IN ('SIGNATURE', 'OTP')
    )
);
