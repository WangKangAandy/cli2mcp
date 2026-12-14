# Local-loopback transport measurements

- Same-host loopback, not a remote-WAN experiment.
- Residual is computed for each call before taking its median; it is not a difference of medians.
- One connection per arm; first call may include tool schema discovery.
- Non-CLI residual includes SDK/serialization/scheduling and millisecond rounding, not pure network time.
- Host load was not isolated; medians are descriptive only.

| Path | Bytes | Verified | Client median ms | CLI median ms | Non-CLI residual median ms |
|---|---:|---:|---:|---:|---:|
| direct | 0 | 10/10 | 162.94 | 162.50 | 0.53 |
| direct | 1024 | 10/10 | 159.46 | 158.50 | 0.54 |
| direct | 65536 | 10/10 | 155.47 | 155.00 | 0.61 |
| stdio | 0 | 10/10 | 159.37 | 151.00 | 8.28 |
| stdio | 1024 | 10/10 | 156.83 | 149.50 | 8.26 |
| stdio | 65536 | 10/10 | 151.05 | 142.00 | 8.13 |
| streamable-http | 0 | 10/10 | 178.38 | 166.50 | 12.66 |
| streamable-http | 1024 | 10/10 | 185.46 | 171.00 | 13.72 |
| streamable-http | 65536 | 10/10 | 187.93 | 167.50 | 17.87 |
