-- Esquema aditivo de transferencias de crédito de Marketplace.
CREATE TABLE IF NOT EXISTS transferencias_credito (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    origen_id BIGINT UNSIGNED NOT NULL,
    destino_id BIGINT UNSIGNED NOT NULL,
    monto_centavos BIGINT UNSIGNED NOT NULL,
    concepto VARCHAR(140) NULL,
    clave_idempotencia VARBINARY(128) NOT NULL,
    huella_solicitud BINARY(32) NOT NULL,
    creada_en DATETIME(6) NOT NULL,
    CONSTRAINT fk_transferencia_origen FOREIGN KEY (origen_id) REFERENCES cuentas(id),
    CONSTRAINT fk_transferencia_destino FOREIGN KEY (destino_id) REFERENCES cuentas(id),
    CONSTRAINT uq_transferencia_idempotencia UNIQUE (origen_id, clave_idempotencia),
    CONSTRAINT chk_transferencia_monto CHECK (monto_centavos > 0),
    CONSTRAINT chk_transferencia_cuentas CHECK (origen_id <> destino_id),
    INDEX ix_transferencia_origen (origen_id, id),
    INDEX ix_transferencia_destino (destino_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
