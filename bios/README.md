# Local inputs

This directory is for your own dumped Nintendo DS BIOS and firmware files. It
is ignored by Git; only this README is tracked. Never commit these files.

| file | size | SHA-1 |
|---|---|---|
| `biosnds9.rom` | 4 KiB | `bfaac75f101c135e32e2aaf541de6b1be4c8c62d` |
| `biosnds7.rom` | 16 KiB | `24f67bdea115a2c847c8813a262502ee1607b7df` |
| `firmware.bin` | 256 KiB | `ae22de59fbf3f35ccfbeacaeba6fa87ac5e7b14b` |

The two BIOS files are required only for the retail LLE boot path. The
`--rom-only` build path uses the bundled BSD FreeBIOS images and needs no BIOS
or firmware dumps. The firmware image is only needed for the firmware-menu
path; ndsrecomp's verified path rejects other firmware revisions. Direct game
boot can use a generated firmware image instead of a dump.

The exact `ae22de59...` image is classified by BizHawk as a known-hack
firmware (`NDS_Firmware [b2].bin`), not a clean retail dump. A clean NDS Lite
firmware (`87dae2500e889737af51f4a5b5845770a62482f5`) boots the runner through
`--firmware-path`; the hard-coded hash check only applies to the default
firmware path.

Check what is present:

```sh
python tools/verify_inputs.py --dir bios
```

A common firmware dump (`MACg`, 2005-12-07, SHA-1
`b5516538cd84dadb150b9dbb08cb8311c383458a`) is valid firmware but is not the
image the verified path expects. Keep it under a different name, such as
`firmware-MACg.bin`, so it is not mistaken for the verified image.
