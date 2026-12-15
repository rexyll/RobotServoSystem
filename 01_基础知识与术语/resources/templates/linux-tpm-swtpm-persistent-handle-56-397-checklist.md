# swtpm command-level persistent handle verification checklist — 56.397

## Environment
- [ ] Install swtpm, swtpm-tools, tpm2-tools and the swtpm TCTI plugin.
- [ ] Start one isolated TPM2 swtpm instance with a fresh state directory and private UnixIO command/control sockets.
- [ ] Select it explicitly with TPM2TOOLS_TCTI; do not accidentally use a host TPM device.
- [ ] Record swtpm and tpm2-tools versions; label results as software-simulator evidence.

## Persistent object creation and verification
- [ ] Send TPM2_Startup(CLEAR).
- [ ] Create primary, keyed-hash child and load it.
- [ ] Save the Name returned by TPM2_Load.
- [ ] Persist the child at a test owner-range persistent handle.
- [ ] Use TPM2_ReadPublic to save Name, Qualified Name and public area.
- [ ] Compare the returned Name bytes with the TPM2_Load Name bytes.

## Startup lifecycle
- [ ] Record transient handles before Shutdown/Startup.
- [ ] Send TPM2_Shutdown(CLEAR), then TPM2_Startup(CLEAR).
- [ ] Verify transient handle list is empty.
- [ ] Verify persistent handle remains present and ReadPublic returns the same Name.

## Handle reuse and collision
- [ ] Evict the persistent object.
- [ ] Create/load a different keyed-hash object and persist it at the same numeric handle.
- [ ] Verify the new Name and Qualified Name differ from the old object.
- [ ] Attempt to persist another object into an occupied handle and verify command failure.
- [ ] Verify the original occupant's Name remains unchanged.

## Evidence limits
- [ ] Do not claim this tests physical TPM, EK attestation, anti-tamper properties, firmware or NV endurance.
