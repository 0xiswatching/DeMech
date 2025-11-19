use anchor_lang::prelude::*;
use crate::state::*;

pub fn handler(ctx: Context<crate::ctx::ReportProgress>, telemetry_root: [u8;32], leaf_count: u32) -> Result<()> {
    let task = &mut ctx.accounts.task;
    task.telemetry_root = telemetry_root;
    task.leaf_count = leaf_count;
    task.state = 2;
    Ok(())
}
