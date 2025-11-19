use anchor_lang::prelude::*;

#[event]
pub struct RobotRegistered {
    pub robot: Pubkey,
    pub owner: Pubkey,
    pub stake_lamports: u64,
}

#[event]
pub struct TaskCreated {
    pub task: Pubkey,
    pub reward_amount: u64,
    pub deadline_unix: i64,
}

#[event]
pub struct Payout {
    pub task: Pubkey,
    pub amount: u64,
    pub to_robot: Pubkey,
}
