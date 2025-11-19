use anchor_lang::prelude::*;

#[error_code]
pub enum DeMechError {
    #[msg("Task is not open")]
    TaskNotOpen,
    #[msg("Unauthorized")]
    Unauthorized,
    #[msg("Invalid oracle or signature")]
    InvalidOracleSig,
    #[msg("Escrow mismatch or invalid vault")]
    InvalidEscrow,
    #[msg("ATAs missing or invalid")]
    InvalidAta,
}
