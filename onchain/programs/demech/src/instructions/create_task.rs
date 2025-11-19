use anchor_lang::prelude::*;
use anchor_spl::token::{self, Transfer};
use crate::state::*;
use crate::events::*;

pub fn handler(ctx: Context<crate::ctx::CreateTask>, reward_amount: u64, deadline_unix: i64, spec_hash: [u8;32]) -> Result<()> {
    let task = &mut ctx.accounts.task;
    task.creator = ctx.accounts.creator.key();
    task.robot = None;
    task.reward_amount = reward_amount;
    task.deadline_unix = deadline_unix;
    task.state = 0;
    task.spec_hash = spec_hash;
    task.telemetry_root = [0u8;32];
    task.leaf_count = 0;
    task.vault_bump = *ctx.bumps.get("task_vault").unwrap();
    task.bump = *ctx.bumps.get("task").unwrap();

    // Move tokens from creator ATA into PDA vault as escrow
    let cpi_accounts = Transfer {
        from: ctx.accounts.creator_token_account.to_account_info(),
        to: ctx.accounts.task_vault.to_account_info(),
        authority: ctx.accounts.creator.to_account_info()
    };
    let cpi_ctx = CpiContext::new(ctx.accounts.token_program.to_account_info(), cpi_accounts);
    token::transfer(cpi_ctx, reward_amount)?;

    emit!(TaskCreated {
        task: task.key(),
        reward_amount,
        deadline_unix
    });
    Ok(())
}
