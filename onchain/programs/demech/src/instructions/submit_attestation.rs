use anchor_lang::prelude::*;
use crate::state::*;
use crate::errors::DeMechError;
use crate::verify::ed25519_verified;

pub fn handler(ctx: Context<crate::ctx::SubmitAttestation>, msg: [u8;96]) -> Result<()> {
    let task = &mut ctx.accounts.task;
    require!(task.state == 2, DeMechError::Unauthorized);

    // Ensure an ed25519 verify instruction exists in the transaction for our message
    require!(ed25519_verified(&ctx.accounts.ix_sysvar, &msg), DeMechError::InvalidOracleSig);

    task.state = 3;
    Ok(())
}
