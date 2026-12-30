## MEME RADAR 1.2.5

Windows x64 portable ZIP `RadarCoin-Portable.zip` (23.3 MiB, 24,450,822 bytes). Unzip anywhere and run `Meme Radar.exe` — no installation or admin rights.
SHA-256: b6511e7bcd4072d4ba52c881c0d9e65de5407ce8cb6dde24404c2ff74782e703

New: Safe Top 10 (Auto-Filter) on the main screen — scans hundreds of public Solana candidates from DEX Screener, RugCheck and DexPaprika, then keeps only tokens that pass every hard check: liquidity, market-cap band, token age, volume/liquidity ratio, revoked mint/freeze authorities, LP locked, low insider %, and an exact on-chain holder census with top-10 concentration under 20%. Results are sorted by RugCheck risk score with GMGN/Solscan links; an empty result is reported honestly. The same scan can be exported in the terminal with `scanner.py` (JSON + CSV).

Read-only Solana analysis: mints, permissions and public wallets.
Group discovery from a token's top holders (scored by observable activity,
grouped by shared tokens), with a direct account-scan fallback when public
RPCs block getTokenLargestAccounts. Basic: top-5 preview. Radar Pro: top-12,
group tracking and balance alerts.

The app never asks for your seed phrase or private key, never connects a
wallet with funds to work, and executes no trades.

Verify the SHA-256 above before running. Windows may show an unknown
publisher warning because the files have no Authenticode signature.
Live web demo (no download, no wallet): https://radarcoin.app/
VirusTotal (ZIP 1.2.4): 0/65 engines flag this file; rescan 1.2.5 before sharing its score.
