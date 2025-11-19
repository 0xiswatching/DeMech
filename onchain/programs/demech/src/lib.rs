use anchor_lang::prelude::*;

pub mod state;
pub mod errors;
pub mod events;
pub mod ctx;
pub mod instructions;
pub mod utils;
pub mod verify;

use instructions::*;

declare_id!("DeMech1111111111111111111111111111111111111");

#[program]
pub mod demech {
    use super::*;
    pub fn init_config(ctx: Context<InitConfig>, oracle: Pubkey, fee_bps: u16) -> Result<()> {
        init_config::handler(ctx, oracle, fee_bps)
    }
    pub fn register_robot(ctx: Context<RegisterRobot>, stake_lamports: u64) -> Result<()> {
        register_robot::handler(ctx, stake_lamports)
    }
    pub fn create_task(ctx: Context<CreateTask>, reward_amount: u64, deadline_unix: i64, spec_hash: [u8; 32]) -> Result<()> {
        create_task::handler(ctx, reward_amount, deadline_unix, spec_hash)
    }
    pub fn accept_task(ctx: Context<AcceptTask>) -> Result<()> {
        accept_task::handler(ctx)
    }
    pub fn report_progress(ctx: Context<ReportProgress>, telemetry_root: [u8; 32], leaf_count: u32) -> Result<()> {
        report_progress::handler(ctx, telemetry_root, leaf_count)
    }
    pub fn submit_attestation(ctx: Context<SubmitAttestation>, msg: [u8;96]) -> Result<()> {
        // msg = task_pubkey(32) || telemetry_root(32) || spec_hash(32)
        submit_attestation::handler(ctx, msg)
    }
    pub fn complete_task(ctx: Context<CompleteTask>) -> Result<()> {
        complete_task::handler(ctx)
    }
    pub fn withdraw_rewards(ctx: Context<WithdrawRewards>) -> Result<()> {
        withdraw_rewards::handler(ctx)
    }
}
