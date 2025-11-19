use anchor_lang::prelude::*;
use crate::state::*;

pub fn handler(ctx: Context<crate::ctx::InitConfig>, oracle: Pubkey, fee_bps: u16) -> Result<()> {
    let cfg = &mut ctx.accounts.config;
    cfg.authority = ctx.accounts.authority.key();
    cfg.oracle = oracle;
    cfg.fee_bps = fee_bps;
    cfg.token_mint = ctx.accounts.token_mint.key();
    cfg.bump = *ctx.bumps.get("config").unwrap();
    Ok(())
}
