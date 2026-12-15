# TPM NV Counter as a monotonic revision witness — official source notes (56.398)

## TCG TPM 2.0 Library Version 185

- Part 2 Structures, Version 185, published 2026-03-12:
  https://trustedcomputinggroup.org/wp-content/uploads/Trusted-Platform-Module-2.0-Library-Part-2-Structures_Version-185_pub.pdf
  - TPMA_NV_ORDERLY CLEAR: successful NV update is required to be persistent after the update command completes; TPMA_NV_ORDERLY SET allows state persistence at orderly shutdown and/or implementation-defined orderly counter threshold.
  - TPM_PT_ORDERLY_COUNT describes MAX_ORDERLY_COUNT for orderly counters. A revision witness should not use ORDERLY SET when it promises every increment has completed its NV persistence step.
- Part 3 Commands, Version 185, published 2026-03-12:
  https://cdn.trustedcomputinggroup.org/production/Trusted_Platform_Module_2_0_Library_Part_3_Commands_Version_185_pub_87a5c10230.pdf
  - TPM2_NV_Increment is the counter update command; NV counter indexes are 8-octet values and are not updated by TPM2_NV_Write.
  - TPM maintains a largest-count value so deleting/redefining a counter does not permit a prior counter value to repeat.

## tpm2-tools

- tpm2_nvdefine:
  https://tpm2-tools.readthedocs.io/en/latest/man/tpm2_nvdefine.1/
  - -s 8 defines an eight-byte data area; -a accepts NV attribute nice-names; -p sets the index authorization value.
- tpm2_nvincrement:
  https://tpm2-tools.readthedocs.io/en/latest/man/tpm2_nvincrement.1/
  - Executes TPM2_NV_Increment for an NV index whose NT field is counter; a non-counter index must reject the command.
- tpm2_nvread:
  https://tpm2-tools.readthedocs.io/en/stable/man/tpm2_nvread.1/
  - -s 8 -o file reads the eight-byte binary counter value; -C selects the authorization handle and -P supplies its auth value.
- tpm2_nvreadpublic:
  https://tpm2-tools.readthedocs.io/en/latest/man/tpm2_nvreadpublic.1/
  - Reports the index size, Name hash algorithm, auth policy and NV attributes in YAML output.
- tpm2_nvundefine / tpm2_nvwrite:
  https://tpm2-tools.readthedocs.io/en/latest/man/tpm2_nvundefine.1/
  https://tpm2-tools.readthedocs.io/en/latest/man/tpm2_nvwrite.1/
  - Used only within the isolated simulator state to verify non-counter behavior and counter recreation.

## swtpm boundary

swtpm is a libtpms-based software TPM. The test starts a fresh state directory per test. The restart test performs TPM2_Shutdown(CLEAR), stops the simulator process, reuses the same simulator state directory, starts the server again and performs TPM2_Startup(CLEAR). This is a command-level software simulator test; it does not prove physical TPM power-loss durability, hardware-backed identity, attestation or NV endurance.
