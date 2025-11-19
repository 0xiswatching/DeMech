use anchor_lang::prelude::*;
use anchor_spl::token::{Mint, Token, TokenAccount, Transfer};
use anchor_spl::associated_token::AssociatedToken;
use crate::state::*;

#[derive(Accounts)]
pub struct InitConfig<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,
    pub token_mint: Account<'info, Mint>,
    #[account(
        init,
        payer = authority,
        space = 8 + 32 + 32 + 2 + 32 + 1,
        seeds = [b"config"],
        bump
    )]
    pub config: Account<'info, Config>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct RegisterRobot<'info> {
    #[account(mut)]
    pub owner: Signer<'info>,
    #[account(
        init,
        payer = owner,
        space = 8 + 32 + 8 + 8 + 1 + 1,
        seeds = [b"robot", owner.key().as_ref()],
        bump
    )]
    pub robot: Account<'info, Robot>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct CreateTask<'info> {
    #[account(mut)]
    pub creator: Signer<'info>,
    #[account(
        seeds = [b"config"],
        bump = config.bump
    )]
    pub config: Account<'info, Config>,

    #[account(
        init,
        payer = creator,
        space = 8 + 32 + 33 + 8 + 8 + 1 + 32 + 32 + 4 + 1 + 1,
        seeds = [b"task", creator.key().as_ref(), clock.unix_timestamp.to_le_bytes().as_ref()],
        bump
    )]
    pub task: Account<'info, Task>,

    #[account(
        init,
        payer = creator,
        token::mint = config.token_mint,
        token::authority = task_vault,
        seeds = [b"vault", task.key().as_ref()],
        bump
    )]
    pub task_vault: Account<'info, TokenAccount>,

    /// Creator must fund escrow from their ATA
    #[account(mut)]
    pub creator_token_account: Account<'info, TokenAccount>,

    pub token_mint: Account<'info, Mint>,
    pub token_program: Program<'info, Token>,
    pub associated_token_program: Program<'info, AssociatedToken>,
    pub system_program: Program<'info, System>,
    pub clock: Sysvar<'info, Clock>,
}

#[derive(Accounts)]
pub struct AcceptTask<'info> {
    pub owner: Signer<'info>,
    #[account(mut, has_one = owner)]
    pub robot: Account<'info, Robot>,
    #[account(mut)]
    pub task: Account<'info, Task>,
}

#[derive(Accounts)]
pub struct ReportProgress<'info> {
    pub owner: Signer<'info>,
    #[account(has_one = owner)]
    pub robot: Account<'info, Robot>,
    #[account(mut)]
    pub task: Account<'info, Task>,
}

#[derive(Accounts)]
pub struct SubmitAttestation<'info> {
    /// Oracle must sign this TX.
    pub oracle: Signer<'info>,
    #[account(
        seeds = [b"config"],
        bump = config.bump,
        constraint = config.oracle == oracle.key() @ crate::errors::DeMechError::InvalidOracleSig
    )]
    pub config: Account<'info, Config>,
    #[account(mut)]
    pub task: Account<'info, Task>,
    /// CHECK: instruction sysvar to parse ed25519 verification
    #[account(address = solana_program::sysvar::instructions::ID)]
    pub ix_sysvar: AccountInfo<'info>,
}

#[derive(Accounts)]
pub struct CompleteTask<'info> {
    #[account(mut)]
    pub task: Account<'info, Task>,

    #[account(
        seeds = [b"config"],
        bump = config.bump
    )]
    pub config: Account<'info, Config>,

    /// Robot destination ATA (must match mint)
    #[account(mut)]
    pub robot_token_account: Account<'info, TokenAccount>,

    /// Task vault holding escrowed tokens
    #[account(
        mut,
        seeds = [b"vault", task.key().as_ref()],
        bump = task.vault_bump
    )]
    pub task_vault: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
    pub associated_token_program: Program<'info, AssociatedToken>,
}
