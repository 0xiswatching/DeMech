use anchor_lang::prelude::*;
use anchor_spl::token::{self, Token, TokenAccount, Transfer};
use anchor_spl::associated_token::AssociatedToken;
use crate::state::*;
use crate::events::Payout;
use crate::errors::DeMechError;

pub fn handler(ctx: Context<crate::ctx::CompleteTask>) -> Result<()> {
    let task = &mut ctx.accounts.task;
    require!(task.state == 3, DeMechError::Unauthorized);

    // Transfer full reward to robot destination from task vault
    let amount = task.reward_amount;

    // PDA signer seeds for the vault authority are the task account seeds
    let seeds: &[&[u8]] = &[b"vault", task.key().as_ref(), &[task.vault_bump]];
    let signer = &[seeds];

    let cpi_accounts = Transfer {
        from: ctx.accounts.task_vault.to_account_info(),
        to: ctx.accounts.robot_token_account.to_account_info(),
        authority: ctx.accounts.task_vault.to_account_info(),
    };
    let cpi_ctx = CpiContext::new_with_signer(ctx.accounts.token_program.to_account_info(), cpi_accounts, signer);
    token::transfer(cpi_ctx, amount)?;

    task.state = 4;
    emit!(Payout {
        task: task.key(),
        amount,
        to_robot: ctx.accounts.robot_token_account.key()
    });

    Ok(())
}
