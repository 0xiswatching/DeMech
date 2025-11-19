use anchor_lang::prelude::*; use anchor_spl::token::Mint;
#[account] pub struct Config{ pub authority: Pubkey, pub oracle: Pubkey, pub fee_bps: u16, pub token_mint: Pubkey, pub bump: u8 }
#[account] pub struct Robot{ pub owner: Pubkey, pub stake_lamports: u64, pub reputation: i64, pub status: u8, pub bump: u8 }
#[account] pub struct Task{
    pub creator: Pubkey, pub robot: Option<Pubkey>, pub reward_amount: u64, pub deadline_unix: i64, pub state: u8,
    pub spec_hash: [u8;32], pub telemetry_root: [u8;32], pub leaf_count: u32, pub vault_bump: u8, pub bump: u8,
    pub attest_nonce: u64, pub last_msg_hash: [u8;32]
}
