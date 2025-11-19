use anchor_lang::prelude::*;
use crate::state::*;
use crate::errors::DeMechError;

pub fn handler(ctx: Context<crate::ctx::AcceptTask>) -> Result<()> {
    let robot = &mut ctx.accounts.robot;
    let task = &mut ctx.accounts.task;
    require!(task.state == 0, DeMechError::TaskNotOpen);
    task.robot = Some(robot.key());
    task.state = 1;
    robot.status = 1;
    Ok(())
}
