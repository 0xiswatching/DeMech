pub fn keccak32(data: &[u8]) -> [u8;32] {
    use solana_program::keccak::hash;
    hash(data).0
}
