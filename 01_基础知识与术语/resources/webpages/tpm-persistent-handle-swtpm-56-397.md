# swtpm / tpm2-tools persistent handle integration notes — 56.397

访问日期：2026-12-15

## Simulator setup
The integration job launches one isolated TPM 2.0 software simulator per test:
`swtpm socket --tpm2 --tpmstate dir=<state> --server type=unixio,path=<sock> --ctrl type=unixio,path=<ctrl> --flags not-need-init`.
The tpm2-tss swtpm TCTI is selected with `TPM2TOOLS_TCTI=swtpm:path=<sock>`.

## Command path
- `tpm2_startup -c` sends TPM2_Startup(TPM_SU_CLEAR).
- `tpm2_createprimary`, `tpm2_create -G keyedhash`, `tpm2_load` create and load a test HMAC key object.
- `tpm2_evictcontrol -C o -c <context> 0x81010042` persists the object at a test owner-range handle; invoking it with the persistent handle evicts that object.
- `tpm2_readpublic -c <handle> -n <name> -q <qualified-name>` retrieves TPM-generated Name and Qualified Name.
- `tpm2_shutdown -c` followed by `tpm2_startup -c` forms the software-simulator restart lifecycle probe.

## Evidence boundary
This command-level test exercises tpm2-tools, tpm2-tss and libtpms/swtpm. It does not validate physical TPM hardware, EK certificate chains, vendor firmware, physical tamper resistance, NV endurance or real device replacement procedures.
