# RootDirectory DesiredAccess DELETE × ShareMode FILE_SHARE_DELETE matrix (56.279)

## Purpose

Separate two previously co-varied directory HANDLE dimensions: DesiredAccess includes DELETE, and ShareMode includes FILE_SHARE_DELETE. The test reopens the source parent directory by path, uses the same relative cross-directory rename operation, and records rename outcome, target identity, source identity, and cleanup.

## Results

| OS build | DELETE access | FILE_SHARE_DELETE | Rename | Interpretation |
|---|---:|---:|---:|---|
| Windows Server 2022 / 20348 | no | no | success | baseline |
| Windows Server 2022 / 20348 | yes | no | failure | DELETE access alone is sufficient for this failure |
| Windows Server 2022 / 20348 | no | yes | success | share-delete alone does not cause failure |
| Windows Server 2022 / 20348 | yes | yes | failure | consistent with DELETE access factor |
| Windows Server 2022 / 20348 | WDK minimum 0xA0 | no | success | minimum profile succeeds |
| Windows Server 2025 / 26100 | no | no | success | baseline |
| Windows Server 2025 / 26100 | yes | no | success | no failure reproduced |
| Windows Server 2025 / 26100 | no | yes | success | no failure reproduced |
| Windows Server 2025 / 26100 | yes | yes | success | no failure reproduced |
| Windows Server 2025 / 26100 | WDK minimum 0xA0 | no | success | minimum profile succeeds |

## Conclusion and limits

On Server 2022 build 20348, the observed failure tracks RootDirectory HANDLE DesiredAccess containing DELETE, not FILE_SHARE_DELETE: both DELETE-access cases fail, both no-DELETE cases succeed. On Server 2025 build 26100, all four combinations succeed. The earlier mixed profile that added DELETE and FILE_SHARE_DELETE together cannot be interpreted as a share-mode failure; this 2×2 experiment isolates the DELETE DesiredAccess factor for the Server 2022 reopened-handle scenario.

This does not explain the primary cross-directory Win32 ERROR_INVALID_PARAMETER (87): that base case fails with the WDK-minimum RootDirectory access profile on both OS builds, while Native class 10/65 calls using the same fully sized buffer succeed. The version-specific DELETE result is a separate compatibility finding, not a production fix. Keep production writer unchanged pending a supported Win32 contract and a real Windows trace.

## Evidence

- Probe commit: `d84f20d70c1191d5f1d595b34b0e38bbd564b692`.
- Windows Server 2022 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709/job/150665789434.
- Windows Server 2025 job: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709/job/150665789190.
- Full matrix run: https://github.com/rexyll/RobotServoSystem/actions/runs/48984833709 (all Windows/Linux/macOS jobs success).
- Dataset: `resources/datasets/win32-rootdirectory-delete-share-2x2-56-279.csv`.
