use anchor_lang::prelude::*;
use crate::state::*;
use crate::events::*;

pub fn handler(ctx: Context<crate::ctx::RegisterRobot>, stake_lamports: u64) -> Result<()> {
    let robot = &mut ctx.accounts.robot;
    robot.owner = ctx.accounts.owner.key();
    robot.stake_lamports = stake_lamports;
    robot.reputation = 0;
    robot.status = 0;
    robot.bump = *ctx.bumps.get("robot").unwrap();
    emit!(RobotRegistered {
        robot: robot.key(),
        owner: robot.owner,
        stake_lamports
    });
    Ok(())
}
